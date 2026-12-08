"""Descriptive paired comparison on a supplied common opportunity universe."""
import math
import random
from collections import defaultdict
from fractions import Fraction
from evaluar_validacion_independiente import (
    metrics, day_utc, PAYOUT, STRESS, BOOTSTRAP_SEED, BOOTSTRAP_REPS,
)

ACTIONS = ("CALL", "PUT", "SKIP")


def payoff(action, outcome, payout):
    if action == "SKIP" or outcome == "FLAT":
        return Fraction(0)
    return payout if action == outcome else Fraction(-1)


def compare(universe, calendar_days):
    """Each opportunity has one identity, asset, interval and observed direction.

    candidate and baseline decisions are supplied, not inferred from labels.
    FLAT is reported separately and is excluded from binary winrate, not coverage.
    This function cannot prove the supplied decisions were made causally.
    """
    rows = list(universe)
    ids, keys = set(), set()
    last = None
    selected = {"candidate": [], "baseline": []}
    ends = {"candidate": None, "baseline": None}
    counts = {"candidate": 0, "baseline": 0}
    flats = {"candidate": 0, "baseline": 0}
    common = candidate_only = baseline_only = opposite = 0
    deltas = defaultdict(lambda: [Fraction(0), Fraction(0), 0])
    assets = defaultdict(lambda: [Fraction(0), Fraction(0), 0])
    for r in rows:
        ident, asset = r["id"], r["asset"]
        t, end = r["signal_ts"], r["maturity_ts"]
        if not isinstance(ident,str) or not ident or ident in ids:
            raise ValueError("INVALID_ID")
        if not isinstance(asset,str) or not asset:
            raise ValueError("INVALID_ASSET")
        if type(t) is not int or type(end) is not int or t%60 or end != t+60:
            raise ValueError("INVALID_M1_INTERVAL")
        key=(t,asset)
        if key in keys or (last is not None and key<last):
            raise ValueError("DUPLICATE_OR_UNORDERED_OPPORTUNITY")
        if day_utc(t) not in calendar_days or day_utc(end) not in calendar_days:
            raise ValueError("OUTSIDE_CALENDAR")
        ids.add(ident)
        keys.add(key)
        last=key
        outcome=r["outcome"]
        c,b=r["candidate"],r["baseline"]
        if outcome not in ("CALL","PUT","FLAT") or c not in ACTIONS or b not in ACTIONS:
            raise ValueError("INVALID_ACTION_OR_OUTCOME")
        common += c!="SKIP" and b!="SKIP"
        candidate_only += c!="SKIP" and b=="SKIP"
        baseline_only += b!="SKIP" and c=="SKIP"
        opposite += c!="SKIP" and b!="SKIP" and c!=b
        for name,action in (("candidate",c),("baseline",b)):
            if action=="SKIP":
                continue
            if ends[name] is not None and t<ends[name]:
                raise ValueError("OVERLAPPING_SELECTION")
            ends[name]=end
            counts[name]+=1
            if outcome=="FLAT":
                flats[name]+=1
                continue
            selected[name].append(dict(id=ident,asset=asset,signal_ts=t,maturity_ts=end,
                                       result="WIN" if action==outcome else "LOSS"))
        d83=payoff(c,outcome,PAYOUT)-payoff(b,outcome,PAYOUT)
        d75=payoff(c,outcome,STRESS)-payoff(b,outcome,STRESS)
        for bucket in (deltas[day_utc(t)],assets[asset]):
            bucket[0]+=d83
            bucket[1]+=d75
            bucket[2]+=1
    reports={}
    for name in selected:
        report=metrics(selected[name],len(rows),calendar_days)
        report["selected_including_flat"]=counts[name]
        report["flat"]=flats[name]
        report["action_coverage"]=counts[name]/len(rows) if rows else None
        reports[name]=report
    daily=[deltas[d] for d in calendar_days]
    total83=sum((d[0] for d in daily),Fraction(0))
    total75=sum((d[1] for d in daily),Fraction(0))
    lower=None
    if rows:
        rng=random.Random(BOOTSTRAP_SEED)
        samples=[]
        for _ in range(BOOTSTRAP_REPS):
            drawn=[daily[rng.randrange(len(daily))] for _ in daily]
            n=sum(d[2] for d in drawn)
            samples.append(float(sum(d[0] for d in drawn)/n) if n else 0.0)
        samples.sort()
        lower=samples[math.floor(.05*(len(samples)-1))]
    def pack(d):
        return {"delta_pnl_83":float(d[0]),"delta_pnl_75":float(d[1]),"opportunities":d[2]}
    return {"status":"DESCRIPTIVE_ONLY","authorizes_trades":False,"authorizes_learning":False,
            "opportunities":len(rows),"models":reports,"common":common,
            "candidate_only":candidate_only,"baseline_only":baseline_only,"opposite":opposite,
            "delta_pnl_83":float(total83),"delta_pnl_75":float(total75),
            "delta_per_opportunity":float(total83/len(rows)) if rows else None,
            "paired_day_bootstrap_lower_95":lower,
            "daily":{d:pack(deltas[d]) for d in calendar_days},
            "assets":{a:pack(v) for a,v in sorted(assets.items())},
            "limitations":["supplied universe and decisions not independently verified",
                           "flat payoff zero assumed; broker settlement not verified",
                           "day resampling does not eliminate between-day dependence"]}
