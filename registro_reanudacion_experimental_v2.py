"""Offline restart planning. No journal writes, capture or recovery authority."""
from copy import deepcopy
from registro_captura_desarrollo_v2 import Journal
from manifiesto_captura_desarrollo_v2 import aggregate

def restart_plan(journal, registry, now_ns):
    """Caller must hold supervisor, pilot and coordinator OS locks.

    This computes a proposal only. It never commits transitions.
    The current interval is excluded; the next eligible interval must be future.
    """
    if journal.root.resolve()!=registry.root or journal.plan!=registry.plan:
        raise ValueError("JOURNAL_REGISTRY_MISMATCH")
    journal.validate(journal.data)
    journal.plan.position(now_ns)
    receipts=registry._reconcile(journal,now_ns)
    return _plan_verified(journal,registry,now_ns,receipts)

def _plan_verified(journal,registry,now_ns,receipts):
    """Internal: caller has verified receipts under continuously held locks."""
    if journal.root.resolve()!=registry.root or journal.plan!=registry.plan:
        raise ValueError("JOURNAL_REGISTRY_MISMATCH")
    journal.validate(journal.data)
    plan=journal.plan
    position,index=plan.position(now_ns)
    verified=aggregate(receipts,plan)
    original=deepcopy(journal.data["blocks"])
    proposed=deepcopy(original)
    transitions=[]
    if proposed and proposed[-1]["state"]=="RUNNING":
        block=proposed[-1]
        _,end=plan.bounds(block["index"])
        if now_ns<end*10**9:
            raise ValueError("RUNNING_INTERVAL_NOT_ELAPSED")
        block.update(state="FAILED",reason="INTERRUPTED_UNVERIFIED")
        transitions.append(dict(index=block["index"],state="FAILED"))
    stop=0 if position=="BEFORE" else plan.count if position=="AFTER" else index
    while len(proposed)<stop:
        i=len(proposed)
        _,end=plan.bounds(i)
        if now_ns<end*10**9:
            raise ValueError("BLOCK_NOT_ELAPSED")
        path=registry.root/f"block_{i:04d}"
        if path.exists() or path.is_symlink():
            raise ValueError("UNTRACKED_BLOCK")
        proposed.append(dict(index=i,bounds=list(plan.bounds(i)),state="MISSED",
                             reason="ELAPSED_WITHOUT_CAPTURE"))
        transitions.append(dict(index=i,state="MISSED"))
    if position=="BEFORE":
        next_index=len(proposed)
    elif position=="WITHIN":
        next_index=max(len(proposed),index+1)
    else:
        next_index=plan.count
    if next_index>=plan.count:
        next_index=None
    candidate=dict(journal.data,blocks=proposed)
    journal.validate(candidate)
    if journal.data["blocks"]!=original:
        raise ValueError("JOURNAL_CHANGED")
    return dict(status="OFFLINE_RESTART_PROPOSAL_ONLY",transitions=transitions,
                proposed_blocks=proposed,next_future_index=next_index,
                next_future_start=plan.bounds(next_index)[0] if next_index is not None else None,
                horizon_position=position,verified=verified,
                authorizes_collection=False,authorizes_recovery=False,
                authorizes_trades=False,authorizes_learning=False,
                coverage_certified=False,evaluation_sealed=True)
