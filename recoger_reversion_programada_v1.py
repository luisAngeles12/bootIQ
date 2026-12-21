"""UTC scheduled data-only PRACTICE collection; never calls a detector/order.

Only a valid externally preregistered plan is admitted. One attempt per
slot; persisted RUNNING before launch. An interrupted or missed slot
invalidates the horizon instead of silently repeating/replacing evidence.
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path
from math import isfinite
from almacenar_intravela_v2 import atomic_json
from bloqueo_intravela_v2 import CaptureLock,DEFAULT_LOCK
from validar_reversion_prospectiva_v1 import (
    validate_plan,digest,preflight,CAPTURE_SECONDS,CAPTURE_TIMEOUT,START_GRACE_SECONDS,
)

STATUS_TERMINAL=("FAILED","MISSED","INTERRUPTED_UNVERIFIED")
SCRIPT=Path(__file__).resolve().with_name("supervisor_intravela_v2.py")


def command(root):
    return [sys.executable,str(SCRIPT),"--root",str(root),"--seconds",str(CAPTURE_SECONDS),
            "--attempts","1","--extended","--deep-context","--total-timeout",str(CAPTURE_TIMEOUT),
            "--max-session-mib","128","--min-free-mib","2048"]


def accepted_capture(dest):
    """Admit only unique accepted supervisor and its one complete attempt."""
    from supervisor_intravela_v2 import classify
    supervisors=list(dest.glob("supervisor_*"))
    if len(supervisors)!=1 or supervisors[0].is_symlink():raise ValueError("SUPERVISOR_NOT_UNIQUE")
    s=supervisors[0];r=json.loads((s/"supervisor.json").read_text(encoding="utf-8"))
    if (r["status"]!="ACCEPTED" or r["authorizes_trades"] is not False
        or r["authorizes_learning"] is not False or r["evaluation_sealed"] is not True
        or len(r["attempts"])!=1):raise ValueError("UNVERIFIED_SUPERVISOR")
    attempt=r["attempts"][0]
    if attempt["directory"]!="attempt_01" or attempt["returncode"]!=0 or attempt["outcome"]!="ACCEPTED":
        raise ValueError("UNVERIFIED_ATTEMPT")
    d=s/"attempt_01"
    if classify(d,0)!="ACCEPTED":raise ValueError("UNVERIFIED_PILOT")
    audit,=d.glob("pilot_*_audit.json")
    a=json.loads(audit.read_text(encoding="utf-8"))
    if (a.get("authorizes_trades") is not False or a.get("authorizes_learning") is not False
        or a.get("evaluation_sealed") is not True or a.get("balance_initial")!=a.get("balance_final")
        or not all(type(a.get(k)) in (int,float) and isfinite(a[k]) and a[k]>=0 for k in ("balance_initial","balance_final"))
        or a.get("reasons")!=[] or a.get("requested_seconds")!=CAPTURE_SECONDS
        or a.get("deep_context") is not True):raise ValueError("UNSAFE_PILOT_EVIDENCE")
    if audit.name!=a["session"]+"_audit.json" or Path(a["session"]).name!=a["session"]:
        raise ValueError("INVALID_PILOT_IDENTITY")
    path=d/a["session"]
    if path.is_symlink() or path.parent!=d:raise ValueError("INVALID_PILOT_PATH")
    sha=digest((path/"manifest.json").read_bytes())
    if sha!=a["manifest_sha256"]:raise ValueError("PILOT_HASH_MISMATCH")
    return path,sha


def collect(plan,plan_sha,root,*,clock=time.time,sleep=time.sleep,runner=subprocess.run,
            admit=accepted_capture,check=preflight,once=False,verify_frozen=lambda:None):
    root=Path(root).resolve();root.mkdir(parents=True,exist_ok=True)
    state_path=root/"schedule.json";ledger_path=root/"ledger.json"
    days=[s["day"] for s in plan["slots"]]
    if len(days)!=len(set(days)):raise ValueError("DUPLICATE_SLOT")
    with CaptureLock(root/".schedule.lock"):
        if state_path.exists():
            state=json.loads(state_path.read_text(encoding="utf-8"))
            if (state["plan_sha256"]!=plan_sha or list(state["slots"])!=days
                or state["authorizes_trades"] is not False or state["authorizes_learning"] is not False
                or state["evaluation_sealed"] is not True):raise ValueError("SCHEDULE_STATE_MISMATCH")
        else:
            if ledger_path.exists() or any(root.glob("day_*")):raise ValueError("ORPHAN_SCHEDULE_ARTIFACTS")
            state=dict(plan_sha256=plan_sha,slots={d:dict(status="PENDING") for d in days},
                       authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True)
            atomic_json(state_path,state)

        def persist():
            atomic_json(state_path,state)
            ledger=[dict(day=d,path=r["path"],sha256=r["sha256"]) for d,r in state["slots"].items()
                    if r["status"]=="ACCEPTED"]
            atomic_json(ledger_path,ledger)
            return state

        used=set(plan["prior_manifest_sha256"]);ids=set()
        pending_seen=False
        for d,r in state["slots"].items():
            status=r["status"]
            if status=="ACCEPTED":
                if pending_seen or r["sha256"] in used or r["session"] in ids:raise ValueError("INVALID_ACCEPTED_STATE")
                # Previously admitted data must remain intact. Recheck it
                # on resume without looking at its market direction labels.
                slot=next(s for s in plan["slots"] if s["day"]==d)
                path=Path(r["path"]).resolve()
                if root/f"day_{d}" not in path.parents:raise ValueError("ACCEPTED_PATH_OUTSIDE_SLOT")
                if check(slot,path,r["sha256"],plan["prior_max_timestamp_ns"],used)!=r["session"]:
                    raise ValueError("ACCEPTED_SESSION_CHANGED")
                used.add(r["sha256"]);ids.add(r["session"])
            else:
                pending_seen=True
                if status=="RUNNING":
                    r["status"]="INTERRUPTED_UNVERIFIED"
                    return persist()
                if status in STATUS_TERMINAL:return persist()
                if status!="PENDING":raise ValueError("UNKNOWN_SLOT_STATUS")
        for slot in plan["slots"]:
            d=slot["day"];r=state["slots"][d]
            if r["status"]=="ACCEPTED":continue
            while clock()<slot["start"]:
                if once:return persist()
                sleep(min(60,max(0,slot["start"]-clock())))
            now=clock()
            if now>slot["start"]+START_GRACE_SECONDS or now+CAPTURE_TIMEOUT>=slot["end"]:
                r.update(status="MISSED",observed_at=now)
                return persist()
            verify_frozen()
            now=clock()
            if not slot["start"]<=now<=slot["start"]+START_GRACE_SECONDS or now+CAPTURE_TIMEOUT>=slot["end"]:
                r.update(status="MISSED",observed_at=now)
                return persist()
            dest=root/f"day_{d}"
            if dest.exists():raise ValueError("ORPHAN_SLOT_DIRECTORY")
            # Record intent before mkdir/launch. Crash cannot allow replay.
            r.update(status="RUNNING",started_at=now)
            persist()
            try:
                dest.mkdir()
                with (dest/"supervisor.log").open("wb") as log:
                    result=runner(command(dest),stdout=log,stderr=subprocess.STDOUT,
                                  timeout=CAPTURE_TIMEOUT+60,check=False)
                if result.returncode!=0:raise ValueError("SUPERVISOR_EXIT_NONZERO")
                path,sha=admit(dest)
                path=Path(path).resolve()
                if dest not in path.parents:raise ValueError("CAPTURE_OUTSIDE_SLOT")
                session=check(slot,path,sha,plan["prior_max_timestamp_ns"],used)
                if session in ids:raise ValueError("DUPLICATE_SESSION")
                used.add(sha);ids.add(session)
                r.update(status="ACCEPTED",path=str(path),sha256=sha,session=session,ended_at=clock())
            except KeyboardInterrupt:
                r.update(status="INTERRUPTED_UNVERIFIED",ended_at=clock())
                return persist()
            except (OSError,ValueError,RuntimeError,KeyError,TypeError,subprocess.TimeoutExpired) as exc:
                r.update(status="FAILED",error_type=type(exc).__name__,ended_at=clock())
                return persist()
            persist()
            if once:return state
        return persist()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--plan",type=Path,required=True);p.add_argument("--plan-sha",required=True)
    p.add_argument("--inventory",type=Path,required=True);p.add_argument("--root",type=Path,required=True)
    p.add_argument("--once",action="store_true",help="Check or run one due slot; never wait")
    p.add_argument("--run",action="store_true",help="Explicitly enable data-only PRACTICE collection")
    a=p.parse_args()
    raw=a.plan.read_bytes();inv=a.inventory.read_bytes();spec=json.loads(raw)
    validate_plan(spec,a.plan_sha,raw,inv)
    if not a.run:raise ValueError("EXPLICIT_DATA_COLLECTION_REQUIRED")
    from config import MODO_CUENTA
    if MODO_CUENTA!="PRACTICE":raise RuntimeError("PRACTICE_REQUIRED")
    def verify_frozen():
        validate_plan(spec,a.plan_sha,a.plan.read_bytes(),a.inventory.read_bytes())
    # Global local checkout lock prevents a second schedule with another root.
    with CaptureLock(DEFAULT_LOCK.with_name(".intravela_v2.schedule.lock")):
        state=collect(spec,a.plan_sha,a.root,once=a.once,verify_frozen=verify_frozen)
    print(json.dumps(state,indent=2,allow_nan=False))
    if any(r["status"] in STATUS_TERMINAL for r in state["slots"].values()):raise SystemExit(1)

if __name__=="__main__":main()
