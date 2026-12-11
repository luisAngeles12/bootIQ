import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch
from types import SimpleNamespace
from plan_captura_desarrollo_v2 import Plan
from registro_incremental_experimental_v2 import IncrementalVerifier

class Tests(unittest.TestCase):
    def setup_case(self,n=6,window=2):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        plan=Plan(start=1796860800,end=1796860800+n*900,max_attempts=1)
        blocks=[]
        for i in range(n):
            begin,end=plan.bounds(i)
            e=dict(session=f"pilot_{i:032x}",supervisor=f"supervisor_{i:032x}",
                   manifest_sha256=f"{i:064x}",first_receive_ns=begin*10**9,
                   last_receive_ns=begin*10**9+1,records=10,stored_bytes=100)
            blocks.append(dict(index=i,state="COMPLETE",bounds=[begin,end],evidence=e,reason="CALLER_VERIFIED"))
        reg=Mock()
        reg.root=root
        reg.plan=plan
        reg._verified.side_effect=lambda i,s,t:dict(blocks[i]["evidence"])
        reg._reconcile.side_effect=lambda j,t:[(b["index"],dict(b["evidence"])) for b in blocks]
        j=SimpleNamespace(root=root,plan=plan,data={"blocks":blocks},validate=Mock())
        snapshots={i:{"file":("file",100,str(i))} for i in range(n)}
        p=patch("registro_incremental_experimental_v2.snapshot",side_effect=lambda path:dict(snapshots[int(path.name.split("_")[-1])]))
        spy=p.start()
        self.addCleanup(p.stop)
        return IncrementalVerifier(reg,window=window),j,plan.end*10**9,snapshots,spy

    def test_recent_mutation_closes_verifier(self):
        v,j,t,s,_=self.setup_case()
        v.advance(j,t)
        s[0]["file"]=("file",100,"changed")
        with self.assertRaisesRegex(ValueError,"SNAPSHOT_CHANGED"):
            v.advance(j,t)
        with self.assertRaisesRegex(RuntimeError,"VERIFIER_CLOSED"):
            v.advance(j,t)

    def test_old_mutation_detected_at_final(self):
        v,j,t,s,_=self.setup_case()
        for _ in range(3):
            v.advance(j,t)
        s[0]["file"]=("file",100,"changed")
        for _ in range(3):
            v.advance(j,t)
        with self.assertRaisesRegex(ValueError,"SNAPSHOT_CHANGED"):
            v.finalize(j,t)

    def test_journal_mutation(self):
        v,j,t,_,_=self.setup_case()
        v.advance(j,t)
        j.data["blocks"][0]["evidence"]["records"]=11
        with self.assertRaisesRegex(ValueError,"JOURNAL_RECEIPT_MISMATCH"):
            v.advance(j,t)

    def test_duplicate_evidence(self):
        v,j,t,_,_=self.setup_case()
        v.advance(j,t)
        j.data["blocks"][1]["evidence"]["session"]=j.data["blocks"][0]["evidence"]["session"]
        with self.assertRaisesRegex(ValueError,"DUPLICATE_EVIDENCE"):
            v.advance(j,t)

    def test_incomplete_block(self):
        v,j,t,_,_=self.setup_case()
        j.data["blocks"][0]["state"]="RUNNING"
        with self.assertRaisesRegex(ValueError,"NEXT_COMPLETE_BLOCK_REQUIRED"):
            v.advance(j,t)

    def test_restart_revalidates_first_block(self):
        v,j,t,_,_=self.setup_case()
        v.advance(j,t)
        fresh=IncrementalVerifier(v.registry)
        fresh.advance(j,t)
        self.assertEqual(v.registry._verified.call_count,2)

    def test_1920_blocks_synthetic(self):
        n=1920
        v,j,t,_,spy=self.setup_case(n,4)
        for i in range(n):
            result=v.advance(j,t)
            self.assertEqual(result["summary"]["verified_blocks"],i+1)
            self.assertFalse(result["authorizes_collection"])
        self.assertEqual(v.registry._verified.call_count,n)
        self.assertEqual(spy.call_count,2*n+sum(min(i,4) for i in range(n)))
        result=v.finalize(j,t)
        self.assertEqual(result["status"],"EXPERIMENTAL_FINAL_VERIFIED")
        self.assertEqual(result["summary"]["records"],n*10)
        self.assertEqual(v.registry._reconcile.call_count,1)
        self.assertEqual(spy.call_count,4*n+sum(min(i,4) for i in range(n)))
        self.assertTrue(result["evaluation_sealed"])

if __name__=="__main__":
    unittest.main()
