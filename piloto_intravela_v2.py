"""PRACTICE-only pilot, separate from production and independent evaluation."""
import argparse
import hashlib
import json
import time
import uuid
from pathlib import Path
from math import isfinite
from collections import Counter
from almacenar_intravela_v2 import verify,atomic_json,open_segment
from recibir_intravela_v2 import capture,ACTIVOS,validate_duration
from esquema_intravela_v2 import SIZES
from bloqueo_intravela_v2 import CaptureLock
from recursos_disco_intravela_v2 import DiskBudget,MIB,GIB
from energia_intravela_v2 import prevent_idle_sleep
from diagnosticar_arranque_intravela_v2 import StartupDiagnostic

def audit(path,initial,final):
    path=Path(path)
    m=verify(path)
    assets={a:Counter() for a in ACTIVOS}
    units=Counter()
    clocks=0
    startup=StartupDiagnostic((*ACTIVOS,"timeSync"))
    for s in m["segments"]:
        with open_segment(path/s["file"],"rt") as f:
            for line in f:
                r=json.loads(line)
                startup.add(r)
                units[str(r["quality"]["timestamp_unit_candidate"])]+=1
                if r["channel"]=="timeSync":
                    clocks+=1
                else:
                    a=assets[r["asset"]]
                    a["messages"]+=1
                    for size in r["payload"]["candles"]:
                        a["size_"+size]+=1
    reasons=[]
    if not all(type(x) in (int,float) and isfinite(x) for x in (initial,final)) or initial!=final:
        reasons.append("BALANCE_UNVERIFIED" if initial is None or final is None else "BALANCE_MISMATCH")
    if not clocks:
        reasons.append("NO_TIMESYNC")
    for a,c in assets.items():
        if not c["messages"] or any(not c["size_"+str(s)] for s in SIZES):
            reasons.append("MISSING_COVERAGE:"+a)
    return dict(status="PILOT_ACCEPTED" if not reasons else "PILOT_REJECTED",
                reasons=reasons,session=m["session"],records=m["records"],
                manifest_sha256=hashlib.sha256((path/"manifest.json").read_bytes()).hexdigest(),
                balance_initial=initial,balance_final=final,assets={k:dict(v) for k,v in assets.items()},
                timesync=clocks,units=dict(units),annotation=m["annotation"],
                bytes=sum(s["bytes"] for s in m["segments"]),segments=len(m["segments"]),
                stored_bytes=sum(s.get("stored_bytes",s["bytes"]) for s in m["segments"]),
                compression=m.get("compression"),
                startup_diagnostic=startup.report(include_blocks=False),
                evaluation_sealed=True,authorizes_trades=False,authorizes_learning=False,
                limitations=["Availability pilot only; not evidence of continuous ticks, synchronization or predictive edge"])

def run(iq,root,seconds,*,initial_balance=None,compression_level=None,disk_budget=None,extended=False,deep_context=False):
    validate_duration(seconds,extended=extended,deep_context=deep_context,compression_level=compression_level,disk_budget=disk_budget)
    if iq.get_balance_mode()!="PRACTICE":
        raise RuntimeError("PRACTICE_REQUIRED")
    root=Path(root)
    root.mkdir(parents=True,exist_ok=True)
    session="pilot_"+uuid.uuid4().hex
    report_path=root/(session+"_audit.json")
    lock=root/".pilot.lock"
    with lock.open("x"):
        pass
    try:
        atomic_json(report_path,dict(status="PILOT_PENDING",session=session,
                    evaluation_sealed=True,authorizes_trades=False,authorizes_learning=False))
        initial=iq.get_balance() if initial_balance is None else initial_balance
        if type(initial) not in (int,float) or not isfinite(initial) or initial<0:
            raise RuntimeError("INVALID_BALANCE")
        if not iq.check_connect() or iq.get_balance_mode()!="PRACTICE":
            raise RuntimeError("SESSION_LOST_BEFORE_CAPTURE")
        options={"extended":True} if extended else {}
        if deep_context:
            options["deep_context"]=True
        if compression_level is not None:
            options["compression_level"]=compression_level
        if disk_budget is not None:
            options["disk_budget"]=disk_budget
        result=capture(iq,root,session,seconds,**options)
        final=None
        balance_error=None
        try:
            if iq.get_balance_mode()!="PRACTICE" or not iq.check_connect():
                raise RuntimeError("SESSION_LOST")
            final=iq.get_balance()
            if type(final) not in (int,float) or not isfinite(final) or final<0:
                final=None
                raise ValueError("INVALID_FINAL_BALANCE")
        except Exception as exc:
            balance_error=type(exc).__name__
            final=None
        report=audit(root/session,initial,final)
        if deep_context:
            report["requested_seconds"]=seconds
            report["deep_context"]=True
        report["balance_final_error"]=balance_error
        report["initial_balance_source"]="connection_bootstrap" if initial_balance is not None else "fresh_query"
        report["queue"]={k:result[k] for k in ("accepted","ignored","written","highwater")}
        report["queue"]["large_catalog_ignored"]=result.get("large_catalog_ignored",0)
        report["timing"]=result.get("timing",{})
        report["activity"]=result.get("activity",{})
        atomic_json(report_path,report)
        return report
    except BaseException as exc:
        atomic_json(report_path,dict(status="PILOT_FAILED",session=session,
                    error_type=type(exc).__name__,evaluation_sealed=True,
                    authorizes_trades=False,authorizes_learning=False))
        raise
    finally:
        lock.unlink()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--seconds",type=int,default=300)
    p.add_argument("--extended",action="store_true",help="Standalone research capture only; requires gzip and disk budget")
    p.add_argument("--deep-context",action="store_true",help="Explicit extended capture of 3601 to 14400 seconds")
    p.add_argument("--root",default="data_intravela_piloto_v2")
    p.add_argument("--gzip-level",type=int,choices=range(1,10))
    p.add_argument("--min-free-mib",type=int,default=2048)
    p.add_argument("--max-session-mib",type=int,default=128)
    p.add_argument("--resume-root")
    p.add_argument("--resume-index",type=int)
    p.add_argument("--resume-sha256")
    args=p.parse_args()
    resume=(args.resume_root,args.resume_index,args.resume_sha256)
    if any(v is not None for v in resume) and not all(v is not None for v in resume):
        raise ValueError("INCOMPLETE_RESUME_ADMISSION")
    if args.extended and any(v is not None for v in resume):
        raise ValueError("EXTENDED_RESUME_FORBIDDEN")
    from config import MODO_CUENTA
    if MODO_CUENTA!="PRACTICE":
        raise RuntimeError("PRACTICE_REQUIRED")
    budget=DiskBudget(min_free=args.min_free_mib*MIB,max_session=args.max_session_mib*MIB)
    validate_duration(args.seconds,extended=args.extended,deep_context=args.deep_context,compression_level=args.gzip_level,disk_budget=budget)
    with CaptureLock(), prevent_idle_sleep(args.extended) as sleep_prevented:
        if sleep_prevented:
            print("WINDOWS_IDLE_SLEEP_PREVENTION_ACTIVE",flush=True)
        if args.resume_root is not None:
            from validar_admision_piloto_reanudable_v2 import validate_admission
            root=Path(args.resume_root).resolve()
            dest=Path(args.root).resolve()
            block=root/f"block_{args.resume_index:04d}"
            if (dest.parent.parent!=block or not dest.parent.name.startswith("supervisor_")
                    or dest.name!="attempt_01"):
                raise ValueError("RESUME_DESTINATION_MISMATCH")
            validate_admission(root,index=args.resume_index,
                               expected_progress_sha256=args.resume_sha256,now_ns=time.time_ns())
        budget.check(Path(args.root).resolve(),stored=0,raw=0)
        import conexion
        import estado
        try:
            conexion.conectar()
            if estado.Iq is None:
                raise RuntimeError("NO_CONNECTION")
            if estado.balance_inicial is None:
                raise RuntimeError("NO_BOOTSTRAP_BALANCE")
            report=run(estado.Iq,args.root,args.seconds,initial_balance=estado.balance_inicial,compression_level=args.gzip_level,disk_budget=budget,extended=args.extended,deep_context=args.deep_context)
            print(json.dumps(report,indent=2,allow_nan=False))
            if report["status"]!="PILOT_ACCEPTED":
                raise SystemExit(1)
        finally:
            if estado.Iq is not None:
                estado.Iq.api.close(timeout=2.0)


if __name__=="__main__":
    main()

