"""Fixed-horizon offline validation harness, NEVER trading authorization.

Plan and code hashes must be committed externally before collection. A
complete, audited prior inventory is a prerequisite, not proven by JSON.
All 25 predeclared UTC slots must be supplied, no best-session selection.
"""
import argparse
import hashlib
import json
import math
import random
import tempfile
from collections import defaultdict
from datetime import datetime,timedelta,timezone
from pathlib import Path

from comparar_familias_intravela_desarrollo import compare,checked_manifest
from auditar_presion_intravela import audit as pressure
from almacenar_intravela_v2 import verify,open_segment
from evaluar_reversion_contraria_v1 import audit as frozen_audit,diagnose,CANDIDATE
from auditar_robustez_familias_intravela import summary,blocks_by_unique_minute

NS=10**9
DAYS=25
SLOT_HOURS=6
MIN_SPAN_SECONDS=3*3600+45*60
CAPTURE_SECONDS=14400
CAPTURE_TIMEOUT=15000
START_GRACE_SECONDS=600
MIN_OUTCOMES=200
MIN_ACTIVE_DAYS=10
MIN_COVERAGE=.05
PAYOUTS=(.83,.75)
BOOTSTRAP_SEED=71321
BOOTSTRAP_REPS=5000
Z=1.6448536269514722
# Conservative floor from the local inventory received 2026-12-21.
# This does not certify the interrupted capture or the global inventory.
MIN_KNOWN_BOUNDARY_NS=1797792900000000000
KNOWN_CONSUMED={
    "f6e5d582e2b52f2d50f85abbd171a5bce955c55806412279bc075be6f829f52c",
    "3f737020f763fb95cdb93b5a8bf128450204ab03c9e844353c705ed715fd94a4",
    "920396ff1ca93a2de48e25da9fc764a56b9312cefbb4ed19e114a88c09f39c4f",
    "1fbda94a110aefffe06f5c173980a460e335254c742d20a8fb148c27faaa979c",
    "4aa28cedb609688a64d75a00cfa4caded8cef8e4308eae0ba7cabad24e9742d7",
    "af8f0bd771b4cd29f313de3a780a1bcc4459f438c58a142c635c97eb3edcb242",
}
CODE_FILES=(
 "validar_reversion_prospectiva_v1.py","recoger_reversion_programada_v1.py",
 "supervisor_intravela_v2.py","piloto_intravela_v2.py","recibir_intravela_v2.py",
 "bloqueo_intravela_v2.py","energia_intravela_v2.py","telemetria_intravela_v2.py",
 "evaluar_reversion_contraria_v1.py",
 "auditar_presion_intravela.py","auditar_confluencia_contextual.py","auditar_estabilidad_contextual.py",
 "auditar_repetibilidad_contextual.py","auditar_robustez_familias_intravela.py",
 "comparar_familias_intravela_desarrollo.py","reconciliar_resultados_intravela_v2.py",
 "auditar_minutos_intravela_v3.py","auditar_procesamiento_intravela_v2.py",
 "diagnosticar_arranque_intravela_v2.py","ventanas_calidad_intravela_v2.py",
 "almacenar_intravela_v2.py","esquema_intravela_v2.py","normalizar_intravela_v2.py",
 "recursos_disco_intravela_v2.py","contexto_mercado_fresco.py","estrategias_contexto_fresco.py",
 "estrategia_geometria_contextual_v1.py","estrategia_geometria_contextual_v2.py",
 "estrategia_movimiento_contextual_v1.py","estrategia_volatilidad_contextual_v1.py",
 "estrategia_impulso_retroceso_v1.py","estrategia_choch_estructural_v1.py",
 "estrategia_pullback_ema_estructural_v1.py","estrategia_pullback_ema_estructural_v2.py",
 "estrategia_rechazo_mecha_v1.py","estrategia_rechazo_mecha_v2.py",
 "estrategia_rechazo_mecha_v3.py","estrategia_rechazo_mecha_v4.py",
 "geometria_rechazo_ohlc.py","cribar_compresion_m1.py","price_action.py","indicadores.py","zonas.py",
)


def digest(raw):return hashlib.sha256(raw).hexdigest()


def code_hashes():
    root=Path(__file__).resolve().parent
    return {name:digest((root/name).read_bytes()) for name in CODE_FILES}


def slots(start_day,hour):
    start=datetime.strptime(start_day,"%Y-%m-%d").replace(tzinfo=timezone.utc)
    if type(hour) is not int or not 0<=hour<=24-SLOT_HOURS:raise ValueError("INVALID_UTC_SLOT_HOUR")
    return [dict(day=(start+timedelta(days=i)).date().isoformat(),
                 start=int((start+timedelta(days=i,hours=hour)).timestamp()),
                 end=int((start+timedelta(days=i,hours=hour+SLOT_HOURS)).timestamp())) for i in range(DAYS)]


def plan(start_day,hour,inventory_raw,*,now=None):
    inventory=json.loads(inventory_raw)
    prior=inventory["max_timestamp_ns"]
    if type(prior) is not int or prior<=0:raise ValueError("INVALID_INVENTORY_BOUNDARY")
    if inventory.get("global_boundary_certified") is not True:
        raise ValueError("PRIOR_INVENTORY_NOT_CERTIFIED")
    # A hand-edited certification boolean must not hide outstanding review.
    if inventory.get("review") != [] or type(inventory.get("needs_review_count")) is not int or inventory["needs_review_count"] != 0:
        raise ValueError("PRIOR_INVENTORY_REVIEW_PENDING")
    if inventory.get("status") != "AUDITED_SOURCE_INVENTORY":
        raise ValueError("PRIOR_INVENTORY_STATUS_NOT_AUDITED")
    if inventory.get("authorizes_trades") is not False or inventory.get("authorizes_learning") is not False:
        raise ValueError("UNSAFE_INVENTORY")
    sources=inventory["sources"]
    hashes={s["manifest_sha256"] for s in sources}
    if not KNOWN_CONSUMED<=hashes or len(hashes)!=len(sources):raise ValueError("INCOMPLETE_KNOWN_INVENTORY")
    bounds=[s["max_timestamp_ns"] for s in sources]
    if any(type(b) is not int or b<=0 for b in bounds) or prior!=max(bounds) or prior<MIN_KNOWN_BOUNDARY_NS:
        raise ValueError("INVENTORY_BOUNDARY_MISMATCH")
    timeline=slots(start_day,hour)
    now=datetime.now(timezone.utc).timestamp() if now is None else now
    if timeline[0]["start"]<=now or timeline[0]["start"]*NS<=prior:raise ValueError("HORIZON_NOT_FUTURE")
    return dict(protocol="REVERSAL_PROSPECTIVE_V1_1",candidate=CANDIDATE,
                authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True,
                start_day=start_day,utc_hour=hour,slots=timeline,prior_max_timestamp_ns=prior,
                prior_inventory_sha256=digest(inventory_raw),prior_manifest_sha256=sorted(hashes),
                code_sha256=code_hashes(),coverage_denominator="ALL_EVALUATED_24_M1_WINDOWS",
                minimum_session_span_seconds=MIN_SPAN_SECONDS,capture_seconds=CAPTURE_SECONDS,
                capture_timeout_seconds=CAPTURE_TIMEOUT,start_grace_seconds=START_GRACE_SECONDS,bootstrap_seed=BOOTSTRAP_SEED,
                bootstrap_reps=BOOTSTRAP_REPS,payouts=list(PAYOUTS),
                external_preregistration_required=True)


def validate_plan(p,expected_sha,raw,inventory_raw):
    if digest(raw)!=expected_sha:raise ValueError("PLAN_HASH_MISMATCH")
    if p.get("protocol")!="REVERSAL_PROSPECTIVE_V1_1" or p.get("candidate")!=CANDIDATE:raise ValueError("WRONG_PROTOCOL")
    # Reconstruct exact plan relative to a time just before horizon; never
    # infer the real preregistration time from editable JSON.
    reconstructed=plan(p["start_day"],p["utc_hour"],inventory_raw,now=p["slots"][0]["start"]-1)
    if p!=reconstructed:raise ValueError("PLAN_OR_CODE_CHANGED")


def preflight(slot,path,sha,prior_ns,used):
    path=Path(path)
    if sha in used or sha in KNOWN_CONSUMED:raise ValueError("CONSUMED_OR_DUPLICATE_MANIFEST")
    m=checked_manifest(path,sha)
    if verify(path)!=m:raise ValueError("MANIFEST_MISMATCH")
    start=end=None;count=0
    for seg in m["segments"]:
        with open_segment(path/seg["file"],"rt") as f:
            for line in f:
                r=json.loads(line);count+=1
                event=r["quality"]["event_ns_candidate"];wall=r["receive_ns"]
                if any(type(x) is not int or x<=prior_ns or not slot["start"]*NS<=x<slot["end"]*NS for x in (event,wall)):
                    raise ValueError("SOURCE_OUTSIDE_FIXED_SLOT_OR_PRIOR_DATA")
                if r["channel"]=="candles-generated":
                    for c in r["payload"]["candles"].values():
                        # Require all raw candle intervals to originate after
                        # consumed data, including history-sized channels.
                        if type(c["from"]) is not int or type(c["to"]) is not int or c["from"]*NS<=prior_ns:
                            raise ValueError("SOURCE_CANDLE_OVERLAPS_PRIOR_DATA")
                    start=event if start is None else min(start,event)
                    end=event if end is None else max(end,event)
    if count!=m["records"] or start is None or end-start<MIN_SPAN_SECONDS*NS:
        raise ValueError("SESSION_TOO_SHORT")
    if digest((path/"manifest.json").read_bytes())!=sha:raise ValueError("MANIFEST_CHANGED")
    return m["session"]


def wilson_lower(wins,n):
    if not n:return None
    p=wins/n;d=1+Z*Z/n
    return (p+Z*Z/(2*n)-Z*math.sqrt(p*(1-p)/n+Z*Z/(4*n*n)))/d


def profit(row,payout):
    # Conservative stress model: flat/unverified treated as full loss.
    return payout if row["labels"]["100"]=="DIRECTIONAL_MATCH" else -1.


def bootstrap(daily,reps=BOOTSTRAP_REPS):
    """Resample all fixed calendar days (including zeros) together."""
    rng=random.Random(BOOTSTRAP_SEED);means=[];deltas=[]
    n=len(daily)
    for _ in range(reps):
        sample=[daily[rng.randrange(n)] for _ in range(n)]
        total=sum(x[0] for x in sample);count=sum(x[1] for x in sample)
        base_total=sum(x[2] for x in sample);base_count=sum(x[3] for x in sample)
        means.append(total/count if count else -1.)
        deltas.append(total/count-base_total/base_count if count and base_count else -2.)
    return dict(mean_pnl_lower=sorted(means)[int(.05*reps)],
                difference_per_candidate_lower=sorted(deltas)[int(.05*reps)])


def score(reports,eligible_windows,slot_days):
    d=frozen_audit(reports)
    chosen=[];base=[]
    for r in reports:
        _,c,b=diagnose(r["signals"]);chosen+=c;base+=b
    if len(slot_days)!=DAYS or len(set(slot_days))!=DAYS:raise ValueError("INVALID_FIXED_DAYS")
    daily={day:[] for day in slot_days};bd={day:[] for day in slot_days}
    for rows,dest in ((chosen,daily),(base,bd)):
        for row in rows:
            day=datetime.fromtimestamp(row["minute"],timezone.utc).date().isoformat()
            if day not in dest:raise ValueError("SIGNAL_OUTSIDE_HORIZON")
            dest[day].append(row)
    n=len(chosen)
    if type(eligible_windows) is not int or eligible_windows<len(base):raise ValueError("INVALID_EVALUATED_COVERAGE")
    wins=sum(r["labels"]["100"]=="DIRECTIONAL_MATCH" for r in chosen)
    coverage=n/eligible_windows if eligible_windows else 0.
    sample_reasons=[]
    if summary(chosen)["binary_count"]<MIN_OUTCOMES:sample_reasons.append("INSUFFICIENT_OUTCOMES")
    if sum(bool(v) for v in daily.values())<MIN_ACTIVE_DAYS:sample_reasons.append("INSUFFICIENT_ACTIVE_DAYS")
    if len(reports)!=DAYS:sample_reasons.append("INCOMPLETE_FIXED_HORIZON")
    if any(r["labels"]["100"]=="UNVERIFIED" for r in chosen):sample_reasons.append("UNVERIFIED_OUTCOMES")
    failures=[]
    if coverage<MIN_COVERAGE:failures.append("COVERAGE_BELOW_5_PERCENT")
    if not n or wins/n<.6:failures.append("RATE_BELOW_60_PERCENT")
    lower=wilson_lower(wins,n)
    stats={}
    for payout in PAYOUTS:
        day_stats=[(sum(profit(r,payout) for r in daily[k]),len(daily[k]),
                    sum(profit(r,payout) for r in bd[k]),len(bd[k])) for k in slot_days]
        total=sum(x[0] for x in day_stats);base_total=sum(x[2] for x in day_stats)
        active=sum(x[1]>0 for x in day_stats);positive=sum(x[0]>0 for x in day_stats)
        boot=bootstrap(day_stats)
        if lower is None or lower<=1/(1+payout):failures.append(f"LOWER_BOUND_BREAK_EVEN:{payout}")
        if total<=0 or boot["mean_pnl_lower"]<=0:failures.append(f"PNL_OR_BOOTSTRAP_NOT_POSITIVE:{payout}")
        if not active or positive/active<.6:failures.append(f"POSITIVE_DAYS_BELOW_60_PERCENT:{payout}")
        stats[str(payout)]=dict(candidate_pnl=total,baseline_pnl=base_total,
                    candidate_minus_baseline_pnl=total-base_total,
                    active_days=active,positive_days=positive,bootstrap=boot,
                    by_day={k:dict(candidate_pnl=v[0],candidate_count=v[1],baseline_pnl=v[2],baseline_count=v[3])
                            for k,v in zip(slot_days,day_stats)})
    # Prospective blocks span consecutive selected signals across fixed slots;
    # existing per-session development diagnostic remains separate.
    blocks=blocks_by_unique_minute(chosen)
    complete=[b for b in blocks["blocks"] if b["complete"]]
    if len(complete)<3:sample_reasons.append("INSUFFICIENT_COMPLETE_BLOCKS")
    elif any(b["DIRECTIONAL_MATCH"]<12 for b in complete):failures.append("BLOCK_BELOW_12")
    return dict(status="INCONCLUSIVE" if sample_reasons else "FAIL" if failures else "REVIEW_REQUIRED",
                authorizes_trades=False,authorizes_learning=False,evaluation_sealed=True,
                sample_reasons=sample_reasons,performance_failures=failures,
                eligible_windows=eligible_windows,selected=n,coverage=coverage,rate=wins/n if n else None,
                wilson_one_sided_lower=lower,payout_stress=stats,development_diagnostic=d,
                chronological_blocks=blocks,
                by_asset={a:dict(candidate=summary([r for r in chosen if r["asset"]==a]),
                                 baseline=summary([r for r in base if r["asset"]==a]))
                          for a in sorted({r["asset"] for r in base})},
                limitations=["Observed direction only, hypothetical unit arithmetic, no actual payouts or fills",
                             "Plan preregistration and complete prior inventory require external review",
                             "No automatic independent acceptance or trading authorization"])


def evaluate(p,ledger):
    mapping={item["day"]:item for item in ledger}
    if len(mapping)!=len(ledger) or set(mapping)!={s["day"] for s in p["slots"]}:
        raise ValueError("INCOMPLETE_OR_DUPLICATE_SLOT_LEDGER")
    # Important: check all slots BEFORE opening any labels.
    used=set(p["prior_manifest_sha256"]);ids=set()
    for slot in p["slots"]:
        item=mapping[slot["day"]]
        session=preflight(slot,item["path"],item["sha256"],p["prior_max_timestamp_ns"],used)
        if session in ids:raise ValueError("DUPLICATE_SESSION")
        ids.add(session);used.add(item["sha256"])
    reports=[];eligible=0
    for slot in p["slots"]:
        item=mapping[slot["day"]];path=Path(item["path"])
        replay=compare(path,item["sha256"],impulso_contextual=True)
        eligible+=replay["windows"]["24"]["coverage"].get("evaluated",0)
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/"replay.json";f.write_text(json.dumps(replay),encoding="utf-8")
            reports.append(pressure(path,item["sha256"],f))
    return score(reports,eligible,[s["day"] for s in p["slots"]])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--inventory",type=Path,required=True)
    modes=p.add_mutually_exclusive_group(required=True)
    modes.add_argument("--create",metavar="UTC_START_DAY")
    modes.add_argument("--plan",type=Path)
    p.add_argument("--utc-hour",type=int,default=14)
    p.add_argument("--plan-sha");p.add_argument("--ledger",type=Path)
    a=p.parse_args();inv=a.inventory.read_bytes()
    if a.create:
        result=plan(a.create,a.utc_hour,inv)
    else:
        if not a.plan_sha or not a.ledger:p.error("plan hash and ledger required")
        raw=a.plan.read_bytes();spec=json.loads(raw);validate_plan(spec,a.plan_sha,raw,inv)
        if datetime.now(timezone.utc).timestamp()<spec["slots"][-1]["end"]:
            raise ValueError("HORIZON_NOT_ENDED")
        result=evaluate(spec,json.loads(a.ledger.read_bytes()))
    print(json.dumps(result,indent=2,allow_nan=False))

if __name__=="__main__":main()
