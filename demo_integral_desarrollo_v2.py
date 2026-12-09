"""Isolated synthetic integration using the actual supervisor with a fake runner."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from bloqueo_intravela_v2 import CaptureLock
from almacenar_intravela_v2 import SegmentWriter, file_digest, atomic_json
from esquema_intravela_v2 import normalize
from plan_captura_desarrollo_v2 import Plan
from coordinador_captura_desarrollo_v2 import Coordinator
from registro_captura_desarrollo_v2 import Journal
from integrar_evidencia_desarrollo_v2 import EvidenceRegistry
from supervisor_intravela_v2 import supervise
from limites_temporales_desarrollo_v2 import attempt_budget, NS

def demonstrate():
    with TemporaryDirectory(prefix="bootiq_synthetic_") as tmp:
        root = Path(tmp)/"synthetic"
        plan = Plan()
        start = plan.start*NS
        coordinator = Coordinator(root,plan)
        usage = lambda p: SimpleNamespace(free=20*1024**3)
        elapsed = [0]
        def runner(args, **kwargs):
            dest = Path(args[args.index("--root")+1])
            session = "pilot_"+"b"*32
            writer = SegmentWriter(dest,session,compression_level=6)
            for i in range(2):
                ts = start+(elapsed[0]+i+1)*NS
                writer.append(normalize(json.dumps({"name":"timeSync","msg":ts//1000000}),
                    ids={},receive_ns=ts,monotonic_ns=i*NS,
                    session=session,sequence=i+1))
            writer.finish(complete=True)
            atomic_json(dest/(session+"_audit.json"),dict(
                status="PILOT_ACCEPTED",session=session,records=2,
                manifest_sha256=file_digest(dest/session/"manifest.json"),
                balance_initial=100,balance_final=100,authorizes_trades=False,
                authorizes_learning=False,evaluation_sealed=True,
                queue=dict(accepted=2,ignored=0,written=2)))
            elapsed[0]+=100
            return SimpleNamespace(returncode=0)
        with CaptureLock(coordinator.lock):
            journal = Journal(root,plan)
            admission = coordinator._step_locked(journal,start,usage=usage)
            if admission["status"] != "OFFLINE_ADMISSION_ONLY":
                raise RuntimeError("SYNTHETIC_ADMISSION_FAILED")
            budget=attempt_budget(plan,0,start,attempt=1)
            if budget["status"]!="OFFLINE_BUDGET_ONLY":
                raise RuntimeError("SYNTHETIC_BUDGET_FAILED")
            journal.begin(0,start)
            block=root/"block_0000"
            report=supervise(block,100,attempts=plan.max_attempts,
                total_timeout=budget["seconds"],runner=runner,
                clock=lambda:elapsed[0],wall_clock=lambda:start+elapsed[0]*NS,
                sleeper=lambda seconds:elapsed.__setitem__(0,elapsed[0]+seconds))
            if report["status"]!="ACCEPTED":
                journal.fail(0,report["status"])
                raise RuntimeError("SYNTHETIC_SUPERVISOR_FAILED")
            supervisors=list(block.glob("supervisor_*"))
            if len(supervisors)!=1:
                raise RuntimeError("SYNTHETIC_SUPERVISOR_COUNT")
            registry=EvidenceRegistry(root,plan)
            recorded=registry._record_locked(journal,0,supervisors[0].name,
                start+(elapsed[0]+1)*NS)
        reopened=Coordinator(root,plan).step(start+900*NS,usage=usage)
        if recorded["summary"]["records"]!=2 or reopened["summary"]["verified_blocks"]!=1:
            raise RuntimeError("SYNTHETIC_RECONCILIATION_FAILED")
        return dict(status="SYNTHETIC_ONLY",records=2,verified_blocks=1,
                    next_index=reopened["index"],coverage_certified=False,
                    authorizes_collection=False,authorizes_trades=False,
                    authorizes_learning=False,evaluation_sealed=True)

if __name__=="__main__":
    print(json.dumps(demonstrate(),indent=2))
