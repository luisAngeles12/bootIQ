"""Statistical kernel only: no broker, candidate promotion or holdout access."""
import math
import random
from collections import defaultdict
from datetime import datetime, timezone
from fractions import Fraction

PAYOUT = Fraction(83,100)
STRESS = Fraction(75,100)
BOOTSTRAP_SEED = 6107
BOOTSTRAP_REPS = 10000
Z95 = 1.6448536269514722


def wilson_lower(wins, n):
    if type(n) is not int or type(wins) is not int or not 0 <= wins <= n:
        raise ValueError("INVALID_COUNTS")
    if not n:
        return None
    p = wins/n
    z = Z95
    return (p+z*z/(2*n)-z*math.sqrt(p*(1-p)/n+z*z/(4*n*n)))/(1+z*z/n)


def pnl(wins, losses, payout=PAYOUT):
    return wins*payout-losses


def day_utc(t):
    return datetime.fromtimestamp(t,timezone.utc).date().isoformat()


def bootstrap_lower(days):
    """Resample entire UTC days, preserving intra-day dependence.

    Statistic: total PnL divided by selected outcomes in resampled days.
    Empty days remain in the sampling universe; empty resamples get zero.
    """
    if not days or not any(w+l for w,l in days):
        return None
    rng=random.Random(BOOTSTRAP_SEED)
    values=[]
    n=len(days)
    for _ in range(BOOTSTRAP_REPS):
        w=l=0
        for _ in range(n):
            a,b=days[rng.randrange(n)]
            w+=a
            l+=b
        values.append(float(pnl(w,l)/(w+l)) if w+l else 0.0)
    values.sort()
    return values[math.floor(.05*(len(values)-1))]


def summarize(rows):
    """Rows must already have validated, resolved binary outcomes."""
    w=sum(r["result"]=="WIN" for r in rows)
    l=sum(r["result"]=="LOSS" for r in rows)
    if w+l!=len(rows):
        raise ValueError("UNSUPPORTED_OUTCOME")
    return {"n":w+l,"wins":w,"losses":l,"winrate":w/(w+l) if w+l else None,
            "pnl_83":float(pnl(w,l)),"pnl_75":float(pnl(w,l,STRESS)),
            "wilson_lower_95":wilson_lower(w,w+l)}


def metrics(rows, eligible_count, calendar_days):
    """Descriptive metrics on an already selected chronological cohort.

    Does not certify source integrity, causal features, selection or freeze.
    No PASS is returned by this kernel.
    """
    if type(eligible_count) is not int or eligible_count < len(rows):
        raise ValueError("INVALID_DENOMINATOR")
    if not calendar_days or sorted(set(calendar_days))!=list(calendar_days):
        raise ValueError("INVALID_CALENDAR")
    parsed=[datetime.strptime(d,"%Y-%m-%d").date() for d in calendar_days]
    if any(d.isoformat()!=s for d,s in zip(parsed,calendar_days)) or any((b-a).days!=1 for a,b in zip(parsed,parsed[1:])):
        raise ValueError("NONCONTIGUOUS_CALENDAR")
    by_day={d:[] for d in calendar_days}
    by_asset=defaultdict(list)
    ids=set()
    last_end=None
    for row in rows:
        ident=row["id"]
        t,end=row["signal_ts"],row["maturity_ts"]
        if not isinstance(ident,str) or not ident or ident in ids:
            raise ValueError("INVALID_ID")
        if type(t) is not int or type(end) is not int or end<=t:
            raise ValueError("INVALID_INTERVAL")
        if last_end is not None and t<last_end:
            raise ValueError("OVERLAPPING_OR_UNORDERED")
        if day_utc(t) not in by_day or day_utc(end) not in by_day:
            raise ValueError("OUTSIDE_CALENDAR")
        if not isinstance(row["asset"],str) or not row["asset"]:
            raise ValueError("INVALID_ASSET")
        ids.add(ident)
        last_end=end
        by_day[day_utc(t)].append(row)
        by_asset[row["asset"]].append(row)
    overall=summarize(rows)
    daily={d:summarize(v) for d,v in by_day.items()}
    active=[v for v in daily.values() if v["n"]]
    positive=sum(v["pnl_83"]>0 for v in active)
    lower=bootstrap_lower([(v["wins"],v["losses"]) for v in daily.values()])
    coverage=len(rows)/eligible_count if eligible_count else None
    gates={
        "sample":len(rows)>=200,
        "calendar_days":len(calendar_days)>=20,
        "active_days":len(active)>=10,
        "coverage":coverage is not None and coverage>=.05,
        "winrate":overall["winrate"] is not None and overall["winrate"]>=.60,
        "wilson":overall["wilson_lower_95"] is not None and overall["wilson_lower_95"]>float(1/(1+PAYOUT)),
        "pnl_83":overall["pnl_83"]>0,
        "pnl_75":overall["pnl_75"]>0,
        "positive_days":bool(active) and positive/len(active)>=.60,
        "bootstrap":lower is not None and lower>0,
    }
    return {"status":"DESCRIPTIVE_ONLY","authorizes_trades":False,"authorizes_learning":False,
            "overall":overall,"eligible_count":eligible_count,"coverage":coverage,
            "calendar_days":len(calendar_days),"active_days":len(active),
            "positive_active_days":positive,"bootstrap_lower_95":lower,
            "bootstrap_seed":BOOTSTRAP_SEED,"bootstrap_reps":BOOTSTRAP_REPS,
            "daily":daily,"assets":{a:summarize(v) for a,v in sorted(by_asset.items())},
            "blocks_20":[summarize(rows[i:i+20]) for i in range(0,len(rows),20)],
            "partial_gates":gates}
