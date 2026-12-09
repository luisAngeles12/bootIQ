"""Executable, isolated synthetic storage demonstration. No broker or orders."""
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

def demonstrate():
    # No caller-provided destination; synthetic evidence never enters real datasets.
    with TemporaryDirectory(prefix="bootiq_synthetic_") as tmp:
        root = Path(tmp)/"synthetic"
        plan = Plan()
        start = plan.start*10**9
        coordinator = Coordinator(root,plan)
        usage = lambda p: SimpleNamespace(free=20*1024**3)
        supervisor = "supervisor_"+"a"*32
        session = "pilot_"+"b"*32
        with CaptureLock(coordinator.lock):
            journal = Journal(root,plan)
            admission = coordinator._step_locked(journal,start,usage=usage)
            if admission["status"] != "OFFLINE_ADMISSION_ONLY":
                raise RuntimeError("SYNTHETIC_ADMISSION_FAILED")
            journal.begin(0,start)
            sup = root/"block_0000"/supervisor
            dest = sup/"attempt_01"
            dest.mkdir(parents=True)
            writer = SegmentWriter(dest,session,compression_level=6)
            for i in range(2):
                ts = start+(i+1)*10**9
                writer.append(normalize(json.dumps({"name":"timeSync","msg":ts//1000000}),
                    ids={},receive_ns=ts,monotonic_ns=i*10**9,
                    session=session,sequence=i+1))
            writer.finish(complete=True)
            atomic_json(dest/(session+"_audit.json"),dict(
                status="PILOT_ACCEPTED",session=session,records=2,
                manifest_sha256=file_digest(dest/session/"manifest.json"),
                balance_initial=100,balance_final=100,authorizes_trades=False,
                authorizes_learning=False,evaluation_sealed=True,
                queue=dict(accepted=2,ignored=0,written=2)))
            atomic_json(sup/"supervisor.json",dict(status="ACCEPTED",
                authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True,
                attempts=[dict(attempt=1,directory="attempt_01",started_ns=start,
                    ended_ns=start+100*10**9,outcome="ACCEPTED",returncode=0)]))
            registry = EvidenceRegistry(root,plan)
            recorded = registry._record_locked(journal,0,supervisor,start+101*10**9)
        reopened = Coordinator(root,plan).step(start+900*10**9,usage=usage)
        if recorded["summary"]["records"] != 2 or reopened["summary"]["verified_blocks"] != 1:
            raise RuntimeError("SYNTHETIC_RECONCILIATION_FAILED")
        return dict(status="SYNTHETIC_ONLY",records=2,verified_blocks=1,
                    next_index=reopened["index"],coverage_certified=False,
                    authorizes_collection=False,authorizes_trades=False,
                    authorizes_learning=False,evaluation_sealed=True)

if __name__=="__main__":
    print(json.dumps(demonstrate(),indent=2))
