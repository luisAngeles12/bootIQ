"""Fixed exploratory rejection of range thirds, development-only.

Comparison with frozen false breakout on the very same consumed captures.
No broker, no real execution, no learning, no parameter search. Strict
history before receipt, collision veto before regime/receipt, +100ms
directional quote proxy, complete sessions only.
"""
import argparse
from collections import Counter,defaultdict
import hashlib
import json
from math import isfinite
from pathlib import Path
from statistics import median

from almacenar_intravela_v2 import verify,open_segment
from auditar_minutos_intravela_v3 import reconstruir
from reconciliar_resultados_intravela_v2 import PrefixContext,later_reference,development_label
from contexto_mercado_fresco import diagnosticar_contexto
from estrategia_geometria_contextual_v1 import candidates

NAME="REJECTION_OUTER_THIRD_V1"
REFERENCE="GEO_FALSA_RUPTURA_2_MIXTO"
LABELS=("DIRECTIONAL_MATCH","DIRECTIONAL_MISMATCH","FLAT","UNVERIFIED")
# Explicit consumed development sources. Unknown/new sessions cannot be evaluated.
KNOWN={
    "f6e5d582e2b52f2d50f85abbd171a5bce955c55806412279bc075be6f829f52c":"pilot_f15d0cc15b414e229917e3169e9c69d6",
    "80b7100a9ed9a76e20c1e2c9094f0c801079580a3a0f7a505782a92c64d70a2a":"pilot_b5b7ea38c65e4a5991f9e08be687f7f0",
}
RULE=dict(reference_bars=23,confirmation_bars=1,zone_fraction=1/3,
          min_width_typical_range=3,room_typical_range=1,
          regimes=["RANGO","MIXTO"],no_double_touch=True,
          body_direction_and_close_half=True,close_inside_prior_range=True,
          collision_policy="VETO_ALL_BEFORE_RECEIPT",require_context_identical=True,
          budget_ms=100)


def detect(history,regime):
    if len(history)!=24 or regime not in RULE["regimes"]:return None
    try:
        if any(type(v["from"]) is not int or v["from"]%60 or v["end"]!=v["from"]+60 or
               any(type(v[k]) not in (float,int) or not isfinite(v[k]) or v[k]<=0
                   for k in ("open","high","low","close")) or
               not v["low"]<=min(v["open"],v["close"])<=max(v["open"],v["close"])<=v["high"]
               for v in history):return None
        if any(b["from"]-a["from"]!=60 for a,b in zip(history,history[1:])):return None
        ref,v=history[:-1],history[-1]
        lo=min(x["low"] for x in ref);hi=max(x["high"] for x in ref)
        scale=median(x["high"]-x["low"] for x in ref)
        width=hi-lo
        if scale<=0 or width<3*scale or not lo<v["close"]<hi:return None
        low_touch=v["low"]<=lo+width/3
        high_touch=v["high"]>=hi-width/3
        if low_touch==high_touch:return None
        mid=(v["low"]+v["high"])/2
        # Require a directionally confirmed candle and room before the opposite extreme.
        if low_touch and v["close"]>v["open"] and v["close"]>=mid and hi-v["close"]>=scale:
            return "call"
        if high_touch and v["close"]<v["open"] and v["close"]<=mid and v["close"]-lo>=scale:
            return "put"
        return None
    except (KeyError,TypeError,ValueError,OverflowError):return None


def label_summary(rows,denom):
    n=len(rows);c=Counter(r["label"] for r in rows)
    if any(k not in LABELS for k in c):raise ValueError("UNKNOWN_LABEL")
    wins=c["DIRECTIONAL_MATCH"]
    blocks=[]
    for i in range(0,n,20):
        block=rows[i:i+20]
        blocks.append(dict(candidates=len(block),matches=sum(r["label"]==LABELS[0] for r in block),
                           complete=len(block)==20))
    return dict(candidates=n,**{k:c[k] for k in LABELS},
                rate=wins/n if n else None,coverage=n/denom if denom else None,
                hypothetical_pnl_075=.75*wins-(n-wins),
                blocks=blocks,complete_blocks=sum(b["complete"] for b in blocks),
                blocks_at_least_12=sum(b["complete"] and b["matches"]>=12 for b in blocks))


def strict_unique(rows,regimes):
    # Collisions are removed BEFORE receipt and regime filtering (not a retrospective selection).
    c=Counter(r["minute"] for r in rows)
    return sorted([r for r in rows if c[r["minute"]]==1 and r["strict"] and r["regime"] in regimes],
                  key=lambda r:r["minute"])


def replay(path,sha):
    path=Path(path)
    if sha not in KNOWN or path.name!=KNOWN[sha]:
        raise ValueError("ONLY_DECLARED_CONSUMED_DEVELOPMENT_SOURCES")
    raw=(path/"manifest.json").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=sha:raise ValueError("MANIFEST_HASH_MISMATCH")
    m=verify(path)
    if m["session"]!=path.name or m["capture_state"]!="COMPLETE" or m["authorizes_trades"] is not False or m["authorizes_learning"] is not False or m["evaluation_sealed"] is not True:
        raise ValueError("UNSAFE_MANIFEST")
    if json.loads(raw)!=m:raise ValueError("MANIFEST_CHANGED")
    rows=[]
    for seg in m["segments"]:
        h=hashlib.sha256()
        with open_segment(path/seg["file"],"rb") as f:
            for line in f:
                h.update(line);rows.append(json.loads(line))
        if h.hexdigest()!=seg["sha256"]:raise ValueError("SEGMENT_CHANGED")
    if not rows or len(rows)!=m["records"] or any("processing_perf" not in r for r in rows):
        raise ValueError("HIGH_RESOLUTION_REQUIRED")
    for key in ("sequence","received_ns","normalized_ns"):
        values=[r["sequence"] if key=="sequence" else r["processing_perf"][key] for r in rows]
        if any(b<a or (key=="sequence" and b==a) for a,b in zip(values,values[1:])):
            raise ValueError("INVALID_REPLAY_ORDER")
    index={r["sequence"]:r for r in rows};groups=defaultdict(list)
    for r in rows:
        if r["channel"]=="candles-generated":groups[r["asset"]].append(r)
    coverage=Counter();new=[];old=[]
    for asset,bars in sorted(reconstruir(rows,quote_metadata=True).items()):
        obs=groups[asset];ctx=PrefixContext(obs)
        received=[r["processing_perf"]["received_ns"] for r in obs]
        for j in range(24,len(bars)):
            h,t=bars[j-24:j],bars[j]
            if any(b["from"]-a["from"]!=60 for a,b in zip(h,h[1:]+[t])):continue
            coverage["windows"]+=1
            if not t.get("entry_observation"):continue
            seq=t["entry_observation"]["sequence"];entry=index[seq];perf=entry["processing_perf"]
            status,history=ctx.context(h,seq,perf["normalized_ns"])
            coverage["normalized_"+status]+=1
            if history is None:continue
            regime=diagnosticar_contexto(history)["estado"]
            direction=detect(history,regime)
            frozen=candidates(history,regime)["GEO_FALSA_RUPTURA_2"]
            if not direction and not frozen:continue
            rs,rc=ctx.context(h,seq,perf["received_ns"])
            strict=rs=="CONTEXT_IDENTICAL"
            if strict and rc!=history:raise ValueError("RECEIPT_CONTEXT_DISAGREEMENT")
            ref=later_reference(obs,received,entry,t["from"],perf["normalized_ns"]+100_000_000)
            for d,dest in ((direction,new),(frozen,old)):
                if d:dest.append(dict(asset=asset,minute=t["from"],regime=regime,direction=d,
                                      strict=strict,label=development_label(ref,t,index,asset,d)))
    if (path/"manifest.json").read_bytes()!=raw:raise ValueError("MANIFEST_CHANGED")
    wn=coverage["windows"]
    n=strict_unique(new,RULE["regimes"]);o=strict_unique(old,["MIXTO"])
    old_keys={(r["minute"],r["asset"],r["direction"]) for r in o}
    shared=[r for r in n if (r["minute"],r["asset"],r["direction"]) in old_keys]
    novel=[r for r in n if (r["minute"],r["asset"],r["direction"]) not in old_keys]
    return dict(status="DEVELOPMENT_ONLY",session=m["session"],manifest_sha256=sha,coverage=dict(coverage),
                authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True,
                confirmatory_evidence=False,
                hypothesis=label_summary(n,wn),reference=label_summary(o,wn),
                raw_candidate_count=len(new),raw_collision_candidates=sum(v for v in Counter(r["minute"] for r in new).values() if v>1),
                by_regime={regime:label_summary([r for r in n if r["regime"]==regime],wn) for regime in RULE["regimes"]},
                shared_reference=label_summary(shared,wn),not_shared_reference=label_summary(novel,wn))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("captures",nargs="+",type=Path);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();results=[];seen=set()
    for path in a.captures:
        sha=hashlib.sha256((path/"manifest.json").read_bytes()).hexdigest()
        if sha in seen:raise ValueError("DUPLICATE_CAPTURE")
        seen.add(sha);r=replay(path,sha);results.append(r)
        print(r["session"],json.dumps({k:r[k] for k in ("hypothesis","reference")}),flush=True)
    report=dict(status="DEVELOPMENT_ONLY",rule=RULE,authorizes_trades=False,authorizes_learning=False,
                evaluation_sealed=True,confirmatory_evidence=False,sessions=results)
    with a.output.open("x",encoding="utf-8") as f:json.dump(report,f,indent=2,allow_nan=False)

if __name__=="__main__":main()
