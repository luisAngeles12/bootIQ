"""Offline policy for evaluating hypothetical supervisor transitions.
No subprocess, sleeping, broker connection, or capture activation.
"""
from limites_temporales_desarrollo_v2 import attempt_budget, elapsed_within, NS

def next_decision(plan, index, now_ns, history, *, reserve_seconds=60):
    """Evaluate completed attempt metadata; never launch a retry."""
    if not isinstance(history, (tuple, list)):
        raise ValueError("INVALID_HISTORY")
    plan.bounds(index)
    plan.position(now_ns)
    if len(history) > plan.max_attempts:
        raise ValueError("INVALID_HISTORY_LENGTH")
    previous_end = None
    for i, record in enumerate(history, 1):
        if type(record["attempt"]) is not int or record["attempt"] != i:
            raise ValueError("INVALID_ATTEMPT_ORDER")
        start, end = record["started_ns"], record["ended_ns"]
        if not elapsed_within(plan, index, start, end):
            return dict(status="STOP_OUTSIDE_BLOCK")
        if previous_end is not None and start < previous_end:
            return dict(status="STOP_OVERLAPPING_ATTEMPTS")
        if end > now_ns:
            return dict(status="STOP_CLOCK_REVERSED")
        previous_end = end
        outcome = record["outcome"]
        if outcome == "ACCEPTED":
            return dict(status="ALREADY_ACCEPTED" if i == len(history)
                        else "STOP_ATTEMPT_AFTER_ACCEPTANCE")
        if outcome != "RETRY_CONNECTION_LOST":
            return dict(status="STOP_NON_RETRYABLE")
    if len(history) >= plan.max_attempts:
        return dict(status="RETRY_LIMIT")
    if history:
        delay = min(30, 5 * 2**(len(history)-1))
        earliest = previous_end + delay * NS
        if now_ns < earliest:
            return dict(status="WAIT_OFFLINE_ONLY", earliest_ns=earliest)
    return attempt_budget(plan,index,now_ns,attempt=len(history)+1,
                          reserve_seconds=reserve_seconds)
