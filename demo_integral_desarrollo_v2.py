"""Isolated synthetic integration using the actual supervisor with a fake runner."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from almacenar_intravela_v2 import SegmentWriter, file_digest, atomic_json
from esquema_intravela_v2 import normalize
from plan_captura_desarrollo_v2 import Plan
from coordinador_captura_desarrollo_v2 import Coordinator
from supervisor_intravela_v2 import supervise
from limites_temporales_desarrollo_v2 import NS
from ciclo_integral_desarrollo_v2 import cycle
from auditar_cobertura_registro_v2 import audit_registry

def demonstrate():
    with TemporaryDirectory(prefix="bootiq_synthetic_") as tmp:
        root = Path(tmp)/"synthetic"
        plan = Plan()
        start = plan.start*NS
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
        def synthetic_supervisor(block,budget):
            return supervise(block,100,attempts=plan.max_attempts,
                total_timeout=budget["seconds"],runner=runner,
                clock=lambda:elapsed[0],wall_clock=lambda:start+elapsed[0]*NS,
                sleeper=lambda seconds:elapsed.__setitem__(0,elapsed[0]+seconds))
        recorded=cycle(root,plan,now=lambda:start+elapsed[0]*NS,
                       usage=usage,synthetic_supervisor=synthetic_supervisor)
        if recorded["status"]!="SYNTHETIC_RECORDED":
            raise RuntimeError("SYNTHETIC_CYCLE_FAILED")
        coverage=audit_registry(root,plan,start+elapsed[0]*NS)
        if (coverage["summary"]["observed_blocks"]!=1
                or coverage["summary"]["sufficient_blocks"]!=0
                or coverage["summary"]["missing_blocks"]!=plan.count-1):
            raise RuntimeError("SYNTHETIC_COVERAGE_FAILED")
        reopened=Coordinator(root,plan).step(start+900*NS,usage=usage)
        if recorded["summary"]["records"]!=2 or reopened["summary"]["verified_blocks"]!=1:
            raise RuntimeError("SYNTHETIC_RECONCILIATION_FAILED")
        return dict(status="SYNTHETIC_ONLY",records=2,verified_blocks=1,
                    next_index=reopened["index"],coverage_certified=False,
                    authorizes_collection=False,authorizes_trades=False,
                    authorizes_learning=False,evaluation_sealed=True)

if __name__=="__main__":
    print(json.dumps(demonstrate(),indent=2))
