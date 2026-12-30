"""Frozen second development contrast: tail confirmation on structural signals.
Existing acceptance/rejection primary, internal pivots robustness comparator.
Collision-veto baseline is fixed before any path filter. No outcome tuning.
"""
import argparse,json
from collections import Counter
from pathlib import Path
from preparar_ventanas_desarrollo_v1 import KNOWN,FLAGS,verify_pair
from auditar_aceptacion_estructura_v1 import detect as structural,REGIMES as structural_regimes,orient
from auditar_interaccion_pivotes_v1 import detect as pivots,REGIMES as pivot_regimes
from auditar_rechazo_tercios_v1 import strict_unique,label_summary
from auditar_trayectoria_preentrada_v1 import read_prefixes,seconds_path,directions

RULE=dict(primary="STRUCTURAL_ACCEPTANCE_REJECTION",robustness="INTERNAL_PIVOT_INTERACTION",
          collision="EXISTING_BASELINE_BEFORE_PATH_FILTER",
          comparison="BASELINE_VS_LAST_30S_CONFIRMATION_VS_WHOLE_BODY_CONFIRMATION",
          ties="ABSTAIN",coverage=.05,target=.60,budget_ms=100)

def aligned(d,b,t):
    target=1 if d=="call" else -1 if d=="put" else None
    if target is None:raise ValueError("INVALID_DIRECTION")
    return b==target,t==target

def evaluate(f,o,groups,entries,detector,regimes):
    raw=[];lookup={}
    for r in f["windows"]:
        hit=detector(r["history"])
        if hit:
            name,d,reg=hit
            raw.append(dict(asset=r["asset"],minute=r["minute"],sequence=r["sequence"],strict=r["strict"],regime=reg,direction=d))
            lookup[r["sequence"]]=r
    base=strict_unique(raw,regimes);partitions={k:[] for k in ("baseline","path_available","body_confirm","tail_confirm","both_confirm","tail_not_confirm")}
    for x in base:
        r=lookup[x["sequence"]];asset,cutoff=entries[x["sequence"]]
        if asset!=x["asset"]:raise ValueError("ASSET_MISMATCH")
        v=seconds_path(groups[(asset,x["minute"]-60)],r["history"][-1],x["sequence"],cutoff)
        partitions["baseline"].append(x)
        if v is None:continue
        partitions["path_available"].append(x)
        b,t=aligned(x["direction"],*directions(v))
        if b:partitions["body_confirm"].append(x)
        if t:partitions["tail_confirm"].append(x)
        else:partitions["tail_not_confirm"].append(x)
        if b and t:partitions["both_confirm"].append(x)
    # Labels are only joined after all subsets have been decided.
    def summarize(rows):
        return label_summary([dict(x,label=orient(o[(x["asset"],x["minute"],x["sequence"])]["call_label"],x["direction"])) for x in rows],f["coverage"]["windows"])
    return dict(raw_candidates=len(raw),**{k:summarize(v) for k,v in partitions.items()})

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache",type=Path,required=True);p.add_argument("--captures",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();seen=set();results={}
    for fp in sorted(a.cache.glob("*.features.json")):
        f,o=verify_pair(fp.read_bytes(),fp.with_name(fp.name.replace(".features.",".outcomes.")).read_bytes())
        if f["manifest_sha256"] in seen:raise ValueError("DUPLICATE")
        seen.add(f["manifest_sha256"]);g,e=read_prefixes(a.captures/f["session"],f)
        r={name:evaluate(f,o,g,e,det,reg) for name,det,reg in (("structural",structural,structural_regimes),("pivots",pivots,pivot_regimes))}
        results[f["session"]]=r
        print(f["session"],{name:{k:(v["DIRECTIONAL_MATCH"],v["candidates"]) for k,v in x.items() if isinstance(v,dict)} for name,x in r.items()},flush=True)
    if seen!=set(KNOWN):raise ValueError("THREE_CONSUMED_SESSIONS_REQUIRED")
    with a.output.open("x") as out:json.dump(dict(status="DEVELOPMENT_ONLY",**FLAGS,rule=RULE,sessions=results),out,indent=2,allow_nan=False)
if __name__=="__main__":main()
