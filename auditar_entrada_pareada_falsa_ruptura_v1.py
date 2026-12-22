"""Paired OHLC/open vs observed reference audit on the SAME selected windows.

Development only, no new filters, no execution simulation or broker outcomes.
"""
import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median
from math import isfinite

from almacenar_intravela_v2 import verify,open_segment
from auditar_minutos_intravela_v3 import reconstruir
from comparar_familias_intravela_desarrollo import checked_manifest
from contexto_mercado_fresco import diagnosticar_contexto
from estrategia_geometria_contextual_v1 import candidates,levels
from reconciliar_resultados_intravela_v2 import PrefixContext,later_reference,development_label
from auditar_falsa_ruptura_recepcion_v1 import NAME,unique_minutes,BUDGETS

LABELS=("DIRECTIONAL_MATCH","DIRECTIONAL_MISMATCH","FLAT","UNVERIFIED")


def price_label(first,last,direction):
    if direction not in ("call","put"):
        raise ValueError("INVALID_DIRECTION")
    if any(type(v) not in (int,float) or not isfinite(v) for v in (first,last)):
        return "UNVERIFIED"
    if first==last:return "FLAT"
    return "DIRECTIONAL_MATCH" if (last>first)==(direction=="call") else "DIRECTIONAL_MISMATCH"


def paired(rows):
    result={}
    for kind in ("first_observation","reference_100"):
        transitions=Counter((x["open_label"],x[kind+"_label"]) for x in rows)
        n=len(rows)
        opening=sum(x["open_label"]==LABELS[0] for x in rows)
        other=sum(x[kind+"_label"]==LABELS[0] for x in rows)
        improvements=sum(v for (a,b),v in transitions.items() if a!=LABELS[0] and b==LABELS[0])
        deteriorations=sum(v for (a,b),v in transitions.items() if a==LABELS[0] and b!=LABELS[0])
        shifts=[x[kind+"_signed_improvement"] for x in rows if x[kind+"_signed_improvement"] is not None]
        result[kind]=dict(candidates=n,open_matches=opening,reference_matches=other,
                          open_fraction=opening/n if n else None,reference_fraction=other/n if n else None,
                          improved=improvements,deteriorated=deteriorations,
                          transitions={a:{b:transitions[a,b] for b in LABELS} for a in LABELS},
                          median_signed_improvement=median(shifts) if shifts else None,
                          measured_shift_count=len(shifts),
                          pnl_open_075=(175*opening-100*n)/100,
                          pnl_reference_075=(175*other-100*n)/100)
    return result


def replay(path,expected_sha,prior):
    m=checked_manifest(path,expected_sha)
    if verify(path)!=m:raise ValueError("MANIFEST_CHANGED")
    if (prior.get("status")!="DEVELOPMENT_RECEIPT_LATENCY_ONLY" or
        prior.get("session")!=m["session"] or prior.get("manifest_sha256")!=expected_sha or
        prior.get("baseline_equivalent") is not True or prior.get("evaluation_sealed") is not True or
        any(prior.get(k) is not False for k in ("authorizes_trades","authorizes_learning","confirmatory_evidence"))):
        raise ValueError("UNSAFE_PRIOR")
    signals=prior["signals"]
    keys=[(r["asset"],r["minute"]) for r in signals]
    if len(set(keys))!=len(keys):raise ValueError("DUPLICATE_SIGNAL")
    if len(signals)!=prior["raw_candidates"]:raise ValueError("PRIOR_COUNT_MISMATCH")
    selected=unique_minutes(signals)
    if len(selected)!=prior["unique_minutes"]:raise ValueError("PRIOR_COUNT_MISMATCH")
    rows=[]
    for seg in m["segments"]:
        with open_segment(path/seg["file"],"rt") as f:rows.extend(json.loads(line) for line in f)
    if not rows or any("processing_perf" not in r for r in rows):raise ValueError("HIGH_RESOLUTION_REQUIRED")
    for key,strict in (("sequence",True),("received_ns",False),("normalized_ns",False)):
        v=[r["sequence"] if strict else r["processing_perf"][key] for r in rows]
        if any(b<a or (strict and a==b) for a,b in zip(v,v[1:])):raise ValueError("INVALID_ORDER")
    by_seq={r["sequence"]:r for r in rows}
    grouped=defaultdict(list)
    for r in rows:
        if r["channel"]=="candles-generated":grouped[r["asset"]].append(r)
    series=reconstruir(rows,quote_metadata=True)
    positions={a:{b["from"]:i for i,b in enumerate(bars)} for a,bars in series.items()}
    contexts={a:PrefixContext(v) for a,v in grouped.items()}
    received={a:[r["processing_perf"]["received_ns"] for r in v] for a,v in grouped.items()}
    output=[]
    for s in selected:
        a,t,d=s["asset"],s["minute"],s["direction"]
        i=positions[a][t]
        h,target=series[a][i-24:i],series[a][i]
        if len(h)!=24 or any(b["from"]-c["from"]!=60 for c,b in zip(h,h[1:]+[target])):
            raise ValueError("INVALID_HISTORY")
        seq=target["entry_observation"]["sequence"]
        if seq!=s["entry_sequence"]:raise ValueError("ENTRY_MISMATCH")
        r=by_seq[seq]; perf=r["processing_perf"]
        status,causal=contexts[a].context(h,seq,perf["normalized_ns"])
        receipt,_=contexts[a].context(h,seq,perf["received_ns"])
        if status!="CONTEXT_IDENTICAL" or receipt!=s["receipt_status"]:raise ValueError("CONTEXT_MISMATCH")
        regime=diagnosticar_contexto(causal)["estado"]
        if regime!=s["regime"] or candidates(causal,regime)[NAME]!=d:raise ValueError("SIGNAL_MISMATCH")
        ref=later_reference(grouped[a],received[a],r,t,perf["normalized_ns"]+100*10**6)
        observed=development_label(ref,target,by_seq,a,d)
        if observed!=s["labels"]["100"]:raise ValueError("REFERENCE_LABEL_MISMATCH")
        first=dict(status="OBSERVED_REFERENCE_ONLY",sequence=seq,value=r["payload"]["value"])
        first_label=development_label(first,target,by_seq,a,d)
        _,_,scale=levels(causal[:-2])
        if scale<=0:raise ValueError("INVALID_SCALE")
        sign=1 if d=="call" else -1
        def shift(reference,label):
            return sign*(target["open"]-reference["value"])/scale if label!="UNVERIFIED" else None
        # Same reconstructed close. Never substitute OHLC when reference is unverified.
        output.append(dict(asset=a,minute=t,regime=regime,direction=d,receipt_status=receipt,
            open_label=price_label(target["open"],target["close"],d),
            first_observation_label=first_label,reference_100_label=observed,
            first_observation_signed_improvement=shift(first,first_label),
            reference_100_signed_improvement=shift(ref,observed)))
    if hashlib.sha256((path/"manifest.json").read_bytes()).hexdigest()!=expected_sha:
        raise ValueError("MANIFEST_CHANGED")
    cohorts={}
    for regime in ("MIXTO","RANGO"):
        subset=[r for r in output if r["regime"]==regime]
        cohorts[regime+"_normalized"]=paired(subset)
        cohorts[regime+"_strict_receipt"]=paired([r for r in subset if r["receipt_status"]=="CONTEXT_IDENTICAL"])
    return dict(status="DEVELOPMENT_PAIRED_ENTRY_ONLY",session=m["session"],manifest_sha256=expected_sha,
                authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True,confirmatory_evidence=False,
                cohorts=cohorts,rows=output)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("capture",type=Path);p.add_argument("manifest_sha256")
    p.add_argument("prior",type=Path);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    r=replay(a.capture,a.manifest_sha256,json.loads(a.prior.read_bytes()))
    with a.output.open("x",encoding="utf-8") as f:json.dump(r,f,indent=2,allow_nan=False)
    print(json.dumps(r["cohorts"],indent=2))

if __name__=="__main__":main()
