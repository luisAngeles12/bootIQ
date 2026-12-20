"""Bounded experimental supervisor. Each attempt is a fresh subprocess and directory."""
import argparse
import json
import re
import subprocess
import sys
import time
import uuid
from pathlib import Path
from math import isfinite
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

def assess_startup_probe(root):
    """Verify the completed capture independently of the compact pilot summary."""
    from diagnosticar_arranque_intravela_v2 import audit, BLOCK_NS, NS
    root=Path(root)
    if classify(root,0)!="ACCEPTED":
        return dict(status="STOP_UNVERIFIED")
    try:
        p,=root.glob("pilot_*_audit.json")
        a=json.loads(p.read_text(encoding="utf-8"))
        session=a["session"]
        if (not re.fullmatch(r"pilot_[0-9a-f]{32}",session)
                or a["authorizes_trades"] is not False or a["authorizes_learning"] is not False
                or a["evaluation_sealed"] is not True or a["reasons"]!=[]
                or (root/session).is_symlink()
                or not all(type(x) in (int,float) and isfinite(x) and x>=0
                           for x in (a["balance_initial"],a["balance_final"]))
                or a["balance_initial"]!=a["balance_final"]):
            raise ValueError("UNSAFE_PROBE_AUDIT")
        observed=audit(root/session,a["manifest_sha256"])
        observed.pop("blocks")
        sha=observed.pop("manifest_sha256")
        if (observed!=a["startup_diagnostic"] or observed["session"]!=session
                or observed["records"]!=a["records"]):
            raise ValueError("PROBE_REPORT_MISMATCH")
        long_enough=observed["receipt_span_ns"]>=900*NS-BLOCK_NS
        confirmed=(long_enough and observed["first_stability_observation"] is not None
                   and observed["terminal_status"]=="STABILITY_OBSERVED")
        return dict(status="STARTUP_PROBE_CONFIRMED" if confirmed else "STARTUP_PROBE_UNCONFIRMED",
                    session=session,manifest_sha256=sha,coverage_sufficient=long_enough,
                    diagnostic=observed,authorizes_trades=False,authorizes_learning=False,
                    evaluation_sealed=True)
    except (OSError,ValueError,KeyError,TypeError,EOFError,OverflowError):
        return dict(status="STOP_UNVERIFIED")


def supervise(root,seconds,*,attempts=3,runner=subprocess.run,sleeper=time.sleep,
              total_timeout=None,clock=time.monotonic,wall_clock=time.time_ns,
              resume_index=None,resume_sha256=None,extended=False,deep_context=False,
              min_free_mib=2048,max_session_mib=512,startup_probe=False):
    if type(startup_probe) is not bool or (startup_probe and
            (seconds!=900 or attempts!=1 or total_timeout!=1200 or extended or deep_context
             or resume_index is not None or resume_sha256 is not None)):
        raise ValueError("STARTUP_PROBE_REQUIRES_900_SECONDS_SINGLE_ATTEMPT_1200_TIMEOUT")
    if type(deep_context) is not bool or (deep_context and extended is not True):
        raise ValueError("DEEP_CONTEXT_REQUIRES_EXTENDED")
    limit=14400 if deep_context else (3600 if extended else 900)
    minimum=3601 if deep_context else 10
    if type(extended) is not bool or type(seconds) is not int or not minimum<=seconds<=limit:
        raise ValueError("INVALID_DURATION")
    if type(attempts) is not int or not 1<=attempts<=5:
        raise ValueError("INVALID_ATTEMPTS")
    if total_timeout is not None and (type(total_timeout) is not int or total_timeout < seconds):
        raise ValueError("INVALID_TOTAL_TIMEOUT")
    if deep_context and (attempts!=1 or total_timeout is None or total_timeout<seconds+300):
        raise ValueError("DEEP_CONTEXT_REQUIRES_SINGLE_ATTEMPT_AND_TIMEOUT")
    extended_args=[]
    if extended:
        if resume_index is not None or resume_sha256 is not None:
            raise ValueError("EXTENDED_RESUME_FORBIDDEN")
        if total_timeout is None:
            raise ValueError("EXTENDED_REQUIRES_TOTAL_TIMEOUT")
        if (type(min_free_mib) is not int or min_free_mib<2048
                or type(max_session_mib) is not int or not 128<=max_session_mib<=512):
            raise ValueError("INVALID_EXTENDED_DISK_LIMITS")
        extended_args=["--extended","--min-free-mib",str(min_free_mib),
                       "--max-session-mib",str(max_session_mib)]
        if deep_context:
            extended_args.append("--deep-context")
    resume_args=[]
    if resume_index is not None or resume_sha256 is not None:
        if (type(resume_index) is not int or resume_index<0
                or not isinstance(resume_sha256,str) or len(resume_sha256)!=64
                or any(ch not in "0123456789abcdef" for ch in resume_sha256)
                or attempts!=1 or total_timeout is None):
            raise ValueError("INVALID_RESUME_SUPERVISION")
        block=Path(root)
        if block.is_symlink() or not block.is_dir() or block.name!=f"block_{resume_index:04d}":
            raise ValueError("INVALID_RESUME_BLOCK")
        resume_args=["--resume-root",str(block.parent.resolve()),
                     "--resume-index",str(resume_index),"--resume-sha256",resume_sha256]
    deadline = None if total_timeout is None else clock()+total_timeout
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
        if deadline is not None and deadline-clock() < seconds:
            return persist("STOP_TOTAL_TIMEOUT")
        dest=root/f"attempt_{i:02d}"
        dest.mkdir()
        record=dict(attempt=i,directory=dest.name,started_ns=wall_clock())
        history.append(record)
        persist("RUNNING")
        try:
            timeout=seconds+300
            if deadline is not None:
                timeout=min(timeout,deadline-clock())
                if timeout < seconds:
                    record.update(outcome="STOP_TOTAL_TIMEOUT",ended_ns=wall_clock())
                    return persist("STOP_TOTAL_TIMEOUT")
            proc=runner([sys.executable,str(Path(__file__).resolve().with_name("piloto_intravela_v2.py")),
                         "--seconds",str(seconds),"--root",str(dest.resolve()),"--gzip-level","6"]+resume_args+extended_args,
                        timeout=timeout,check=False)
            record["returncode"]=proc.returncode
            outcome=classify(dest,proc.returncode)
        except KeyboardInterrupt:
            # Cancellation is never accepted or retried; child finalization is
            # not assumed and its existing artifacts remain untouched.
            record.update(outcome="STOP_INTERRUPTED",ended_ns=wall_clock())
            return persist("STOP_INTERRUPTED")
        except subprocess.TimeoutExpired:
            outcome="STOP_TIMEOUT"
        except OSError:
            outcome="STOP_LAUNCH_FAILURE"
        record.update(outcome=outcome,ended_ns=wall_clock())
        if deadline is not None and clock() >= deadline:
            record["outcome"]="STOP_TOTAL_TIMEOUT"
            return persist("STOP_TOTAL_TIMEOUT")
        if outcome=="ACCEPTED":
            if not startup_probe:
                return persist("ACCEPTED")
            try:
                probe=assess_startup_probe(dest)
            except KeyboardInterrupt:
                record.update(outcome="STOP_INTERRUPTED",ended_ns=wall_clock())
                return persist("STOP_INTERRUPTED")
            record["startup_probe"]=probe
            record["ended_ns"]=wall_clock()
            record["outcome"]=probe["status"] if clock()<deadline else "STOP_TOTAL_TIMEOUT"
            return persist(record["outcome"])
        if outcome!="RETRY_CONNECTION_LOST":
            return persist(outcome)
        if i==attempts:
            return persist("RETRY_LIMIT")
        delay=min(30,5*2**(i-1))
        record["retry_delay_seconds"]=delay
        persist("WAIT_RETRY")
        if deadline is not None and deadline-clock() < delay+seconds:
            return persist("STOP_TOTAL_TIMEOUT")
        try:
            sleeper(delay)
        except KeyboardInterrupt:
            return persist("STOP_INTERRUPTED")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",default="data_intravela_supervisor_v2")
    p.add_argument("--startup-probe",action="store_true",
                   help="15-minute data-only diagnostic; requires --seconds 900 --attempts 1 --total-timeout 1200")
    p.add_argument("--seconds",type=int,default=300)
    p.add_argument("--attempts",type=int,default=3)
    p.add_argument("--total-timeout",type=int,default=None,
                   help="Maximum elapsed seconds across diagnostic attempts")
    p.add_argument("--extended",action="store_true")
    p.add_argument("--deep-context",action="store_true",help="Explicit extended capture of 3601 to 14400 seconds; one attempt")
    p.add_argument("--min-free-mib",type=int,default=2048)
    p.add_argument("--max-session-mib",type=int,default=512)
    a=p.parse_args()
    from config import MODO_CUENTA
    if MODO_CUENTA!="PRACTICE":
        raise RuntimeError("PRACTICE_REQUIRED")
    with CaptureLock(DEFAULT_LOCK.with_name(".intravela_v2.supervisor.lock")):
        report=supervise(a.root,a.seconds,attempts=a.attempts,total_timeout=a.total_timeout,extended=a.extended,deep_context=a.deep_context,
                         min_free_mib=a.min_free_mib,max_session_mib=a.max_session_mib,startup_probe=a.startup_probe)
    print(json.dumps(report,indent=2,allow_nan=False))
    if report["status"] not in ("ACCEPTED","STARTUP_PROBE_CONFIRMED"):
        raise SystemExit(1)

if __name__=="__main__":
    main()

