"""One additional data-only PRACTICE capture, never opens independent evaluation.

Reuse the existing audited quarantine collector in a new fixed directory.
No restart or overwrite. The previous complete capture must be known and
the current inventory floor must be included in the collector's plan.
"""
import argparse,json,time
from pathlib import Path

ROOT=Path(__file__).resolve().parent
NAME="data_intravela_cuarentena_v3"
PREVIOUS="data_intravela_cuarentena_v2"
PREVIOUS_SHA="80b7100a9ed9a76e20c1e2c9094f0c801079580a3a0f7a505782a92c64d70a2a"
KNOWN_MARKET_FLOOR=1797972060000000000
METADATA_FLOOR=1797979200000000000

def run_once(root,*,mode,clock,create,previous,collect):
    if mode!="PRACTICE":raise ValueError("PRACTICE_REQUIRED")
    root=Path(root)
    receipt=previous(root/PREVIOUS)
    if (receipt.get("status")!="QUARANTINED_DATA_ONLY" or receipt.get("manifest_sha256")!=PREVIOUS_SHA
        or receipt.get("archive_envelope_verified") is not True):
        raise ValueError("PREVIOUS_KNOWN_CAPTURE_REQUIRED")
    now=clock()
    if (int(now)-60)*10**9<=METADATA_FLOOR:raise ValueError("CLOCK_BEFORE_METADATA_FLOOR")
    plan=create(now)
    if (plan.get("prior_max_timestamp_ns",0)<KNOWN_MARKET_FLOOR
        or PREVIOUS_SHA not in plan.get("prior_manifest_sha256",[])
        or any(plan.get(k) is not v for k,v in dict(authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True,global_boundary_certified=False,confirmatory_evidence=False).items())):
        raise ValueError("PLAN_MISSING_KNOWN_BOUNDARY")
    return collect(root/NAME)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run",action="store_true")
    a=p.parse_args()
    if not a.run:p.error("Explicit --run required; data only, never orders")
    from config import MODO_CUENTA
    from capturar_cuarentena_practice_v1 import create,existing_archive,capture_once,is_link
    from bloqueo_intravela_v2 import CaptureLock,DEFAULT_LOCK
    def previous(path):
        if is_link(path):raise ValueError("UNSAFE_PREVIOUS_PATH")
        return existing_archive(path)
    print("PRACTICE: captura adicional de cotizaciones, 4 horas. SIN OPERACIONES.",flush=True)
    with CaptureLock(DEFAULT_LOCK.with_name(".intravela_v2.schedule.lock")):
        result=run_once(ROOT,mode=MODO_CUENTA,clock=time.time,create=create,previous=previous,collect=capture_once)
    print(json.dumps(result,indent=2,allow_nan=False))
    if result["status"]!="QUARANTINED_DATA_ONLY":raise SystemExit(1)
    print("Archivo para compartir:",Path(NAME)/result["archive"])
if __name__=="__main__":main()
