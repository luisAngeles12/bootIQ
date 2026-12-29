"""Read-only remaining source inspection, never a recovery or evaluation.

Unsealed files produce observed timestamp bounds only, even when every line
parses. JSON reports produce reference metadata only. Archive/backup formats
not yet semantically verified are left explicit review blockers.
"""
import argparse
from collections import Counter
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import stat
import zlib
from conciliar_bloqueos_captura_v1 import reconcile
from revisar_bloqueos_captura_v1 import locate,snapshot,SEGMENT,digest,inspect_capture
from revisar_inventario_pendiente_v1 import triage,inspect_json,safe_relative,PILOT
from inventariar_fuentes_reversion_v1 import MIN_SEC,MAX_SEC,NS
from esquema_intravela_v2 import canonical
from normalizar_intravela_v2 import timestamp

MAX_STORED=64*1024*1024
MAX_RAW=64*1024*1024
MAX_LINE=2*1024*1024


def observed_segment(path,session):
    try:
        before=path.lstat()
        if (not stat.S_ISREG(before.st_mode) or getattr(before,"st_file_attributes",0)&1024
                or before.st_size>MAX_STORED):
            raise ValueError("UNSAFE_SEGMENT")
        with path.open("rb") as f:raw=f.read(MAX_STORED+1)
        if len(raw)>MAX_STORED:raise ValueError("STORED_LIMIT")
        stream=io.BytesIO(raw)
        if path.name.endswith((".gz",".gz.part")):stream=gzip.GzipFile(fileobj=stream)
        valid=bad=byte_count=0;maximum=None;last_sequence=0
        with stream:
            while True:
                line=stream.readline(MAX_LINE+1)
                if not line:break
                byte_count+=len(line)
                if len(line)>MAX_LINE or byte_count>MAX_RAW:raise ValueError("RAW_LIMIT")
                try:
                    if not line.endswith(b"\n"):raise ValueError("PARTIAL_LINE")
                    row=json.loads(line)
                    if (row["session"]!=session or row["schema"]!=1 or row["status"]!="DEVELOPMENT_ONLY"
                        or type(row["sequence"]) is not int or row["sequence"]<=last_sequence
                        or row["channel"] not in ("timeSync","candles-generated")):
                        raise ValueError("INVALID_RECORD")
                    expected=digest(canonical({k:row[k] for k in ("channel","asset","payload")}))
                    if row["event_sha256"]!=expected:raise ValueError("EVENT_HASH_MISMATCH")
                    recv=row["receive_ns"]
                    event_raw=row["payload"]["at"] if row["channel"]=="candles-generated" else row["payload"]["server_time_raw"]
                    _,candidate=timestamp(event_raw,recv)
                    if type(recv) is not int or candidate!=row["quality"]["event_ns_candidate"]:raise ValueError("EVENT_TIME_MISMATCH")
                    values=[recv,candidate]
                    if row["channel"]=="candles-generated":
                        for c in row["payload"]["candles"].values():
                            if type(c["to"]) is not int:raise ValueError("INVALID_CANDLE")
                            values.append(c["to"]*NS)
                    if any(type(v) is not int or not MIN_SEC*NS<=v<MAX_SEC*NS for v in values):
                        raise ValueError("INVALID_TIMESTAMP")
                    last_sequence=row["sequence"];valid+=1
                    maximum=max(values+([maximum] if maximum is not None else []))
                except (ValueError,TypeError,KeyError,AttributeError,OverflowError,RecursionError):
                    bad+=1
        after=path.lstat()
        with path.open("rb") as f:again=f.read(MAX_STORED+1)
        if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns) or again!=raw:
            raise ValueError("SEGMENT_CHANGED")
        return dict(inspection="UNSEALED_TIMESTAMP_OBSERVATION_ONLY",sha256=digest(raw),
                    observed_rows=valid,unresolved_rows=bad,observed_max_timestamp_ns=maximum,
                    certified=False)
    except (ValueError,OSError,EOFError,zlib.error,OverflowError,RecursionError):
        return dict(inspection="SEGMENT_UNRESOLVED",certified=False)


def inspect_remaining(raw,report,root):
    reconciliation=reconcile(raw,report)
    inventory=json.loads(raw);root=Path(root).resolve(strict=True)
    if not root.is_dir():raise ValueError("ROOT_NOT_DIRECTORY")
    results=[]
    references={s["manifest_sha256"] for s in inventory["sources"]}
    sessions=set()
    for s in inventory["sources"]:
        for name in [s["source"],*s.get("local_copies",[])]:sessions.update(PILOT.findall(name))
        if s.get("session"):sessions.add(s["session"])
    for r in report["review"]:
        if r["inspection"] not in ("SEALED_PREFIX_REVERIFIED","EMPTY_SEALED_PREFIX_VERIFIED","MANIFEST_ABSENT"):continue
        if not r.get("unsealed_segment_file_count",r.get("unverified_segment_files",0)):continue
        try:
            # Recheck original evidence; never inspect tails belonging to a changed capture.
            now=inspect_capture(root,r)
            if any(now.get(k)!=v for k,v in r.items() if k not in
                    ("path","reason","disposition","known_manifest_sha256","known_records","known_max_timestamp_ns")):
                raise ValueError("CAPTURE_CHANGED")
            p=locate(root,r["path"]);before=snapshot(p)
            names=set()
            if "manifest.json" in before:
                names={s["file"] for s in json.loads((p/"manifest.json").read_bytes())["segments"]}
            tails=sorted(n for n in before if SEGMENT.fullmatch(n) and n not in names)
            items=[dict(file=n,**observed_segment(p/n,p.name)) for n in tails]
            if snapshot(p)!=before:raise ValueError("CAPTURE_CHANGED")
            results.append(dict(path=r["path"],inspection="EXTRA_SEGMENTS_PROFILED",segments=items))
        except (ValueError,OSError,TypeError,KeyError,RecursionError):
            results.append(dict(path=r["path"],inspection="CAPTURE_CHANGED_OR_UNRESOLVED",segments=[]))
    other=[]
    for r in triage(inventory)["review"]:
        if r["category"]!="OTHER":continue
        path=safe_relative(r["path"])
        item={"path":r["path"],"disposition":"REVIEW_REQUIRED"}
        if path.suffix==".json":
            item.update(inspect_json(root,path,sessions,references))
        else:
            # Do not interpret arbitrary backups, archives or raw data as reports.
            item["inspection"]="FORMAT_REQUIRES_SEMANTIC_REVIEW"
        other.append(item)
    return dict(status="REMAINING_ARTIFACT_DIAGNOSTIC_ONLY",global_boundary_certified=False,
                authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True,
                resolved_count=0,capture_count=len(results),
                segment_counts=dict(Counter(x["inspection"] for r in results for x in r["segments"])),
                other_counts=dict(Counter(x["inspection"] for x in other)),
                capture_review=results,other_review=other)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("inventory",type=Path);p.add_argument("diagnostic",type=Path)
    p.add_argument("--root",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();raw=a.inventory.read_bytes();report=a.diagnostic.read_bytes()
    result=inspect_remaining(raw,json.loads(report),a.root)
    result["input_sha256"]={"inventory":digest(raw),"diagnostic":digest(report)}
    with a.output.open("x",encoding="utf-8") as f:json.dump(result,f,indent=2,allow_nan=False)
    print(json.dumps({k:v for k,v in result.items() if k not in ("capture_review","other_review")},indent=2))

if __name__=="__main__":main()
