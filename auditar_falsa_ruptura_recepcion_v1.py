"""Development-only exact replay of the existing false-breakout geometry.

Prior closed history must be identical before receipt; labels are measured
after normalization (never before the entry message can be processed).
No trading, learning, settlement or new admission thresholds.
"""
import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

from almacenar_intravela_v2 import verify, open_segment
from comparar_familias_intravela_desarrollo import checked_manifest, LABELS
from auditar_minutos_intravela_v3 import reconstruir
from contexto_mercado_fresco import diagnosticar_contexto
from estrategia_geometria_contextual_v1 import candidates, levels
from reconciliar_resultados_intravela_v2 import PrefixContext, later_reference, development_label

NAME="GEO_FALSA_RUPTURA_2"
BUDGETS=(0,5,20,100,250,500,1000,2000,5000)


def geometry(history, direction):
    lo,hi,scale=levels(history[:-2])
    pen,confirm=history[-2:]
    if scale<=0:
        raise ValueError("INVALID_GEOMETRY_SCALE")
    if direction=="call":
        sweep,room,dist=lo-pen["low"],hi-confirm["close"],confirm["close"]-lo
        recovery=confirm["close"]-pen["close"]
    elif direction=="put":
        sweep,room,dist=pen["high"]-hi,confirm["close"]-lo,hi-confirm["close"]
        recovery=pen["close"]-confirm["close"]
    else:
        raise ValueError("INVALID_DIRECTION")
    return dict(sweep=sweep/scale,room=room/scale,distance=dist/scale,recovery=recovery/scale)


def label_summary(rows):
    out={}
    for b in BUDGETS:
        c=Counter(r["labels"][str(b)] for r in rows)
        n=len(rows); w=c["DIRECTIONAL_MATCH"]
        out[str(b)]=dict(candidates=n,**{k:c[k] for k in LABELS},
                         fraction=w/n if n else None,pnl_075=(175*w-100*n)/100)
    return out


def unique_minutes(rows):
    counts=Counter(r["minute"] for r in rows)
    return [r for r in sorted(rows,key=lambda r:r["minute"]) if counts[r["minute"]]==1]


def summarize(rows):
    # All candidate collisions removed BEFORE receipt or regime breakdown.
    # No winner selected from conflicting candidates.
    single=unique_minutes(rows)
    cohorts={}
    for regime in ("RANGO","MIXTO"):
        base=[r for r in single if r["regime"]==regime]
        strict=[r for r in base if r["receipt_status"]=="CONTEXT_IDENTICAL"]
        for k,subset in (("normalized",base),("strict_receipt",strict)):
            cohorts[regime+"_"+k]=dict(outcomes=label_summary(subset),
                blocks=[label_summary(subset[i:i+20])["100"] for i in range(0,len(subset),20)],
                receipt_status=dict(Counter(r["receipt_status"] for r in subset)),
                geometry_medians={f:median(r["geometry"][f] for r in subset) if subset else None
                                  for f in ("sweep","room","distance","recovery")},
                entry_offsets_ms={str(b):median(v) if (v:=[r["offset_ms"][str(b)] for r in subset
                            if r["offset_ms"][str(b)] is not None]) else None for b in BUDGETS})
    return dict(raw_candidates=len(rows),unique_minutes=len(single),
                collision_candidates=len(rows)-len(single),cohorts=cohorts)


def replay(path,expected_sha,baseline):
    m=checked_manifest(path,expected_sha)
    if verify(path)!=m:
        raise ValueError("MANIFEST_CHANGED")
    rows=[]
    for seg in m["segments"]:
        with open_segment(path/seg["file"],"rt") as f:
            rows.extend(json.loads(line) for line in f)
    if not rows or any("processing_perf" not in r for r in rows):
        raise ValueError("HIGH_RESOLUTION_REQUIRED")
    for key,strict in (("sequence",True),("received_ns",False),("normalized_ns",False)):
        ts=[r["sequence"] if strict else r["processing_perf"][key] for r in rows]
        if any(b<a or (strict and b==a) for a,b in zip(ts,ts[1:])):
            raise ValueError("INVALID_ORDER")
    by_seq={r["sequence"]:r for r in rows}
    groups=defaultdict(list)
    for r in rows:
        if r["channel"]=="candles-generated":
            groups[r["asset"]].append(r)
    bars=reconstruir(rows,quote_metadata=True)
    signals=[]; coverage=Counter()
    for asset,series in sorted(bars.items()):
        obs=groups[asset]
        ctx=PrefixContext(obs)
        received=[r["processing_perf"]["received_ns"] for r in obs]
        for i in range(24,len(series)):
            history,target=series[i-24:i],series[i]
            if any(b["from"]-a["from"]!=60 for a,b in zip(history,history[1:]+[target])):
                continue
            coverage["windows"]+=1
            entry=target.get("entry_observation")
            if not entry:
                continue
            r=by_seq[entry["sequence"]]; perf=r["processing_perf"]; seq=r["sequence"]
            status,causal=ctx.context(history,seq,perf["normalized_ns"])
            coverage["normalized_"+status]+=1
            if causal is None:
                continue
            regime=diagnosticar_contexto(causal)["estado"]
            d=candidates(causal,regime)[NAME]
            if not d:
                continue
            rs,rc=ctx.context(history,seq,perf["received_ns"])
            if rs=="CONTEXT_IDENTICAL" and (rc!=causal or candidates(rc,diagnosticar_contexto(rc)["estado"])[NAME]!=d):
                raise ValueError("RECEIPT_CONTEXT_DISAGREEMENT")
            labels={}; offsets={}
            for b in BUDGETS:
                ref=later_reference(obs,received,r,target["from"],perf["normalized_ns"]+b*10**6)
                labels[str(b)]=development_label(ref,target,by_seq,asset,d)
                offset=ref.get("event_offset_ns")
                offsets[str(b)]=offset/10**6 if offset is not None else None
            signals.append(dict(asset=asset,minute=target["from"],entry_sequence=seq,direction=d,
                                regime=regime,receipt_status=rs,labels=labels,offset_ms=offsets,
                                geometry=geometry(causal,d)))
    if hashlib.sha256((path/"manifest.json").read_bytes()).hexdigest()!=expected_sha:
        raise ValueError("MANIFEST_CHANGED")
    if (baseline["status"]!="DEVELOPMENT_DIRECTIONAL_STUDY_ONLY" or
        baseline["session"]!=m["session"] or baseline["manifest_sha256"]!=expected_sha or
        baseline["evaluation_sealed"] is not True or baseline["authorizes_trades"] is not False or
        baseline["authorizes_learning"] is not False):
        raise ValueError("BASELINE_MISMATCH")
    fields=("asset","minute","entry_sequence","direction","regime")
    def projection(row):
        return tuple(row[k] for k in fields)+tuple(row["labels"][str(b)] for b in (0,5,20,100))
    old=[r for r in baseline["windows"]["24"]["signals"] if r["detector"]==NAME]
    if sorted(map(projection,old))!=sorted(map(projection,signals)):
        raise ValueError("BASELINE_SIGNAL_MISMATCH")
    return dict(status="DEVELOPMENT_RECEIPT_LATENCY_ONLY",session=m["session"],manifest_sha256=expected_sha,
                authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True,
                confirmatory_evidence=False,coverage=dict(coverage),baseline_equivalent=True,
                **summarize(signals),signals=signals)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("capture",type=Path)
    p.add_argument("manifest_sha256")
    p.add_argument("baseline",type=Path)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    result=replay(a.capture,a.manifest_sha256,json.loads(a.baseline.read_bytes()))
    with a.output.open("x",encoding="utf-8") as f:json.dump(result,f,indent=2,allow_nan=False)
    print(result["session"],result["raw_candidates"],result["cohorts"]["MIXTO_strict_receipt"]["outcomes"]["100"],flush=True)

if __name__=="__main__":
    main()
