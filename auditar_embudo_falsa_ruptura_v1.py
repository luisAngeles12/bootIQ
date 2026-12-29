"""Feature-only coverage census for the unchanged frozen false-breakout rule.

No outcome labels used for counting or choosing filters. Hypothetical
removal of filters is an upper bound, not a proposed detector.
"""
import argparse,json
from collections import Counter
from pathlib import Path
from preparar_ventanas_desarrollo_v1 import FLAGS,KNOWN,verify_pair
from contexto_mercado_fresco import diagnosticar_contexto
from estrategia_geometria_contextual_v1 import candidates

def funnel(rows,denom):
    if type(denom) is not int or denom<0 or len(rows)>denom:raise ValueError("INVALID_DENOMINATOR")
    if len({(r["asset"],r["minute"]) for r in rows})!=len(rows):raise ValueError("DUPLICATE_WINDOW")
    minutes=Counter(r["minute"] for r in rows)
    unique=[r for r in rows if minutes[r["minute"]]==1]
    mixed=[r for r in unique if r["regime"]=="MIXTO"]
    strict=[r for r in mixed if r["strict"]]
    return dict(windows=denom,raw=len(rows),unique_minute_upper_bound=len(minutes),
                after_collision_veto=len(unique),removed_collisions=len(rows)-len(unique),
                after_mixed=len(mixed),removed_nonmixed=len(unique)-len(mixed),
                after_strict_receipt=len(strict),removed_receipt=len(mixed)-len(strict),
                coverage=len(strict)/denom if denom else None)

def audit(cache):
    sessions={};seen=set()
    for p in sorted(cache.glob("*.features.json")):
        f,_=verify_pair(p.read_bytes(),p.with_name(p.name.replace(".features.",".outcomes.")).read_bytes())
        if f["manifest_sha256"] in seen:raise ValueError("DUPLICATE_CACHE")
        seen.add(f["manifest_sha256"]);rows=[]
        for x in f["windows"]:
            state=diagnosticar_contexto(x["history"])["estado"]
            if candidates(x["history"],state)["GEO_FALSA_RUPTURA_2"]:
                rows.append(dict(asset=x["asset"],minute=x["minute"],regime=state,strict=x["strict"]))
        sessions[f["session"]]=funnel(rows,f["coverage"]["windows"])
    if seen!=set(KNOWN):raise ValueError("THREE_CONSUMED_SESSIONS_REQUIRED")
    keys=[k for k in next(iter(sessions.values())) if k!="coverage"]
    t={k:sum(s[k] for s in sessions.values()) for k in keys}
    n=t["windows"];required=(n+19)//20
    t.update(coverage=t["after_strict_receipt"]/n,raw_coverage_upper_bound=t["raw"]/n,
             one_per_minute_upper_bound=t["unique_minute_upper_bound"]/n,
             candidates_required_for_five_percent=required,
             additional_required=required-t["after_strict_receipt"],
             raw_count_below_required=t["raw"]<required,
             one_per_minute_count_below_required=t["unique_minute_upper_bound"]<required)
    return dict(status="DEVELOPMENT_FEATURE_COVERAGE_ONLY",**FLAGS,
                rule="UNCHANGED_GEO_FALSA_RUPTURA_2_MIXTO",sessions=sessions,total=t,
                limitations=["Counts only, not outcome evaluation",
                             "Raw and unique-minute counts are optimistic upper bounds, not permission to relax filters",
                             "Three previously consumed captures, not a future coverage prediction"])

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("cache",type=Path);p.add_argument("--output",required=True,type=Path);a=p.parse_args()
    d=audit(a.cache)
    with a.output.open("x",encoding="utf-8") as f:json.dump(d,f,indent=2,allow_nan=False)
    print(json.dumps(d,indent=2))
if __name__=="__main__":main()
