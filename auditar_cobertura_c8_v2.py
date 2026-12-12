"""Read-only final coverage audit. No capture, orders or learning."""
import hashlib
from pathlib import Path
from bloqueo_intravela_v2 import CaptureLock, DEFAULT_LOCK
from coordinador_c8_offline_v2 import validate_proposal
from registro_captura_desarrollo_v2 import Journal
from integrar_evidencia_desarrollo_v2 import EvidenceRegistry
from recursos_captura_desarrollo_v2 import inventory
from benchmark_reconciliacion_v2 import snapshot, require_unchanged
from cobertura_desarrollo_v2 import inspect_coverage, summarize
from manifiesto_captura_desarrollo_v2 import aggregate
import json

def audit_c8(root,proposal,*,now_ns,expected_progress_sha256,lock_path=DEFAULT_LOCK):
    plan=validate_proposal(proposal)
    if plan.position(now_ns)[0]!="AFTER":
        raise ValueError("C8_HORIZON_NOT_ELAPSED")
    reg=EvidenceRegistry(root,plan)
    lock_path=Path(lock_path)
    with CaptureLock(lock_path.with_name(".intravela_v2.supervisor.lock")), CaptureLock(reg.lock), CaptureLock(lock_path):
        path=reg.root/"progress.json"
        pp=reg.root/"c8_proposal.json"
        if any(not p.is_file() or p.is_symlink() for p in (path,pp)):
            raise ValueError("C8_EXISTING_DATASET_REQUIRED")
        raw=path.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=expected_progress_sha256:
            raise ValueError("PROGRESS_DIGEST_MISMATCH")
        if json.loads(pp.read_text(encoding="utf-8"))!=proposal:
            raise ValueError("C8_PERSISTED_PROPOSAL_MISMATCH")
        before=snapshot(reg.root)
        j=Journal(reg.root,plan)
        if j.data.get("c8_proposal_sha256")!=proposal["proposal_sha256"]:
            raise ValueError("C8_JOURNAL_BINDING_MISMATCH")
        blocks=j.data["blocks"]
        if len(blocks)!=plan.count or any(b["state"]=="RUNNING" for b in blocks):
            raise ValueError("C8_TERMINAL_JOURNAL_REQUIRED")
        if inventory(reg.root)["stored_bytes"]>plan.max_total_bytes:
            raise ValueError("TOTAL_DISK_BUDGET")
        allowed={f'block_{b["index"]:04d}' for b in blocks if b["state"]!="MISSED"}
        for entry in reg.root.iterdir():
            if entry.name.startswith("block_") and entry.name not in allowed:
                raise ValueError("UNTRACKED_BLOCK")
        verified=reg._reconcile(j,now_ns)
        summary=aggregate(verified,plan)
        results=[]
        for i,e in verified:
            base=reg.root/f"block_{i:04d}"/e["supervisor"]
            paths=list(base.glob("attempt_*/"+e["session"]))
            if len(paths)!=1 or not paths[0].is_dir():
                raise ValueError("COVERAGE_SESSION_COUNT")
            r=inspect_coverage(paths[0],plan,i)
            if r["index"]!=i or any(e.get(k)!=v for k,v in r["evidence"].items()):
                raise ValueError("COVERAGE_EVIDENCE_MISMATCH")
            results.append(r)
        coverage=summarize(results,plan)
        require_unchanged(before,snapshot(reg.root))
        if path.read_bytes()!=raw:
            raise ValueError("JOURNAL_CHANGED")
        return dict(status="C8_OFFLINE_COVERAGE_ONLY",summary=summary,coverage=coverage,
                    complete_blocks=sum(b["state"]=="COMPLETE" for b in blocks),
                    failed_blocks=sum(b["state"]=="FAILED" for b in blocks),
                    missed_blocks=sum(b["state"]=="MISSED" for b in blocks),
                    proposal_sha256=proposal["proposal_sha256"],
                    progress_sha256=expected_progress_sha256,evidence_unchanged=True,
                    blocks=results,coverage_certified=False,authorizes_collection=False,
                    authorizes_recovery=False,authorizes_trades=False,
                    authorizes_learning=False,evaluation_sealed=True)
