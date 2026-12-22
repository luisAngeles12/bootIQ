"""Offline portability stress test. All files in explicit hashed archives.
Never selects assets, optimizes parameters, trains, or authorizes trades.
"""
import argparse
import csv
import hashlib
import io
import json
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

from cribar_compresion_m1 import ASSETS, screen, validate_bar, seals
from auditar_robustez_familias_intravela import blocks_by_unique_minute, summary
from auditar_confluencia_contextual import classify

MAX_MEMBER=8*1024*1024
MAX_ARCHIVE=64*1024*1024

def load_archive(path, expected):
    path=Path(path)
    if path.stat().st_size>MAX_ARCHIVE: raise ValueError("ARCHIVE_TOO_LARGE")
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected: raise ValueError("ARCHIVE_HASH_MISMATCH")
    sources=[]
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        members=z.infolist()
        if sum(m.file_size for m in members)>MAX_ARCHIVE:raise ValueError("ARCHIVE_TOO_LARGE")
        if len({m.filename for m in members})!=len(members):raise ValueError("DUPLICATE_MEMBER")
        for m in members:
            if m.is_dir():continue
            if not m.filename.endswith(".csv") or m.file_size>MAX_MEMBER:raise ValueError("UNEXPECTED_MEMBER")
            data=z.read(m)
            r=csv.DictReader(io.StringIO(data.decode("utf-8-sig")))
            fields={"activo","from","open","max","min","close"}
            if not r.fieldnames or not fields<=set(r.fieldnames) or len(r.fieldnames)!=len(set(r.fieldnames)):
                raise ValueError("INVALID_CSV_HEADER")
            asset=None;bars=[]
            for row in r:
                if None in row or any(v is None for v in row.values()):raise ValueError("MALFORMED_CSV")
                if asset is None:asset=row["activo"]
                if not asset or row["activo"]!=asset:raise ValueError("MIXED_ASSET_CSV")
                t=int(row["from"])
                b=dict(**{"from":t},end=t+60,open=float(row["open"]),high=float(row["max"]),low=float(row["min"]),close=float(row["close"]))
                validate_bar(b)
                if bars and bars[-1]["from"]>=t:raise ValueError("DUPLICATE_OR_UNSORTED_M1")
                bars.append(b)
            if not bars:raise ValueError("EMPTY_CSV")
            sources.append(dict(archive=path.name,member=m.filename,asset=asset,sha256=hashlib.sha256(data).hexdigest(),bars=bars))
    if not sources:raise ValueError("EMPTY_ARCHIVE")
    return sources

def exclude_overlaps(sources):
    """Exclude the entire intersecting time interval from BOTH sources.
    No source priority, merged histories, or outcome-based choice.
    """
    groups=defaultdict(list)
    for s in sources:
        groups[s["asset"]].append(s)
    result=[]
    for s in sources:
        bars=s["bars"]; first,last=bars[0]["from"],bars[-1]["from"]
        overlap=[]
        for other in groups[s["asset"]]:
            if other is s:continue
            low=max(first,other["bars"][0]["from"])
            high=min(last,other["bars"][-1]["from"])
            if low<=high:overlap.append((low,high))
        kept=[b for b in bars if not any(lo<=b["from"]<=hi for lo,hi in overlap)]
        result.append(dict(s,bars=kept,raw_rows=len(bars),excluded_overlap=len(bars)-len(kept),
                           first_minute=first,last_minute=last))
    return result

def metrics(rows, evaluated=None):
    b=blocks_by_unique_minute(rows)
    complete=[x for x in b["blocks"] if x["complete"]]
    longest=streak=0
    for x in complete:
        streak=streak+1 if x["DIRECTIONAL_MATCH"]>=12 else 0
        longest=max(longest,streak)
    unique=b["unique_minute_outcomes"]
    return dict(outcomes=summary(rows),unique_minute=unique,
                coverage=unique["candidates"]/evaluated if evaluated else None,
                collision_candidates=b["collision_candidates"],complete_blocks=len(complete),
                blocks_at_least_12=sum(x["DIRECTIONAL_MATCH"]>=12 for x in complete),
                longest_passing_streak=longest,
                trailing_partial=sum(not x["complete"] for x in b["blocks"]))


def mechanism_study(families,evaluated,archives_by_session):
    cohorts,conflicts,_,combinations,_=classify(families)
    union=cohorts["UNANIMOUS_UNION"]
    for g in ("REVERSAL","COMPRESSION","PULLBACK"):
        cohorts[g]=[x for x in union if g in x["groups"]]
    out={}
    archives=sorted(set(archives_by_session.values()))
    for name,rows in cohorts.items():
        out[name]=metrics(rows,evaluated)
        out[name]["by_archive"]={a:summary([r for r in rows if archives_by_session[r["session"]]==a]) for a in archives}
    return dict(conflicts=len(conflicts),groups=dict(combinations),cohorts=out)


def study(sources, progress=None):
    if not sources or len({(s["archive"],s["member"]) for s in sources})!=len(sources):
        raise ValueError("DUPLICATE_OR_EMPTY_SOURCES")
    sources=exclude_overlaps(sources)
    metadata=[]; totals=defaultdict(list); by_archive=defaultdict(lambda:defaultdict(list))
    by_scope=defaultdict(lambda:defaultdict(list)); coverage=Counter(); scope_coverage=Counter()
    for i,s in enumerate(sources):
        a=s["asset"]; scope="EXISTING_FIVE" if a in ASSETS else "OTHER_ASSETS_STRESS_ONLY"
        r=screen(s["bars"],a,impulse=True,research_scope=(a,))
        coverage.update(r["coverage"])
        scope_coverage[scope]+=r["coverage"].get("evaluated",0)
        metadata.append({k:v for k,v in s.items() if k!="bars"}|{"coverage":r["coverage"],"scope":scope})
        for name,d in r["families"].items():
            rows=[dict(x,session=s["sha256"],labels={"100":x["label"]}) for x in d["signals"]]
            totals[name].extend(rows);by_archive[s["archive"]][name].extend(rows);by_scope[scope][name].extend(rows)
        if progress:progress(i+1,len(sources),a)
    archives_by_session={s["sha256"]:s["archive"] for s in sources}
    evaluated=coverage.get("evaluated",0)
    return dict(**seals(),study="ALL_ARCHIVE_PORTABILITY_STRESS_ONLY",sources=metadata,coverage=dict(coverage),
                coverage_by_scope=dict(scope_coverage),
                detectors={k:metrics(v,evaluated) for k,v in totals.items()},
                by_archive={k:{n:summary(v) for n,v in d.items()} for k,d in by_archive.items()},
                by_scope={k:{n:metrics(v,scope_coverage[k]) for n,v in d.items()} for k,d in by_scope.items()},
                mechanisms=mechanism_study(totals,evaluated,archives_by_session),
                mechanisms_by_scope={k:mechanism_study(d,scope_coverage[k],archives_by_session)
                                     for k,d in by_scope.items()})

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("plan",type=Path)
    a=p.parse_args();plan=json.loads(a.plan.read_text())
    if plan.get("purpose")!="ALL_ARCHIVE_PORTABILITY_STRESS_ONLY":raise ValueError("INVALID_PLAN")
    sources=[]
    if len({s["sha256"] for s in plan["archives"]})!=len(plan["archives"]):raise ValueError("DUPLICATE_ARCHIVE_HASH")
    for s in plan["archives"]:sources.extend(load_archive(a.plan.parent/s["path"],s["sha256"]))
    print(json.dumps(study(sources,lambda i,n,a:print(f"{i}/{n} {a}",file=__import__("sys").stderr,flush=True)),indent=2,allow_nan=False))

if __name__=="__main__":main()
