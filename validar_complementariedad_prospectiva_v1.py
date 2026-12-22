"""Separate prospective union protocol; collects quotes only, never authorizes orders.

Externally register the exact plan hash before first slot. Certification of
the prior inventory, and the time of registration, require external review.
Reuse the fixed 25-slot data collector without changing the reversal protocol.
"""
import argparse
import json
import tempfile
import time
from datetime import datetime,timezone
from pathlib import Path

import validar_reversion_prospectiva_v1 as prior
from auditar_complementariedad_v1 import analyze,combine,_approach_rows
from evaluar_reversion_contraria_v1 import diagnose
from auditar_aproximacion_nivel_v1 import replay as approach
from auditar_robustez_familias_intravela import blocks_by_unique_minute,summary

ROOT=Path(__file__).resolve().parent
SEED="inventario-complementariedad-visible.json"
REPORTED="inventario-complementariedad-reportado.json"
EXTRA_FILES=("validar_complementariedad_prospectiva_v1.py",
             "auditar_complementariedad_v1.py","auditar_aproximacion_nivel_v1.py",
             "contrastar_archivos_m1.py","calidad_temporal_intravela_v2.py",SEED,REPORTED)
PROTOCOL="COMPLEMENTARIEDAD_PROSPECTIVA_V1"
CRITERIA=dict(min_binary=prior.MIN_OUTCOMES,min_active_days=prior.MIN_ACTIVE_DAYS,
              min_coverage=prior.MIN_COVERAGE,min_rate=.6,min_complete_blocks=3,
              min_matches_per_block=12,payouts=list(prior.PAYOUTS),
              min_positive_active_days_fraction=.6,require_positive_day_bootstrap=True)


def extra_hashes():
    return {n:prior.digest((ROOT/n).read_bytes()) for n in EXTRA_FILES}


def create(start_day,hour,inventory_raw,*,now=None):
    # Base plan retains every existing certification, review and time veto.
    base=prior.plan(start_day,hour,inventory_raw,now=now)
    inv=json.loads(inventory_raw)
    # Both raw-verified development sources and locally reported metadata are
    # mandatory exclusions. The latter is not a new certification or seed.
    known=[s for name in (SEED,REPORTED) for s in json.loads((ROOT/name).read_bytes())["sources"]]
    indexed={x["manifest_sha256"]:x for x in inv["sources"]}
    if not {x["manifest_sha256"] for x in known}<=set(indexed):
        raise ValueError("COMPLEMENTARITY_CONSUMED_SOURCES_MISSING")
    for source in known:
        item=indexed[source["manifest_sha256"]]
        if (item.get("records")!=source["records"] or
            type(item.get("max_timestamp_ns")) is not int or item["max_timestamp_ns"]<source["max_timestamp_ns"]):
            raise ValueError("KNOWN_SOURCE_METADATA_MISMATCH")
    return dict(protocol=PROTOCOL,capture_plan=base,extra_code_sha256=extra_hashes(),criteria=CRITERIA,
                rule="Union of separately de-overlapped reversal and acceleration, veto cross-candidate collisions and opposed directions",
                external_preregistration_required=True,authorizes_trades=False,
                authorizes_learning=False,evaluation_sealed=True)


def validate(p,expected_sha,raw,inventory_raw):
    if prior.digest(raw)!=expected_sha:raise ValueError("PLAN_HASH_MISMATCH")
    if p.get("protocol")!=PROTOCOL:raise ValueError("WRONG_PROTOCOL")
    b=p["capture_plan"]
    rebuilt=create(b["start_day"],b["utc_hour"],inventory_raw,now=b["slots"][0]["start"]-1)
    if rebuilt!=p:raise ValueError("PLAN_OR_CODE_CHANGED")


def score(triples,slot_days):
    diagnostic=analyze(triples)
    if len(slot_days)!=prior.DAYS or len(set(slot_days))!=prior.DAYS:
        raise ValueError("INVALID_FIXED_DAYS")
    daily={d:[] for d in slot_days};baseline={d:[] for d in slot_days}
    session_days=set()
    for base,p,a in triples:
        first,last=base["market_event_span_ns"]
        days={datetime.fromtimestamp(t//prior.NS,timezone.utc).date().isoformat() for t in (first,last)}
        if len(days)!=1 or not days<=set(slot_days) or days&session_days:
            raise ValueError("SESSION_DAY_OUTSIDE_OR_DUPLICATED")
        session_days.update(days)
        rev=diagnose(p["signals"])[1]
        acc=_approach_rows(a,base["session"],first//60_000_000_000*60,last//60_000_000_000*60)
        rows,_,_=combine(rev,acc)
        for xs,dest in ((rows,daily),(rev,baseline)):
            for r in xs:
                d=datetime.fromtimestamp(r["minute"],timezone.utc).date().isoformat()
                if d not in dest:raise ValueError("SIGNAL_OUTSIDE_HORIZON")
                dest[d].append(r)
    chosen=[r for d in slot_days for r in daily[d]]
    n=len(chosen);wins=sum(r["labels"]["100"]=="DIRECTIONAL_MATCH" for r in chosen)
    eligible=diagnostic["common_denominator"]
    if eligible<n:raise ValueError("INVALID_EVALUATED_COVERAGE")
    coverage=n/eligible if eligible else 0.
    binary=summary(chosen)["binary_count"]
    insufficient=[];failures=[]
    if binary<prior.MIN_OUTCOMES:insufficient.append("INSUFFICIENT_OUTCOMES")
    if sum(bool(v) for v in daily.values())<prior.MIN_ACTIVE_DAYS:insufficient.append("INSUFFICIENT_ACTIVE_DAYS")
    if len(triples)!=prior.DAYS:insufficient.append("INCOMPLETE_FIXED_HORIZON")
    if any(r["labels"]["100"]=="UNVERIFIED" for r in chosen):insufficient.append("UNVERIFIED_OUTCOMES")
    if coverage<prior.MIN_COVERAGE:failures.append("COVERAGE_BELOW_5_PERCENT")
    if not n or wins/n<.6:failures.append("RATE_BELOW_60_PERCENT")
    lower=prior.wilson_lower(wins,n)
    payouts={}
    for p in prior.PAYOUTS:
        day_stats=[(sum(prior.profit(r,p) for r in daily[d]),len(daily[d]),
                    sum(prior.profit(r,p) for r in baseline[d]),len(baseline[d])) for d in slot_days]
        total=sum(x[0] for x in day_stats);active=sum(x[1]>0 for x in day_stats)
        positive=sum(x[0]>0 for x in day_stats);boot=prior.bootstrap(day_stats)
        if lower is None or lower<=1/(1+p):failures.append(f"LOWER_BOUND_BREAK_EVEN:{p}")
        if total<=0 or boot["mean_pnl_lower"]<=0:failures.append(f"PNL_OR_BOOTSTRAP_NOT_POSITIVE:{p}")
        if not active or positive/active<.6:failures.append(f"POSITIVE_DAYS_BELOW_60_PERCENT:{p}")
        payouts[str(p)]=dict(union_pnl=total,reversal_pnl=sum(x[2] for x in day_stats),
                            active_days=active,positive_days=positive,bootstrap=boot,
                            by_day={d:dict(union_pnl=x[0],union_count=x[1],reversal_pnl=x[2],reversal_count=x[3])
                                    for d,x in zip(slot_days,day_stats)})
    blocks=blocks_by_unique_minute(chosen)
    complete=[b for b in blocks["blocks"] if b["complete"]]
    if len(complete)<3:insufficient.append("INSUFFICIENT_COMPLETE_BLOCKS")
    if any(b["DIRECTIONAL_MATCH"]<12 for b in complete):failures.append("BLOCK_BELOW_12")
    return dict(status="INCONCLUSIVE" if insufficient else "FAIL" if failures else "REVIEW_REQUIRED",
                authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True,
                sample_reasons=insufficient,performance_failures=failures,
                eligible_windows=eligible,selected=n,binary=binary,coverage=coverage,
                rate=wins/n if n else None,wilson_one_sided_lower=lower,
                payout_stress=payouts,chronological_blocks=blocks,diagnostic=diagnostic,
                limitations=["Observed directional labels, no broker execution or payouts",
                             "Reversal-only baseline comparison is descriptive, not an extra optimized gate",
                             "External review of preregistration and complete prior inventory mandatory",
                             "No automatic trading authorization"])


def evaluate(p,ledger):
    b=p["capture_plan"]
    mapping={x["day"]:x for x in ledger}
    if len(mapping)!=len(ledger) or set(mapping)!={s["day"] for s in b["slots"]}:
        raise ValueError("INCOMPLETE_OR_DUPLICATE_SLOT_LEDGER")
    used=set(b["prior_manifest_sha256"]);ids={}
    for s in b["slots"]:
        x=mapping[s["day"]]
        identity=prior.preflight(s,x["path"],x["sha256"],b["prior_max_timestamp_ns"],used)
        if identity in ids.values():raise ValueError("DUPLICATE_SESSION")
        ids[s["day"]]=identity;used.add(x["sha256"])
    # All slots preflighted before any replay labels are computed.
    triples=[]
    for s in b["slots"]:
        x=mapping[s["day"]];path=Path(x["path"]);sha=x["sha256"]
        base=prior.compare(path,sha,impulso_contextual=True)
        with tempfile.TemporaryDirectory() as tmp:
            report=Path(tmp)/"base.json";report.write_text(json.dumps(base),encoding="utf-8")
            pressure=prior.pressure(path,sha,report)
        a=approach(path,sha)
        if base["session"]!=ids[s["day"]]:raise ValueError("SESSION_CHANGED_AFTER_PREFLIGHT")
        first,last=base["market_event_span_ns"]
        if not s["start"]*prior.NS<=first<=last<s["end"]*prior.NS:
            raise ValueError("REPLAY_SPAN_OUTSIDE_SLOT")
        triples.append((base,pressure,a))
    return score(triples,[s["day"] for s in b["slots"]])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory",type=Path,required=True)
    g=parser.add_mutually_exclusive_group(required=True)
    g.add_argument("--create",metavar="UTC_START_DAY")
    g.add_argument("--plan",type=Path)
    parser.add_argument("--utc-hour",type=int,default=14)
    parser.add_argument("--plan-sha");parser.add_argument("--ledger",type=Path)
    parser.add_argument("--collect",action="store_true");parser.add_argument("--run",action="store_true")
    parser.add_argument("--root",type=Path);parser.add_argument("--once",action="store_true")
    args=parser.parse_args();inv=args.inventory.read_bytes()
    if args.create:
        if args.collect or args.run:parser.error("create does not collect")
        result=create(args.create,args.utc_hour,inv)
    else:
        if not args.plan_sha:parser.error("plan hash required")
        raw=args.plan.read_bytes();p=json.loads(raw);validate(p,args.plan_sha,raw,inv)
        if args.collect:
            if not args.run or not args.root or args.ledger:parser.error("explicit --run and --root required for collection")
            from config import MODO_CUENTA
            if MODO_CUENTA!="PRACTICE":raise RuntimeError("PRACTICE_REQUIRED")
            from recoger_reversion_programada_v1 import collect,STATUS_TERMINAL
            from bloqueo_intravela_v2 import CaptureLock,DEFAULT_LOCK
            def verify_frozen():validate(p,args.plan_sha,args.plan.read_bytes(),args.inventory.read_bytes())
            with CaptureLock(DEFAULT_LOCK.with_name(".intravela_v2.schedule.lock")):
                result=collect(p["capture_plan"],args.plan_sha,args.root,once=args.once,verify_frozen=verify_frozen)
            print(json.dumps(result,indent=2,allow_nan=False))
            if any(r["status"] in STATUS_TERMINAL for r in result["slots"].values()):raise SystemExit(1)
            return
        if args.run or not args.ledger:parser.error("evaluation requires --ledger; never --run")
        if time.time()<p["capture_plan"]["slots"][-1]["end"]:raise ValueError("HORIZON_NOT_ENDED")
        result=evaluate(p,json.loads(args.ledger.read_bytes()))
    print(json.dumps(result,indent=2,allow_nan=False))

if __name__=="__main__":main()
