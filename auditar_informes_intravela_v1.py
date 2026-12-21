"""Offline sidecar diagnostics; report agreement never certifies the inventory."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from collections import Counter
from inventariar_fuentes_reversion_v1 import unsafe_link

MAX_REPORT=2*1024*1024
SESSION=re.compile(r"pilot_[A-Za-z0-9_-]{1,74}")
HASH=re.compile(r"[a-f0-9]{64}")

def inspect_report(report,source,*,kind):
    """Check explicit evidence against an already verified source, not filenames."""
    if not isinstance(report,dict) or not isinstance(source,dict):
        raise ValueError("INVALID_REPORT")
    session=source.get("session")
    if not isinstance(session,str) or not SESSION.fullmatch(session) or report.get("session")!=session:
        raise ValueError("SESSION_MISMATCH")
    if (report.get("authorizes_trades") is not False
            or report.get("authorizes_learning") is not False
            or report.get("evaluation_sealed") is not True):
        raise ValueError("INVALID_REPORT_AUTHORITY")
    count=source.get("records")
    if type(count) is not int or count<=0:
        raise ValueError("INVALID_SOURCE_COUNT")
    status=report.get("status")
    if kind=="audit" and status=="PILOT_ACCEPTED":
        if source.get("kind")!="SEALED_INTRAVELA_DEVELOPMENT":
            raise ValueError("ACCEPTED_REPORT_FOR_INCOMPLETE_SOURCE")
        h=source.get("manifest_sha256")
        if not isinstance(h,str) or not HASH.fullmatch(h) or report.get("manifest_sha256")!=h:
            raise ValueError("MANIFEST_HASH_MISMATCH")
        if type(report.get("records")) is not int or report["records"]!=count:
            raise ValueError("RECORD_COUNT_MISMATCH")
        return {"status":"LINKED_ACCEPTED_REPORT","records":count}
    if kind=="failure" and status=="CAPTURE_INTERRUPTED":
        if source.get("kind")!="LOCAL_SEALED_PREFIX":
            raise ValueError("FAILURE_REPORT_FOR_COMPLETE_SOURCE")
        values=[report.get(k) for k in ("accepted","written","ignored")]
        if any(type(v) is not int or v<0 for v in values):
            raise ValueError("INVALID_FAILURE_COUNTS")
        accepted,written,ignored=values
        if written!=count or accepted<written:
            raise ValueError("FAILURE_COUNT_MISMATCH")
        return {"status":"LINKED_INTERRUPTION_COUNTS_ONLY","sealed_records":count,
                "accepted":accepted,"written":written,"ignored":ignored,
                "accepted_minus_written":accepted-written,
                "suffix_verified":False}
    # Failure-only audit has no manifest hash or record count. Do not promote.
    return {"status":"INSUFFICIENT_REPORT_EVIDENCE"}

def inspect_inventory(root,inventory):
    root=Path(root).resolve()
    # Use exact sibling path, never just a matching session name.
    sources={}
    for s in inventory["sources"]:
        if s.get("kind") not in ("SEALED_INTRAVELA_DEVELOPMENT","LOCAL_SEALED_PREFIX"):
            continue
        for path in [s.get("source"),*s.get("local_copies",[])]:
            if isinstance(path,str):
                # Legacy seed metadata can omit session; the exact bound
                # pilot directory supplies only a diagnostic identity.
                name=Path(path).name
                if not SESSION.fullmatch(name):continue
                if s.get("session") not in (None,name):continue
                if path not in sources:
                    sources[path]=dict(s,session=name)
                elif sources[path] is not None and sources[path]["manifest_sha256"]!=s["manifest_sha256"]:
                    sources[path]=None
    out=[]
    for r in inventory["review"]:
        rel=r["path"]
        match=re.fullmatch(r"(.+?)_(audit|failure)\.json",rel)
        if not match:continue
        base,kind=match.groups()
        path=Path(rel)
        result={"path":rel}
        try:
            if path.is_absolute() or ".." in path.parts or "\\" in rel or ":" in rel:
                raise ValueError("UNSAFE_REPORT_PATH")
            if not sources.get(base):raise ValueError("SOURCE_NOT_LINKED")
            current=root
            for component in path.parts:
                current=current/component
                if unsafe_link(current):raise ValueError("LINK_NOT_ALLOWED")
            if not current.is_file():raise ValueError("REPORT_NOT_FILE")
            with current.open("rb") as f:raw=f.read(MAX_REPORT+1)
            if len(raw)>MAX_REPORT:raise ValueError("REPORT_BUDGET_EXCEEDED")
            result.update(inspect_report(json.loads(raw),sources[base],kind=kind))
            result["report_sha256"]=hashlib.sha256(raw).hexdigest()
        except (ValueError,KeyError,TypeError,OSError) as exc:
            result["status"]="REPORT_REVIEW_REQUIRED"
            result["error_type"]=type(exc).__name__
        out.append(result)
    return {"status":"SIDECAR_DIAGNOSTICS_ONLY","global_boundary_certified":False,
            "authorizes_trades":False,"authorizes_learning":False,
            "evaluation_sealed":True,"counts":dict(Counter(r["status"] for r in out)),
            "reports":out,"inventory_modified":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=Path("."))
    p.add_argument("--inventory",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    result=inspect_inventory(a.root,json.loads(a.inventory.read_bytes()))
    with a.output.open("x",encoding="utf-8") as f:
        json.dump(result,f,indent=2,allow_nan=False)
    print(json.dumps(result["counts"]))

if __name__=="__main__": main()
