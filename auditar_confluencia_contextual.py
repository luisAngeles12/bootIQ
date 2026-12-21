"""Development-only vote deduplication on identical asset/minute windows.

A vote from a child refinement is not independent of its parent.
Three mechanism groups are fixed before reviewing confluence outcomes.
No selected strategy, trades, learning or independent validation.
"""
import argparse
import hashlib
import json
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
from auditar_estabilidad_contextual import historical, causal
from auditar_robustez_familias_intravela import summary, blocks_by_unique_minute

GROUPS={
    "REVERSAL":("BASE","GEO_BASE_UBICACION","GEO_RECHAZO_NIVEL","GEO_FALSA_RUPTURA_2",
                "GEO_RECHAZO_TESTADO","GEO_RECHAZO_APROXIMACION","GEO_FALSA_RUPTURA_TESTADA",
                "GEO_FALSA_RUPTURA_CONFIRMACION","MOV_AGOTAMIENTO","MOV_AGOTAMIENTO_ZONA",
                "VOL_RECHAZO_CONTRACCION","VOL_RECHAZO_EXPANSION"),
    "COMPRESSION":("MOV_COMPRESION_RUPTURA","MOV_COMPRESION_ALINEADA",
                   "VOL_COMPRESION_ESPACIO","VOL_COMPRESION_EXTREMO"),
    "PULLBACK":("GEO_PULLBACK_TENDENCIA","IMP_RETROCESO_CONFIRMADO",
                "IMP_RETROCESO_SOMERO","IMP_RETROCESO_PROFUNDO"),
}
EXCLUDED=("IMP_REFERENCIA",) # descriptive trend comparator, not a setup
GROUP_BY_NAME={name:group for group,names in GROUPS.items() for name in names}
NAMES=("UNANIMOUS_UNION","ONE_GROUP","MULTIPLE_GROUPS","MULTIPLE_RAW_VOTES",
       "RAW_MULTIPLE_ONE_GROUP")
INVERSE={"DIRECTIONAL_MATCH":"DIRECTIONAL_MISMATCH",
         "DIRECTIONAL_MISMATCH":"DIRECTIONAL_MATCH","FLAT":"FLAT","UNVERIFIED":"UNVERIFIED"}


def oriented(row):
    return row["labels"] if row["direction"]=="call" else {k:INVERSE[v] for k,v in row["labels"].items()}


def classify(families):
    """Every asset/minute counted once, and conflicting directions abstain."""
    if set(families)!=set(GROUP_BY_NAME)|set(EXCLUDED):
        raise ValueError("UNEXPECTED_FAMILY_UNIVERSE")
    windows=defaultdict(list)
    for name in GROUP_BY_NAME:
        for row in families[name]:
            key=(row.get("session","HISTORICAL"),row["asset"],row["minute"])
            windows[key].append((name,row))
    cohorts={n:[] for n in NAMES}
    conflicts=[]
    histogram=Counter()
    group_combinations=Counter()
    pair_counts=defaultdict(Counter)
    for (session,asset,minute),votes in sorted(windows.items()):
        if len({n for n,_ in votes})!=len(votes):
            raise ValueError("DUPLICATE_WINDOW_VOTE")
        row=votes[0][1]
        normalized=oriented(row)
        for _,s in votes:
            if (oriented(s)!=normalized or s["regime"]!=row["regime"] or
                    s.get("entry_sequence")!=row.get("entry_sequence")):
                raise ValueError("INCONSISTENT_SHARED_WINDOW")
        direction={s["direction"] for _,s in votes}
        groups={GROUP_BY_NAME[n] for n,_ in votes}
        for (a,sa),(b,sb) in combinations(sorted(votes,key=lambda v:v[0]),2):
            pair_counts[(a,b)]["shared_windows"]+=1
            pair_counts[(a,b)]["same_direction" if sa["direction"]==sb["direction"] else "opposed_direction"]+=1
        group_combinations["+".join(sorted(groups))]+=1
        if len(direction)>1:
            conflicts.append(dict(session=session,asset=asset,minute=minute,
                                  regime=row["regime"],votes={n:s["direction"] for n,s in votes},
                                  group_count=len(groups)))
            continue
        signal=dict(session=session,asset=asset,minute=minute,regime=row["regime"],
                    direction=row["direction"],labels=row["labels"],raw_votes=len(votes),
                    groups=sorted(groups))
        histogram[str(len(votes))]+=1
        cohorts["UNANIMOUS_UNION"].append(signal)
        cohorts["ONE_GROUP" if len(groups)==1 else "MULTIPLE_GROUPS"].append(signal)
        if len(votes)>1:
            cohorts["MULTIPLE_RAW_VOTES"].append(signal)
            if len(groups)==1:cohorts["RAW_MULTIPLE_ONE_GROUP"].append(signal)
    return cohorts,conflicts,histogram,group_combinations,pair_counts


def analyze(families, *, sessions=()):
    cohorts,conflicts,hist,group_combinations,pair_counts=classify(families)
    result={}
    for name,rows in cohorts.items():
        result[name]=dict(outcomes=summary(rows),
                          by_asset={a:summary([s for s in rows if s["asset"]==a]) for a in sorted({s["asset"] for s in rows})},
                          by_regime={r:summary([s for s in rows if s["regime"]==r]) for r in sorted({s["regime"] for s in rows})},
                          by_session={s:summary([r for r in rows if r["session"]==s]) for s in sessions},
                          blocks_by_session={s:blocks_by_unique_minute([r for r in rows if r["session"]==s]) for s in sessions})
    return dict(unique_candidate_windows=len(conflicts)+len(cohorts["UNANIMOUS_UNION"]),
                conflict_windows=len(conflicts),conflicts=conflicts,raw_vote_histogram=dict(hist),
                group_combinations=dict(group_combinations),
                pair_overlap=[dict(detectors=list(pair),first_windows=len(families[pair[0]]),
                                   second_windows=len(families[pair[1]]),**dict(counts))
                              for pair,counts in sorted(pair_counts.items())],
                cohorts=result)


def audit(historical_reports,causal_reports):
    h,assets=historical(historical_reports)
    c=causal(causal_reports)
    if not set(h)<=set(c):raise ValueError("MISSING_CAUSAL_FAMILY")
    if (max(r["last_minute"] for r in historical_reports)+60)*1_000_000_000>min(r["market_event_span_ns"][0] for r in causal_reports):
        raise ValueError("SOURCE_EPOCH_OVERLAP")
    sessions=sorted(r["session"] for r in causal_reports)
    common={n:[s for s in c[n] if s["asset"] in assets] for n in h}
    return dict(status="DEVELOPMENT_CONFLUENCE_ONLY",authorizes_trades=False,
                authorizes_learning=False,evaluation_sealed=True,mechanism_groups=GROUPS,
                excluded_comparators=EXCLUDED,historical=analyze(h),
                causal_all=analyze({n:c[n] for n in h},sessions=sessions),
                causal_common=analyze(common,sessions=sessions),
                limitations=["Same asset/minute and direction counted once; conflicts abstain",
                             "Groups reduce structural redundancy but are not independent",
                             "Labels for historical M1 and causal replay differ; no combined rates",
                             "Derived reports consumed in development; no candidate selection"])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--historical",type=Path,nargs="+",required=True)
    p.add_argument("--causal",type=Path,nargs="+",required=True)
    args=p.parse_args()
    def read(paths):
        raws=[p.read_bytes() for p in paths]
        return [json.loads(x) for x in raws],[hashlib.sha256(x).hexdigest() for x in raws]
    h,hh=read(args.historical);c,ch=read(args.causal)
    r=audit(h,c);r["derived_report_sha256"]=dict(historical=hh,causal=ch)
    print(json.dumps(r,indent=2,allow_nan=False))

if __name__=="__main__":main()
