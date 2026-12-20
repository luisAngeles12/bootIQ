"""Matched parent/subset diagnostic on explicit development replay reports.

Reports are derived inputs, not substitutes for verified raw captures.
No outcome-based rule selection or authorization.
"""
import argparse
import hashlib
import json
from pathlib import Path
from auditar_robustez_familias_intravela import summary, blocks_by_unique_minute

PARENTS={"GEO_RECHAZO_TESTADO":"GEO_RECHAZO_NIVEL",
         "GEO_RECHAZO_APROXIMACION":"GEO_RECHAZO_NIVEL",
         "GEO_FALSA_RUPTURA_TESTADA":"GEO_FALSA_RUPTURA_2",
         "GEO_FALSA_RUPTURA_CONFIRMACION":"GEO_FALSA_RUPTURA_2"}

def index(signals):
    result={}
    for s in signals:
        key=(s["asset"],s["minute"],s["entry_sequence"],s["direction"])
        if key in result:
            raise ValueError("DUPLICATE_ENTRY")
        result[key]=s
    return result

def matched(parent,child):
    p,c=index(parent),index(child)
    if not c.keys()<=p.keys():
        raise ValueError("NOT_PARENT_SUBSET")
    for k,s in c.items():
        if s["labels"]!=p[k]["labels"]:
            raise ValueError("SUBSET_LABEL_MISMATCH")
    return list(c.values()),[s for k,s in p.items() if k not in c]

def audit(reports):
    if not reports: raise ValueError("NO_REPORTS")
    seen=set()
    hashes=set()
    prior_end=None
    for r in sorted(reports,key=lambda r:r["market_event_span_ns"][0]):
        if (r["status"]!="DEVELOPMENT_DIRECTIONAL_STUDY_ONLY"
            or r["authorizes_trades"] is not False or r["authorizes_learning"] is not False
            or r["evaluation_sealed"] is not True):
            raise ValueError("UNSAFE_REPORT")
        if r["session"] in seen or r["manifest_sha256"] in hashes:
            raise ValueError("DUPLICATE_SESSION")
        seen.add(r["session"]);hashes.add(r["manifest_sha256"])
        start,end=r["market_event_span_ns"]
        if start>end or (prior_end is not None and start//60_000_000_000<=prior_end//60_000_000_000):
            raise ValueError("OVERLAPPING_SESSION")
        prior_end=end
    output={}
    for child,parent in PARENTS.items():
        kept,removed=[],[]
        per_session={}
        for r in reports:
            w=r["windows"]["24"]
            a=[dict(s,session=r["session"]) for s in w["signals"] if s["detector"]==parent]
            b=[dict(s,session=r["session"]) for s in w["signals"] if s["detector"]==child]
            for name,rows in ((parent,a),(child,b)):
                for budget,expected in w["detectors"][name].items():
                    measured=summary(rows,budget)
                    if any(measured[k]!=expected[k] for k in ("candidates","DIRECTIONAL_MATCH","DIRECTIONAL_MISMATCH","FLAT","UNVERIFIED")):
                        raise ValueError("SIGNAL_TOTAL_MISMATCH")
            k,x=matched(a,b)
            kept.extend(k);removed.extend(x)
            per_session[r["session"]]=dict(retained=summary(k),excluded=summary(x))
        output[child]=dict(parent=parent,retained=summary(kept),excluded=summary(removed),
                           by_session=per_session,unique_minute_diagnostic=blocks_by_unique_minute(kept))
    return dict(status="DEVELOPMENT_MATCHED_SUBSETS_ONLY",authorizes_trades=False,
                authorizes_learning=False,evaluation_sealed=True,detectors=output,
                limitations=["Derived replay reports; verify raw manifests and replay before using",
                             "Exploratory filters; no selection by historical outcomes",
                             "Different retained/excluded groups do not imply causal improvement"])

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("reports",type=Path,nargs="+")
    a=p.parse_args()
    raws=[x.read_bytes() for x in a.reports]
    r=audit([json.loads(x) for x in raws])
    r["derived_report_sha256"]=[hashlib.sha256(x).hexdigest() for x in raws]
    print(json.dumps(r,indent=2,allow_nan=False))

if __name__=="__main__":
    main()
