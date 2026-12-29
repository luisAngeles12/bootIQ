"""Descriptive direction-assignment control on the consumed MIXTO candidates.

Preserve call/put counts within each session+asset, shuffle directions only
within that group, and calculate an exact conditional null. Exchangeability
is NOT established; this is not an inferential test or operational evidence.
"""
import argparse
from collections import Counter,defaultdict
from fractions import Fraction
from math import comb
import json
from pathlib import Path
from preparar_ventanas_desarrollo_v1 import verify_pair,FLAGS,KNOWN
from auditar_rechazo_tercios_v1 import strict_unique
from contexto_mercado_fresco import diagnosticar_contexto
from estrategia_geometria_contextual_v1 import candidates
from auditar_aceptacion_estructura_v1 import orient


def distribution(up,down,neutral,calls):
    if any(type(n) is not int or n<0 for n in (up,down,neutral,calls)) or calls>up+down+neutral:
        raise ValueError("INVALID_GROUP_COUNTS")
    den=comb(up+down+neutral,calls);out=defaultdict(Fraction)
    for a in range(up+1):
        for b in range(down+1):
            c=calls-a-b
            if 0<=c<=neutral:
                ways=comb(up,a)*comb(down,b)*comb(neutral,c)
                if ways:out[a+down-b]+=Fraction(ways,den)
    return dict(out)


def matched_control(rows):
    groups=defaultdict(list)
    for r in rows:groups[(r["session"],r["asset"])].append(r)
    total={0:Fraction(1)};observed=0;mutable=0;movable_rows=0;details=[]
    for (session,asset),group in sorted(groups.items()):
        counts=Counter(r["call_label"] for r in group)
        up=counts["DIRECTIONAL_MATCH"];down=counts["DIRECTIONAL_MISMATCH"]
        unknown=len(group)-up-down;calls=sum(r["direction"]=="call" for r in group)
        if any(r["direction"] not in ("call","put") for r in group):raise ValueError("INVALID_DIRECTION")
        wins=sum(orient(r["call_label"],r["direction"])=="DIRECTIONAL_MATCH" for r in group);observed+=wins
        d=distribution(up,down,unknown,calls)
        if len(d)>1:mutable+=1;movable_rows+=len(group)
        joined=defaultdict(Fraction)
        for k,p in total.items():
            for j,q in d.items():joined[k+j]+=p*q
        total=dict(joined)
        details.append(dict(session=session,asset=asset,candidates=len(group),calls=calls,up=up,down=down,
                            flat_or_unverified=unknown,observed_matches=wins,
                            random_direction_expected_matches=float(sum(k*p for k,p in d.items())),
                            possible_match_counts=len(d)))
    if sum(total.values())!=1:raise ValueError("INVALID_NULL_DISTRIBUTION")
    mean=sum(k*p for k,p in total.items());tail=sum(p for k,p in total.items() if k>=observed)
    return dict(status="DESCRIPTIVE_DIRECTION_CONTROL_ONLY",**FLAGS,candidates=len(rows),observed_matches=observed,
                group_count=len(groups),groups_with_variable_score=mutable,rows_in_variable_groups=movable_rows,
                expected_matches_under_conditional_shuffle=float(mean),
                observed_minus_expected=float(observed-mean),
                conditional_tail_fraction=float(tail),
                inference_validated=False,assumption="EXCHANGEABLE_DIRECTIONS_WITHIN_SESSION_ASSET_NOT_ESTABLISHED",
                groups=details)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("cache",type=Path);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();rows=[];seen=set()
    for path in sorted(a.cache.glob("*.features.json")):
        f,o=verify_pair(path.read_bytes(),path.with_name(path.name.replace(".features.",".outcomes.")).read_bytes())
        if f["manifest_sha256"] in seen:raise ValueError("DUPLICATE_CACHE")
        seen.add(f["manifest_sha256"]);signals=[]
        for r in f["windows"]:
            h=r["history"];state=diagnosticar_contexto(h)["estado"];d=candidates(h,state)["GEO_FALSA_RUPTURA_2"]
            if d:signals.append(dict(session=f["session"],asset=r["asset"],sequence=r["sequence"],minute=r["minute"],strict=r["strict"],regime=state,direction=d))
        for r in strict_unique(signals,["MIXTO"]):
            rows.append(dict(r,call_label=o[(r["asset"],r["minute"],r["sequence"])]["call_label"]))
    if seen!=set(KNOWN):raise ValueError("THREE_CONSUMED_SESSIONS_REQUIRED")
    r=matched_control(rows)
    with a.output.open("x",encoding="utf-8") as out:json.dump(r,out,indent=2,allow_nan=False)
    print(json.dumps({k:v for k,v in r.items() if k!="groups"},indent=2))

if __name__=="__main__":main()
