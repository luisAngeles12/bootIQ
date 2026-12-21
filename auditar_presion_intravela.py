"""Receipt-causal quote movement diagnostic on prior seconds, not volume/order flow.

Use strict prefix before the first target quote, excluding updates received
or normalized at/after its receipt. Entry gap uses first quote, known only at
normalization. No fitted thresholds, orders, learning or promotion.
"""
import argparse
import hashlib
import json
from collections import defaultdict
from math import isfinite
from pathlib import Path
from statistics import median

from almacenar_intravela_v2 import verify, open_segment
from comparar_familias_intravela_desarrollo import checked_manifest
from auditar_minutos_intravela_v3 import reconstruir
from auditar_procesamiento_intravela_v2 import summarize
from auditar_estabilidad_contextual import causal
from auditar_confluencia_contextual import classify,GROUP_BY_NAME,GROUPS,EXCLUDED
from auditar_robustez_familias_intravela import summary
from reconciliar_resultados_intravela_v2 import later_reference,development_label

NS=10**9
WINDOWS=(5,15,30)
STATES=("ALIGNED","OPPOSED","FLAT","UNAVAILABLE")


def candle(row):
    return row["payload"].get("candles",{}).get("1",{})


def quote(row,t):
    q=row["quality"];c=candle(row)
    e=q["event_ns_candidate"]
    if (type(e) is not int or not t*NS<=e<(t+2)*NS or c.get("from")!=t or c.get("to")!=t+1
        or q.get("out_of_order") is not False or q.get("duplicate_in_cache") is not False):
        return None
    try:values=tuple(float(v) for v in (c["open"],c["max"],c["min"],row["payload"]["value"]))
    except (KeyError,TypeError,ValueError,OverflowError):return None
    o,h,l,z=values
    if not all(isfinite(v) for v in values) or not 0<l<=min(o,z)<=max(o,z)<=h:return None
    return values


def observed_second(rows,t,entry):
    """A closed second from observations strictly prior to entry receipt."""
    cutoff=entry["processing_perf"]["received_ns"]
    prefix=[r for r in rows if r["sequence"]<entry["sequence"] and
            r["processing_perf"]["normalized_ns"]<cutoff and r["asset"]==entry["asset"]]
    usable=[(r,quote(r,t)) for r in prefix]
    usable=[(r,v) for r,v in usable if v is not None]
    final=[(r,v) for r,v in usable if r["quality"]["event_ns_candidate"]>=(t+1)*NS]
    if not final or len({v for _,v in final})!=1:return None
    last,values=max(final,key=lambda z:(z[0]["quality"]["event_ns_candidate"],z[0]["monotonic_ns"],z[0]["sequence"]))
    for r,v in usable:
        if r["quality"]["event_ns_candidate"]<(t+1)*NS:
            if ((r["monotonic_ns"],r["sequence"])>=(last["monotonic_ns"],last["sequence"])
                or v[0]!=values[0] or v[1]>values[1] or v[2]<values[2]):return None
    return values[3]


def state(value):
    if value is None:return "UNAVAILABLE"
    return "ALIGNED" if value>0 else "OPPOSED" if value<0 else "FLAT"


def features(index,entry,minute,direction):
    if direction not in ("call","put"):raise ValueError("INVALID_DIRECTION")
    if quote(entry,minute) is None:raise ValueError("INVALID_ENTRY_QUOTE")
    sign=1 if direction=="call" else -1
    closes={t:observed_second(index.get(t,()),t,entry) for t in range(minute-31,minute)}
    results={}
    for n in WINDOWS:
        series=[closes[t] for t in range(minute-n-1,minute)]
        if any(v is None for v in series):
            results[str(n)]=dict(movement="UNAVAILABLE",pressure="UNAVAILABLE",signed_efficiency=None)
            continue
        moves=[sign*(b-a) for a,b in zip(series,series[1:])]
        net=sign*(series[-1]-series[0]);path=sum(map(abs,moves))
        balance=sum((d>0)-(d<0) for d in moves)
        results[str(n)]=dict(movement=state(net),pressure=state(balance),
                            signed_efficiency=net/path if path else 0.)
    previous=closes[minute-1]
    gap=None if previous is None else sign*(float(entry["payload"]["value"])-previous)
    return dict(windows=results,opening_quote_gap=state(gap))


def report_features(rows):
    result={}
    for n in WINDOWS:
        for key in ("movement","pressure"):
            result[f"{n}_{key}"]={s:summary([r for r in rows if r["features"]["windows"][str(n)][key]==s]) for s in STATES}
        med={}
        for label in ("DIRECTIONAL_MATCH","DIRECTIONAL_MISMATCH","FLAT","UNVERIFIED"):
            vals=[r["features"]["windows"][str(n)]["signed_efficiency"] for r in rows
                  if r["labels"]["100"]==label and r["features"]["windows"][str(n)]["signed_efficiency"] is not None]
            med[label]=dict(count=len(vals),median=median(vals) if vals else None)
        result[f"{n}_signed_efficiency_by_label"]=med
    result["opening_quote_gap"]={s:summary([r for r in rows if r["features"]["opening_quote_gap"]==s]) for s in STATES}
    return result


def report_by_group(rows):
    # Multi-group windows appear in each relevant group; never sum group totals.
    out={}
    for group in GROUPS:
        selected=[r for r in rows if group in r["groups"]]
        out[group]=dict(outcomes=summary(selected),features=report_features(selected))
    return out

def audit(path,sha,report_path):
    path=Path(path);raw=Path(report_path).read_bytes();r=json.loads(raw)
    m=checked_manifest(path,sha)
    if verify(path)!=m or r["session"]!=m["session"] or r["manifest_sha256"]!=sha:
        raise ValueError("CAPTURE_REPORT_MISMATCH")
    families=causal([r])
    names=set(GROUP_BY_NAME)|set(EXCLUDED)
    if not names<=set(families):raise ValueError("MISSING_FAMILIES")
    cohorts,conflicts,*_=classify({n:families[n] for n in names})
    wanted=cohorts["UNANIMOUS_UNION"]
    vote_sequences=defaultdict(set)
    for n in names-set(EXCLUDED):
        for vote in families[n]:
            vote_sequences[vote["asset"],vote["minute"]].add(vote["entry_sequence"])
    rows=[]
    for seg in m["segments"]:
        with open_segment(path/seg["file"],"rt") as f:
            rows.extend(json.loads(line) for line in f)
    if not rows or summarize(rows,high_resolution=True)["total"]["missing_processing"]:
        raise ValueError("REPLAY_REQUIRES_HIGH_RESOLUTION")
    for values,strict in (([r["sequence"] for r in rows],True),
                          ([r["processing_perf"]["received_ns"] for r in rows],False),
                          ([r["processing_perf"]["normalized_ns"] for r in rows],False)):
        if any(b<a or (strict and b==a) for a,b in zip(values,values[1:])):raise ValueError("INVALID_REPLAY_ORDER")
    by_seq={r["sequence"]:r for r in rows}
    by_asset=defaultdict(list);indices=defaultdict(lambda:defaultdict(list))
    for row in rows:
        if row["channel"]!="candles-generated":continue
        a=row["asset"];by_asset[a].append(row)
        t=candle(row).get("from")
        if type(t) is int:indices[a][t].append(row)
    bars={(a,b["from"]):b for a,bs in reconstruir(rows,quote_metadata=True).items() for b in bs}
    ticks={a:[r["processing_perf"]["received_ns"] for r in obs] for a,obs in by_asset.items()}
    out=[]
    for s in wanted:
        a,t,d=s["asset"],s["minute"],s["direction"]
        target=bars[a,t]
        entry=by_seq[target["entry_observation"]["sequence"]]
        # Reconcile every reported label at 100 ms against verified raw observations.
        ref=later_reference(by_asset[a],ticks[a],entry,t,entry["processing_perf"]["normalized_ns"]+100_000_000)
        if development_label(ref,target,by_seq,a,d)!=s["labels"]["100"]:raise ValueError("SOURCE_LABEL_MISMATCH")
        # Check signal identity across all original detector records for this event.
        if vote_sequences[a,t]!={entry["sequence"]}:
            raise ValueError("SOURCE_ENTRY_MISMATCH")
        out.append(dict(s,entry_sequence=entry["sequence"],features=features(indices[a],entry,t,d)))
    if hashlib.sha256((path/"manifest.json").read_bytes()).hexdigest()!=sha:
        raise ValueError("MANIFEST_CHANGED")
    return dict(status="DEVELOPMENT_PRE_ENTRY_QUOTE_DIAGNOSTIC_ONLY",authorizes_trades=False,
                authorizes_learning=False,evaluation_sealed=True,session=m["session"],manifest_sha256=sha,
                derived_report_sha256=hashlib.sha256(raw).hexdigest(),conflicts_excluded=len(conflicts),
                outcomes=summary(out),features=report_features(out),by_mechanism=report_by_group(out),signals=out,
                limitations=["Pre-entry quote closes and count of up/down moves, not actual buy/sell pressure or volume",
                             "Historical M1 cannot verify second-level features",
                             "Mechanism subsets overlap; never sum their counts",
                             "Consumed development sessions; no fitted threshold or independent evaluation"])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("capture",type=Path);p.add_argument("--sha",required=True)
    p.add_argument("--replay",type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(audit(a.capture,a.sha,a.replay),indent=2,allow_nan=False))

if __name__=="__main__":main()
