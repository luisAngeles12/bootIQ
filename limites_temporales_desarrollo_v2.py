"""Offline timing calculations; no broker, runner or scheduling."""
from plan_captura_desarrollo_v2 import Plan

NS = 10**9

def attempt_budget(plan, index, now_ns, *, attempt, reserve_seconds=60):
    """Calculate a conservative proposed duration, not a deadline guarantee."""
    if not isinstance(plan, Plan):
        raise TypeError("INVALID_PLAN")
    if type(attempt) is not int or not 1 <= attempt <= plan.max_attempts:
        raise ValueError("INVALID_ATTEMPT")
    if type(reserve_seconds) is not int or reserve_seconds < 1:
        raise ValueError("INVALID_RESERVE")
    start, end = plan.bounds(index)
    position = plan.position(now_ns)
    if position != ("WITHIN", index):
        return dict(status="OUTSIDE_BLOCK", seconds=0, deadline_ns=end*NS)
    remaining = (end*NS-now_ns)//NS
    seconds = min(900, remaining-reserve_seconds)
    if seconds < 10:
        return dict(status="INSUFFICIENT_TIME", seconds=0, deadline_ns=end*NS)
    return dict(status="OFFLINE_BUDGET_ONLY", seconds=seconds,
                deadline_ns=end*NS, remaining_seconds=remaining,
                reserve_seconds=reserve_seconds, attempt=attempt)

def elapsed_within(plan, index, started_ns, ended_ns):
    """Check an observed attempt interval against half-open UTC bounds."""
    if not isinstance(plan, Plan):
        raise TypeError("INVALID_PLAN")
    if any(type(v) is not int or v < 0 for v in (started_ns, ended_ns)):
        raise ValueError("INVALID_TIMESTAMP")
    if started_ns > ended_ns:
        raise ValueError("CLOCK_REVERSED")
    return (plan.receipt_in_block(index, started_ns)
            and plan.receipt_in_block(index, ended_ns))
