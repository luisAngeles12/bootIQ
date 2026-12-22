"""Pre-registered, data-only fixed MIXTO false-breakout protocol.

No collection or evaluation before certified inventory and external registration.
No trading, learning, parameter tuning, or automatic promotion.
"""
import argparse
import json
from pathlib import Path
from datetime import datetime,timezone

import validar_reversion_prospectiva_v1 as prior
import validar_complementariedad_prospectiva_v1 as complement
from auditar_falsa_ruptura_recepcion_v1 import replay,unique_minutes
from auditar_robustez_familias_intravela import blocks_by_unique_minute

ROOT=Path(__file__).resolve().parent
PROTOCOL="FALSE_BREAKOUT_MIXTO_PROSPECTIVE_V1"
EXTRA=("validar_falsa_ruptura_prospectiva_v1.py","auditar_falsa_ruptura_recepcion_v1.py",
       "validar_complementariedad_prospectiva_v1.py","inventario-complementariedad-visible.json",
       "inventario-complementariedad-reportado.json","calidad_temporal_intravela_v2.py",
       "auditar_complementariedad_v1.py","auditar_aproximacion_nivel_v1.py","contrastar_archivos_m1.py")
CRITERIA=dict(min_binary=prior.MIN_OUTCOMES,min_active_days=prior.MIN_ACTIVE_DAYS,
              min_coverage=prior.MIN_COVERAGE,min_rate=.6,min_complete_blocks=3,
              block_size=20,min_matches_per_block=12,payouts=list(prior.PAYOUTS),
              min_positive_active_days_fraction=.6,require_positive_day_bootstrap=True)
RULE=dict(detector="GEO_FALSA_RUPTURA_2",regime="MIXTO",history=24,
          receipt_status="CONTEXT_IDENTICAL",collision_policy="EXCLUDE_ALL_BEFORE_REGIME_AND_RECEIPT",
          clock="NORMALIZED_PLUS_100_MS",denominator="ALL_EVALUATED_24_M1_WINDOWS",
          labels="OBSERVED_DIRECTIONAL_PROXY_ONLY",flat_unverified="NON_MATCH")


def hashes():
    return {n:prior.digest((ROOT/n).read_bytes()) for n in EXTRA}


def create(start_day,hour,inventory_raw,*,now=None):
    # Reuse existing strict inventory/known-source checks, including later quarantine.
    b=complement.create(start_day,hour,inventory_raw,now=now)["capture_plan"]
    return dict(protocol=PROTOCOL,capture_plan=b,rule=RULE,criteria=CRITERIA,
                extra_code_sha256=hashes(),external_preregistration_required=True,
                authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True)


def validate(p,expected_sha,raw,inventory_raw):
    if prior.digest(raw)!=expected_sha:raise ValueError("PLAN_HASH_MISMATCH")
    if p.get("protocol")!=PROTOCOL:raise ValueError("WRONG_PROTOCOL")
    b=p["capture_plan"]
    if create(b["start_day"],b["utc_hour"],inventory_raw,now=b["slots"][0]["start"]-1)!=p:
        raise ValueError("PLAN_OR_CODE_CHANGED")


def score(reports,slot_days):
    if len(slot_days)!=prior.DAYS or len(set(slot_days))!=prior.DAYS or slot_days!=sorted(slot_days):
        raise ValueError("INVALID_FIXED_DAYS")
    daily={d:[] for d in slot_days};seen=set();sessions=set();hashes_seen=set();eligible=0
    for day,base,r in reports:
        if day not in daily or day in seen or r["session"] in sessions or r["manifest_sha256"] in hashes_seen:
            raise ValueError("DUPLICATE_OR_OUTSIDE_SESSION")
        seen.add(day);sessions.add(r["session"]);hashes_seen.add(r["manifest_sha256"])
        if (r["status"]!="DEVELOPMENT_RECEIPT_LATENCY_ONLY" or r["baseline_equivalent"] is not True
            or r["evaluation_sealed"] is not True or any(r[k] is not False for k in
                ("authorizes_trades","authorizes_learning","confirmatory_evidence"))):
            raise ValueError("UNSAFE_REPLAY")
        if (base["session"]!=r["session"] or base["manifest_sha256"]!=r["manifest_sha256"] or
                base["status"]!="DEVELOPMENT_DIRECTIONAL_STUDY_ONLY" or base["evaluation_sealed"] is not True or
                base["authorizes_trades"] is not False or base["authorizes_learning"] is not False):
            raise ValueError("BASELINE_MISMATCH")
        count=base["windows"]["24"]["coverage"]["evaluated"]
        if type(count) is not int or count<0 or len(r["signals"])>count:raise ValueError("INVALID_COVERAGE")
        eligible+=count
        keys={(s["asset"],s["minute"]) for s in r["signals"]}
        if len(keys)!=len(r["signals"]):raise ValueError("DUPLICATE_SIGNAL")
        for s in r["signals"]:
            if (type(s["minute"]) is not int or s["minute"]%60 or
                datetime.fromtimestamp(s["minute"],timezone.utc).date().isoformat()!=day or
                s["labels"]["100"] not in ("DIRECTIONAL_MATCH","DIRECTIONAL_MISMATCH","FLAT","UNVERIFIED")):
                raise ValueError("INVALID_SIGNAL")
        # Identical to the consumed development diagnostic: collision veto BEFORE regime/receipt.
        daily[day]=[dict(s,session=r["session"]) for s in unique_minutes(r["signals"])
                    if s["regime"]==RULE["regime"] and s["receipt_status"]==RULE["receipt_status"]]
    rows=[s for d in slot_days for s in daily[d]]
    n=len(rows);wins=sum(s["labels"]["100"]=="DIRECTIONAL_MATCH" for s in rows)
    binary=sum(s["labels"]["100"] in ("DIRECTIONAL_MATCH","DIRECTIONAL_MISMATCH") for s in rows)
    coverage=n/eligible if eligible else 0
    active=sum(bool(v) for v in daily.values())
    lower=prior.wilson_lower(wins,n)
    sample=[];fail=[]
    if len(seen)!=prior.DAYS:sample.append("INCOMPLETE_FIXED_HORIZON")
    if binary<prior.MIN_OUTCOMES:sample.append("INSUFFICIENT_OUTCOMES")
    if active<prior.MIN_ACTIVE_DAYS:sample.append("INSUFFICIENT_ACTIVE_DAYS")
    if any(s["labels"]["100"]=="UNVERIFIED" for s in rows):sample.append("UNVERIFIED_OUTCOMES")
    if coverage<prior.MIN_COVERAGE:fail.append("COVERAGE_BELOW_5_PERCENT")
    if not n or wins/n<.6:fail.append("RATE_BELOW_60_PERCENT")
    blocks=blocks_by_unique_minute(rows)
    complete=[b for b in blocks["blocks"] if b["complete"]]
    if len(complete)<CRITERIA["min_complete_blocks"]:sample.append("INSUFFICIENT_COMPLETE_BLOCKS")
    if any(b["DIRECTIONAL_MATCH"]<12 for b in complete):fail.append("BLOCK_BELOW_12")
    payouts={}
    for p in prior.PAYOUTS:
        stats=[(sum(prior.profit(s,p) for s in daily[d]),len(daily[d])) for d in slot_days]
        total=sum(x[0] for x in stats);positive=sum(x[0]>0 for x in stats)
        boot=prior.bootstrap([(pnl,n,0,0) for pnl,n in stats])["mean_pnl_lower"]
        if lower is None or lower<=1/(1+p):fail.append(f"LOWER_BOUND_BREAK_EVEN:{p}")
        if total<=0 or boot<=0:fail.append(f"PNL_OR_BOOTSTRAP_NOT_POSITIVE:{p}")
        if not active or positive/active<.6:fail.append(f"POSITIVE_DAYS_BELOW_60_PERCENT:{p}")
        payouts[str(p)]=dict(pnl=total,positive_days=positive,mean_pnl_lower=boot,
                            daily={d:dict(pnl=x[0],count=x[1]) for d,x in zip(slot_days,stats)})
    return dict(status="INCONCLUSIVE" if sample else "FAIL" if fail else "REVIEW_REQUIRED",
                authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True,
                confirmatory_evidence=False,external_review_required=True,
                sample_reasons=sample,performance_failures=fail,eligible_windows=eligible,selected=n,
                matches=wins,binary=binary,active_days=active,coverage=coverage,rate=wins/n if n else None,
                wilson_one_sided_lower=lower,chronological_blocks=blocks,payout_stress=payouts)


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
    # Only after every slot passes preflight, compute directional labels.
    reports=[]
    for s in b["slots"]:
        x=mapping[s["day"]];path=Path(x["path"]);sha=x["sha256"]
        base=prior.compare(path,sha,geometria_contextual=True)
        r=replay(path,sha,base)
        if r["session"]!=ids[s["day"]]:raise ValueError("SESSION_CHANGED_AFTER_PREFLIGHT")
        first,last=base["market_event_span_ns"]
        if not s["start"]*prior.NS<=first<=last<s["end"]*prior.NS:raise ValueError("REPLAY_SPAN_OUTSIDE_SLOT")
        reports.append((s["day"],base,r))
    return score(reports,[s["day"] for s in b["slots"]])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--inventory",type=Path,required=True)
    group=p.add_mutually_exclusive_group(required=True)
    group.add_argument("--create",metavar="UTC_START_DAY");group.add_argument("--plan",type=Path)
    p.add_argument("--utc-hour",type=int,default=14);p.add_argument("--plan-sha")
    p.add_argument("--ledger",type=Path);p.add_argument("--output",type=Path)
    p.add_argument("--collect",action="store_true");p.add_argument("--run",action="store_true")
    p.add_argument("--root",type=Path);p.add_argument("--once",action="store_true")
    a=p.parse_args();inv=a.inventory.read_bytes()
    if a.create:
        if a.ledger or a.plan_sha or a.collect or a.run or a.root or a.once:p.error("create cannot evaluate or collect")
        result=create(a.create,a.utc_hour,inv)
    else:
        if not a.plan_sha:p.error("externally registered plan hash required")
        raw=a.plan.read_bytes();plan=json.loads(raw)
        validate(plan,a.plan_sha,raw,inv)
        if a.collect:
            if not a.run or not a.root or a.ledger or a.output:p.error("explicit --run and --root required; no ledger/output")
            from config import MODO_CUENTA
            if MODO_CUENTA!="PRACTICE":raise RuntimeError("PRACTICE_REQUIRED")
            from recoger_reversion_programada_v1 import collect,STATUS_TERMINAL
            from bloqueo_intravela_v2 import CaptureLock,DEFAULT_LOCK
            def verify_frozen():validate(plan,a.plan_sha,a.plan.read_bytes(),a.inventory.read_bytes())
            with CaptureLock(DEFAULT_LOCK.with_name(".intravela_v2.schedule.lock")):
                result=collect(plan["capture_plan"],a.plan_sha,a.root,once=a.once,verify_frozen=verify_frozen)
            print(json.dumps(result,indent=2,allow_nan=False))
            if any(r["status"] in STATUS_TERMINAL for r in result["slots"].values()):raise SystemExit(1)
            return
        if a.run or a.root or a.once or not a.ledger:p.error("complete ledger required for evaluation")
        result=evaluate(plan,json.loads(a.ledger.read_bytes()))
    if a.output:
        with a.output.open("x",encoding="utf-8") as f:json.dump(result,f,indent=2,allow_nan=False)
    print(json.dumps(result,indent=2,allow_nan=False))

if __name__=="__main__":main()
