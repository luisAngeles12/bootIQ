"""Fixed development-only classification of close-outside breakout acceptance.

Two mutually exclusive cases: acceptance (two closes beyond the same
previous level), or rejection (second close returns inside). Reference
range and regime use only the first 22 closed bars. Never a trade signal.
"""
import argparse
from collections import Counter
import json
from math import isfinite
from pathlib import Path
from preparar_ventanas_desarrollo_v1 import verify_pair,FLAGS,KNOWN,FIRST_AVAILABLE
from auditar_rechazo_tercios_v1 import label_summary,strict_unique
from contexto_mercado_fresco import diagnosticar_contexto
from estrategia_geometria_contextual_v1 import candidates

ACCEPT="ACCEPTED_BREAKOUT_CONTINUATION"
REJECT="REJECTED_CLOSE_REVERSAL"
REGIMES=("RANGO","MIXTO")
RULE=dict(reference_bars=22,pattern_bars=2,prior_regimes=list(REGIMES),
          breakout="BODY_CLOSE_OUTSIDE_FROM_INSIDE_NO_OPPOSITE_SWEEP",
          acceptance="SECOND_CLOSE_BEYOND_SAME_LEVEL",
          rejection="SECOND_CLOSE_STRICTLY_INSIDE_RANGE",
          opposite_sweep_veto=True,exact_level_ties_abstain=True,
          collision_policy="VETO_ACROSS_BOTH_CLASSES_BEFORE_RECEIPT",
          budget_ms=100,strict_receipt=True)


def detect(history):
    if len(history)!=24:return None
    try:
        if any(type(v["from"]) is not int or v["from"]%60 or v["end"]!=v["from"]+60 or
               any(type(v[k]) not in (int,float) or not isfinite(v[k]) or v[k]<=0 for k in ("open","high","low","close"))
               or not v["low"]<=min(v["open"],v["close"])<=max(v["open"],v["close"])<=v["high"]
               for v in history):return None
        if any(b["from"]-a["from"]!=60 for a,b in zip(history,history[1:])):return None
        prior,first,second=history[:22],history[22],history[23]
        state=diagnosticar_contexto(prior)["estado"]
        if state not in REGIMES:return None
        lo=min(v["low"] for v in prior);hi=max(v["high"] for v in prior)
        if not lo<hi or not lo<=first["open"]<=hi:return None
        if first["close"]>hi and first["low"]>=lo and second["low"]>=lo:
            if second["close"]>hi:return ACCEPT,"call",state
            if lo<second["close"]<hi:return REJECT,"put",state
        if first["close"]<lo and first["high"]<=hi and second["high"]<=hi:
            if second["close"]<lo:return ACCEPT,"put",state
            if lo<second["close"]<hi:return REJECT,"call",state
        return None
    except (KeyError,TypeError,ValueError,OverflowError):return None


def orient(call_label,direction):
    if direction=="call":return call_label
    if direction!="put":raise ValueError("INVALID_DIRECTION")
    return {"DIRECTIONAL_MATCH":"DIRECTIONAL_MISMATCH","DIRECTIONAL_MISMATCH":"DIRECTIONAL_MATCH",
            "FLAT":"FLAT","UNVERIFIED":"UNVERIFIED"}[call_label]


def summarize_windows(f,outcomes):
    prospective=[];reference=[]
    # Decide directions and collisions on feature data only, before reading labels.
    for row in f["windows"]:
        h=row["history"];signal=detect(h)
        key=dict(asset=row["asset"],minute=row["minute"],sequence=row["sequence"],strict=row["strict"])
        if signal:
            name,d,regime=signal;prospective.append(dict(**key,detector=name,direction=d,regime=regime))
        state=diagnosticar_contexto(h)["estado"];d=candidates(h,state)["GEO_FALSA_RUPTURA_2"]
        if d:reference.append(dict(**key,direction=d,regime=state))
    n=strict_unique(prospective,REGIMES);old=strict_unique(reference,["MIXTO"])
    def labels(rows):
        return [dict(r,label=orient(outcomes[(r["asset"],r["minute"],r["sequence"])]["call_label"],r["direction"])) for r in rows]
    n=labels(n);old=labels(old);denom=f["coverage"]["windows"]
    return dict(status="DEVELOPMENT_ONLY",**FLAGS,session=f["session"],manifest_sha256=f["manifest_sha256"],coverage=f["coverage"],
                raw_candidates=len(prospective),collision_candidates=sum(v for v in Counter(r["minute"] for r in prospective).values() if v>1),
                union=label_summary(n,denom),reference=label_summary(old,denom),
                classes={name:label_summary([r for r in n if r["detector"]==name],denom) for name in (ACCEPT,REJECT)},
                prior_regimes={state:label_summary([r for r in n if r["regime"]==state],denom) for state in REGIMES})


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("cache",type=Path);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();results=[];seen=set()
    for path in sorted(a.cache.glob("*.features.json")):
        f,o=verify_pair(path.read_bytes(),path.with_name(path.name.replace(".features.",".outcomes.")).read_bytes())
        if f["manifest_sha256"] in seen:raise ValueError("DUPLICATE_CACHE")
        seen.add(f["manifest_sha256"]);results.append(summarize_windows(f,o))
    if seen not in (set(FIRST_AVAILABLE),set(KNOWN)):raise ValueError("DECLARED_CONSUMED_SESSIONS_REQUIRED")
    with a.output.open("x",encoding="utf-8") as out:json.dump(dict(status="DEVELOPMENT_ONLY",rule=RULE,**FLAGS,sessions=results),out,indent=2,allow_nan=False)
    for r in results:print(r["session"],r["union"],r["classes"],flush=True)

if __name__=="__main__":main()
