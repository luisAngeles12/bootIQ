import hashlib
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from contextlib import ExitStack
from plan_captura_desarrollo_v2 import Plan
from registro_captura_desarrollo_v2 import Journal
from heartbeat_diagnostico_v2 import Heartbeat
from benchmark_reconciliacion_v2 import snapshot
import inspeccionar_abandono_v2 as inspect_module
import persistir_reanudacion_experimental_v2 as persist_module
import reconstruir_memoria_incremental_v2 as reconstruct_module
import coordinador_reanudable_experimental_v2 as coordinator_module

class IntegratedResilienceTests(unittest.TestCase):
    def test_two_interruptions_and_final_audit(self):
        with TemporaryDirectory() as tmp, ExitStack() as stack:
            base=Path(tmp)
            root=base/"dataset"
            lock=base/"pilot.lock"
            for module in (inspect_module,persist_module,reconstruct_module,coordinator_module):
                stack.enter_context(patch.object(module,"DEFAULT_LOCK",lock))
            plan=Plan(start=1796860800,end=1796866200,max_attempts=1)
            def at(i):
                return (plan.start+900*i+2)*10**9
            j=Journal(root,plan)
            j.begin(0,at(0))
            partial=root/"block_0000"/"segment.jsonl.part"
            partial.parent.mkdir()
            partial.write_bytes(b'{"partial":true}\n')
            Heartbeat(base/"dataset.heartbeat.json",clock=lambda:at(0)).pulse("CAPTURE",index=0)
            original=snapshot(root)
            inspected=inspect_module.inspect(root,now_ns=at(2))
            self.assertEqual(inspected["status"],"UNRESOLVED_RUNNING_REVIEW_REQUIRED")
            self.assertEqual(snapshot(root),original)
            digest=hashlib.sha256(j.path.read_bytes()).hexdigest()
            commit=Journal._commit
            def interrupt_after_commit(journal,blocks):
                commit(journal,blocks)
                raise KeyboardInterrupt()
            with patch.object(Journal,"_commit",interrupt_after_commit):
                with self.assertRaises(KeyboardInterrupt):
                    persist_module.persist(root,now_ns=at(2),expected_progress_sha256=digest)
            j=Journal(root,plan)
            self.assertEqual([b["state"] for b in j.data["blocks"]],["FAILED","MISSED"])
            inspected=inspect_module.inspect(root,now_ns=at(3))
            self.assertEqual(inspected["status"],"NO_RUNNING_BLOCK")
            recovered=persist_module.persist(root,now_ns=at(3),expected_progress_sha256=inspected["progress_sha256"])
            self.assertEqual(recovered["transitions"],[dict(index=2,state="MISSED")])
            rebuilt=reconstruct_module.reconstruct(root,now_ns=at(3))
            self.assertEqual((rebuilt["failed_blocks"],rebuilt["missed_blocks"]),(1,2))
            self.assertTrue(rebuilt["dataset_unchanged"])
            with coordinator_module.ResumableCoordinator(root,plan,now=lambda:at(4)) as engine:
                self.assertEqual(engine.status()["next_future_index"],5)
                engine.record_elapsed_missed()
            with coordinator_module.ResumableCoordinator(root,plan,now=lambda:at(6)) as engine:
                engine.record_elapsed_missed()
                engine.record_elapsed_missed()
                result=engine.finalize()
            self.assertEqual(result["status"],"OFFLINE_SPARSE_FINAL_VERIFIED")
            self.assertEqual((result["complete_blocks"],result["failed_blocks"],result["missed_blocks"]),(0,1,5))
            self.assertEqual(Journal(root,plan).data["plan"],j.data["plan"])
            self.assertEqual(partial.read_bytes(),b'{"partial":true}\n')
            self.assertFalse(result["coverage_certified"])
            self.assertFalse(result["authorizes_collection"])
            self.assertFalse(result["authorizes_trades"])
            self.assertFalse(result["authorizes_learning"])
            self.assertTrue(result["evaluation_sealed"])

if __name__=="__main__":
    unittest.main()
