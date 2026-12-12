"""C8 planning only. No broker, capture, journal creation or learning."""
from datetime import datetime, timezone
import argparse
import hashlib
import json
from dataclasses import asdict
from plan_captura_desarrollo_v2 import Plan

ORIGINAL_START=1796860800
ORIGINAL_END=1798588800
DAY=86400
DAYS=20

def propose(start, *, now):
    if type(start) is not int or type(now) is not int or now<0:
        raise ValueError("INVALID_CLOCK")
    if start%DAY or start<=now:
        raise ValueError("FUTURE_UTC_MIDNIGHT_REQUIRED")
    if start<=ORIGINAL_START:
        raise ValueError("ORIGINAL_HORIZON_MISSED")
    # One attempt: only the bounded single-attempt connected path is validated.
    plan=Plan(start=start,end=start+DAYS*DAY,max_attempts=1)
    criteria=dict(minimum_sufficient_blocks_per_day=72,
                  minimum_sufficient_days=16,
                  minimum_sufficient_blocks_total=1536,
                  minimum_raw_minutes=12,
                  minimum_quality_minutes=10,
                  planned_blocks_per_day=96,
                  planned_days=DAYS,
                  block_seconds=900,
                  capture_seconds=780,
                  gzip_level=6,
                  missed_and_failed_in_denominator=True)
    payload=dict(version=1,status="DESIGN_ONLY",
        original_horizon=dict(start=ORIGINAL_START,end=ORIGINAL_END,
                              status="START_MISSED_NOT_REUSED"),
        plan=asdict(plan),criteria=criteria,
        proposed_at=now,
        start_utc=datetime.fromtimestamp(start,timezone.utc).isoformat(),
        end_utc=datetime.fromtimestamp(plan.end,timezone.utc).isoformat(),
        planned_blocks=plan.count,account_mode="PRACTICE",
        authorizes_collection=False,authorizes_recovery=False,
        authorizes_trades=False,authorizes_learning=False,
        coverage_certified=False,evaluation_sealed=True,
        blockers=["Extended connected runner not implemented",
                  "Explicit horizon approval required",
                  "Coverage integration must pass tests",
                  "No fresh connected unified interruption and continuation test"])
    raw=json.dumps(payload,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    return dict(payload,proposal_sha256=hashlib.sha256(raw).hexdigest())

if __name__=="__main__":
    import time
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--start-utc",required=True,help="YYYY-MM-DD, UTC midnight")
    a=p.parse_args()
    start=int(datetime.strptime(a.start_utc,"%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp())
    print(json.dumps(propose(start,now=int(time.time())),indent=2,allow_nan=False))
