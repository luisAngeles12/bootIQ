"""Experimental offline verifier of completed evidence; never starts capture.

Caller must exclude concurrent writers with cooperative locks. Trust exists only
in this process. Older block modifications are detected at final audit, not
necessarily at incremental admission. No cache is persisted as authority.
"""
from copy import deepcopy
from benchmark_reconciliacion_v2 import snapshot, require_unchanged
from manifiesto_captura_desarrollo_v2 import aggregate

class IncrementalVerifier:
    def __init__(self, registry, *, window=4):
        if type(window) is not int or not 1 <= window <= 16:
            raise ValueError("INVALID_WINDOW")
        self.registry=registry
        self.window=window
        self._receipts=[]
        self._snapshots=[]
        self._failed=False
        self._sealed=False

    def _check(self, j, now_ns):
        if self._failed or self._sealed:
            raise RuntimeError("VERIFIER_CLOSED")
        if j.root.resolve()!=self.registry.root or j.plan!=self.registry.plan:
            raise ValueError("JOURNAL_REGISTRY_MISMATCH")
        self.registry.plan.position(now_ns)
        j.validate(j.data)
        blocks=j.data["blocks"]
        if len(blocks)<len(self._receipts):
            raise ValueError("JOURNAL_TRUNCATED")
        for i,(index,evidence) in enumerate(self._receipts):
            b=blocks[i]
            if b["index"]!=index or b["state"]!="COMPLETE" or b["evidence"]!=evidence:
                raise ValueError("JOURNAL_RECEIPT_MISMATCH")
        return blocks

    def _path(self,index):
        return self.registry.root/f"block_{index:04d}"

    def advance(self,j,now_ns):
        """Verify exactly the next completed block; no journal writes."""
        try:
            blocks=self._check(j,now_ns)
            index=len(self._receipts)
            if index>=len(blocks) or blocks[index]["state"]!="COMPLETE":
                raise ValueError("NEXT_COMPLETE_BLOCK_REQUIRED")
            for k,expected in self._snapshots[-self.window:]:
                require_unchanged(expected,snapshot(self._path(k)))
            path=self._path(index)
            before=snapshot(path)
            saved=blocks[index]["evidence"]
            current=self.registry._verified(index,saved["supervisor"],now_ns)
            if current!=saved:
                raise ValueError("PERSISTED_EVIDENCE_MISMATCH")
            require_unchanged(before,snapshot(path))
            receipts=self._receipts+[(index,deepcopy(current))]
            summary=aggregate(receipts,self.registry.plan)
            self._receipts=receipts
            self._snapshots.append((index,before))
            return dict(status="PROVISIONAL_INCREMENTAL_ONLY",summary=summary,
                        authorizes_collection=False,authorizes_trades=False,
                        authorizes_learning=False,coverage_certified=False,
                        evaluation_sealed=True)
        except BaseException:
            self._failed=True
            raise

    def finalize(self,j,now_ns):
        """Check every historical byte snapshot and independently reconcile all."""
        try:
            blocks=self._check(j,now_ns)
            if (self.registry.plan.position(now_ns)[0]!="AFTER"
                    or len(blocks)!=self.registry.plan.count
                    or len(self._receipts)!=len(blocks)):
                raise ValueError("COMPLETE_EXPIRED_HORIZON_REQUIRED")
            for index,expected in self._snapshots:
                require_unchanged(expected,snapshot(self._path(index)))
            full=self.registry._reconcile(j,now_ns)
            if full!=self._receipts:
                raise ValueError("FINAL_RECEIPT_MISMATCH")
            for index,expected in self._snapshots:
                require_unchanged(expected,snapshot(self._path(index)))
            self._sealed=True
            return dict(status="EXPERIMENTAL_FINAL_VERIFIED",summary=aggregate(full,self.registry.plan),
                        authorizes_collection=False,authorizes_trades=False,
                        authorizes_learning=False,coverage_certified=False,
                        evaluation_sealed=True)
        except BaseException:
            self._failed=True
            raise
