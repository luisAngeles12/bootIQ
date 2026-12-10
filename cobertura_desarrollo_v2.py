"""Offline provisional coverage metrics. Never authorizes capture or trading."""
import json
from collections import Counter
from pathlib import Path
from almacenar_intravela_v2 import verify, open_segment, file_digest
from manifiesto_captura_desarrollo_v2 import inspect_session
from calidad_temporal_intravela_v2 import Quality
from esquema_intravela_v2 import SIZES

ASSETS = ("AUDUSD-OTC", "EURUSD-OTC", "GBPUSD-OTC", "USDINR-OTC", "USDJPY-OTC")
REQUIRED = frozenset(["timeSync"] + [f"{a}:{s}" for a in ASSETS for s in SIZES])
NS = 10**9

def measure(rows, plan, index):
    start, end = plan.bounds(index)
    if end-start != 900 or start % 60:
        raise ValueError("COVERAGE_REQUIRES_ALIGNED_900S_BLOCK")
    raw = [set() for _ in range(15)]
    clean = [set() for _ in range(15)]
    first, last, gaps = {}, {}, {}
    quality = Quality()
    for row in rows:
        t = row["receive_ns"]
        if not plan.receipt_in_block(index, t):
            raise ValueError("RECEIPT_OUTSIDE_BLOCK")
        minute = (t-start*NS)//(60*NS)
        if row["channel"] == "timeSync":
            keys = {"timeSync"}
        elif row["channel"] == "candles-generated" and row["asset"] in ASSETS:
            keys = {f'{row["asset"]}:{s}' for s in row["payload"]["candles"]}
            if not keys or not keys <= REQUIRED:
                raise ValueError("INVALID_STREAM")
        else:
            raise ValueError("INVALID_STREAM")
        result = quality.add(row)
        raw[minute].update(keys)
        if result["status"] == "NO_DIAGNOSTIC_FLAG":
            clean[minute].update(keys)
        m = row["monotonic_ns"]
        for key in keys:
            first[key] = min(first.get(key,t),t)
            if key in last:
                gaps[key] = max(gaps.get(key,0), m-last[key][1])
            last[key] = (max(last.get(key,(t,m))[0],t),m)
    raw_count = sum(REQUIRED <= x for x in raw)
    clean_count = sum(REQUIRED <= x for x in clean)
    reasons = []
    if raw_count < 12:
        reasons.append("RAW_MINUTES_INSUFFICIENT")
    if clean_count < 10:
        reasons.append("QUALITY_MINUTES_INSUFFICIENT")
    streams = {k: dict(raw_minutes=sum(k in x for x in raw),
                       clean_minutes=sum(k in x for x in clean),
                       initial_gap_ns=first[k]-start*NS if k in first else None,
                       final_gap_ns=end*NS-last[k][0] if k in last else None,
                       max_internal_gap_ns=gaps.get(k))
               for k in sorted(REQUIRED)}
    return dict(index=index,raw_complete_minutes=raw_count,
                quality_complete_minutes=clean_count,sufficient=not reasons,
                reasons=reasons,streams=streams,
                raw_minutes=[REQUIRED <= x for x in raw],
                quality_minutes=[REQUIRED <= x for x in clean],
                diagnostic_counts=dict(quality.counts),
                diagnostic_reasons=dict(quality.reasons))

def inspect_coverage(path, plan, index):
    path=Path(path)
    evidence=inspect_session(path,plan,index)
    manifest=verify(path)
    def rows():
        for segment in manifest["segments"]:
            with open_segment(path/segment["file"],"rt") as f:
                for line in f:
                    yield json.loads(line)
    result=measure(rows(),plan,index)
    if inspect_session(path,plan,index)!=evidence:
        raise ValueError("SESSION_CHANGED")
    if sum(result["diagnostic_counts"].values())!=evidence["records"]:
        raise ValueError("COVERAGE_RECORD_MISMATCH")
    return dict(result,evidence=evidence)

def summarize(blocks, plan):
    if plan.block_seconds!=900 or plan.start%86400 or plan.end%86400:
        raise ValueError("COVERAGE_REQUIRES_FULL_UTC_DAYS")
    seen=set()
    days=Counter()
    hours=Counter()
    for block in blocks:
        index=block["index"]
        start,_=plan.bounds(index)
        if index in seen:
            raise ValueError("DUPLICATE_BLOCK")
        seen.add(index)
        if type(block["sufficient"]) is not bool:
            raise ValueError("INVALID_COVERAGE")
        if block["sufficient"]:
            days[start//86400]+=1
            hours[(start//3600)%24]+=1
    sufficient=sum(days.values())
    good_days=sum(v>=72 for v in days.values())
    planned_days=(plan.end-plan.start)//86400
    enough=sufficient*5>=plan.count*4 and good_days*5>=planned_days*4
    return dict(status="PROVISIONAL_DEVELOPMENT_COVERAGE",
                planned_blocks=plan.count,observed_blocks=len(seen),
                sufficient_blocks=sufficient,missing_blocks=plan.count-len(seen),
                sufficient_days=good_days,planned_days=planned_days,
                daily_sufficient={str(d):days[d] for d in range(plan.start//86400,plan.end//86400)},
                hourly_sufficient={str(h):hours[h] for h in range(24)},
                proposed_threshold_met=enough,coverage_certified=False,
                authorizes_collection=False,authorizes_trades=False,
                authorizes_learning=False,evaluation_sealed=True)
