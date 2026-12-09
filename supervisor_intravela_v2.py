"""Bounded experimental supervisor. Each attempt is a fresh subprocess and directory."""
import argparse
import json
import subprocess
import sys
import time
import uuid
from pathlib import Path
from almacenar_intravela_v2 import atomic_json
from bloqueo_intravela_v2 import CaptureLock,DEFAULT_LOCK

def classify(root,returncode):
    root=Path(root)
    if (root/".pilot.lock").exists():
        return "STOP_LOCK_PRESENT"
    audits=list(root.glob("pilot_*_audit.json"))
    failures=list(root.glob("pilot_*_failure.json"))
    if len(audits)!=1:
        return "STOP_UNVERIFIED"
    try:
        a=json.loads(audits[0].read_text(encoding="utf-8"))
        session=a["session"]
        if audits[0].name!=session+"_audit.json":
            return "STOP_UNVERIFIED"
        if returncode==0 and a["status"]=="PILOT_ACCEPTED" and not failures:
            return "ACCEPTED"
        if returncode!=0 and a["status"]=="PILOT_FAILED" and len(failures)==1:
            f=json.loads(failures[0].read_text(encoding="utf-8"))
            if (failures[0].name==session+"_failure.json" and f["session"]==session
                and f["status"]=="CAPTURE_INTERRUPTED" and f["reason"]=="SESSION_LOST"
                and f["consumer_alive"] is False
                and f["accepted"]==f["ignored"]+f["written"]):
                return "RETRY_CONNECTION_LOST"
    except (OSError,ValueError,KeyError,TypeError):
        pass
    return "STOP_UNVERIFIED"

def supervise(root,seconds,*,attempts=3,runner=subprocess.run,sleeper=time.sleep):
    if type(seconds) is not int or not 10<=seconds<=900:
        raise ValueError("INVALID_DURATION")
    if type(attempts) is not int or not 1<=attempts<=5:
        raise ValueError("INVALID_ATTEMPTS")
    root=Path(root)/("supervisor_"+uuid.uuid4().hex)
    root.mkdir(parents=True,exist_ok=False)
    history=[]
    def persist(status):
        report=dict(status=status,attempts=history,authorizes_trades=False,
                    authorizes_learning=False,evaluation_sealed=True)
        atomic_json(root/"supervisor.json",report)
        return report
    persist("RUNNING")
    for i in range(1,attempts+1):
        dest=root/f"attempt_{i:02d}"
        dest.mkdir()
        record=dict(attempt=i,directory=dest.name,started_ns=time.time_ns())
        history.append(record)
        persist("RUNNING")
        try:
            proc=runner([sys.executable,str(Path(__file__).resolve().with_name("piloto_intravela_v2.py")),
                         "--seconds",str(seconds),"--root",str(dest.resolve()),"--gzip-level","6"],
                        timeout=seconds+300,check=False)
            record["returncode"]=proc.returncode
            outcome=classify(dest,proc.returncode)
        except subprocess.TimeoutExpired:
            outcome="STOP_TIMEOUT"
        except OSError:
            outcome="STOP_LAUNCH_FAILURE"
        record.update(outcome=outcome,ended_ns=time.time_ns())
        if outcome=="ACCEPTED":
            return persist("ACCEPTED")
        if outcome!="RETRY_CONNECTION_LOST":
            return persist(outcome)
        if i==attempts:
            return persist("RETRY_LIMIT")
        delay=min(30,5*2**(i-1))
        record["retry_delay_seconds"]=delay
        persist("WAIT_RETRY")
        sleeper(delay)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",default="data_intravela_supervisor_v2")
    p.add_argument("--seconds",type=int,default=300)
    p.add_argument("--attempts",type=int,default=3)
    a=p.parse_args()
    from config import MODO_CUENTA
    if MODO_CUENTA!="PRACTICE":
        raise RuntimeError("PRACTICE_REQUIRED")
    with CaptureLock(DEFAULT_LOCK.with_name(".intravela_v2.supervisor.lock")):
        report=supervise(a.root,a.seconds,attempts=a.attempts)
    print(json.dumps(report,indent=2,allow_nan=False))
    if report["status"]!="ACCEPTED":
        raise SystemExit(1)

if __name__=="__main__":
    main()
