"""Offline sparse incremental verifier; no producer or capture authority.

Caller holds cooperative locks for the entire instance lifetime, including
initial reconstruction and every journal transition. Never trust a saved cache.
"""
from copy import deepcopy
from benchmark_reconciliacion_v2 import snapshot, require_unchanged
from manifiesto_captura_desarrollo_v2 import aggregate

class ResumableVerifier:
    def __init__(self,registry,journal,now_ns,*,window=4):
        if type(window) is not int or not 1<=window<=16:
            raise ValueError("INVALID_WINDOW")
        self.registry=registry
        self.window=window
        self.closed=False
        self.blocks=[]
        self.receipts=[]
        self.snapshots={}
        self._identity(journal,now_ns)
        if any(b["state"]=="RUNNING" for b in journal.data["blocks"]):
            raise ValueError("UNRESOLVED_RUNNING_BLOCK")
        before=snapshot(registry.root)
        self.receipts=deepcopy(registry._reconcile(journal,now_ns))
        self.blocks=deepcopy(journal.data["blocks"])
        self._inventory()
        for b in self.blocks:
            self.snapshots[b["index"]]=self._snapshot(b)
        aggregate(self.receipts,registry.plan)
        require_unchanged(before,snapshot(registry.root))

    def _identity(self,j,now_ns):
        if self.closed:
            raise RuntimeError("VERIFIER_CLOSED")
        if j.root.resolve()!=self.registry.root or j.plan!=self.registry.plan:
            raise ValueError("JOURNAL_REGISTRY_MISMATCH")
        j.plan.position(now_ns)
        j.validate(j.data)

    def _path(self,index):
        return self.registry.root/f"block_{index:04d}"

    def _snapshot(self,b):
        path=self._path(b["index"])
        if path.is_symlink():
            raise ValueError("INVALID_BLOCK_PATH")
        if b["state"]=="MISSED":
            if path.exists():
                raise ValueError("MISSED_BLOCK_HAS_FILES")
            return None
        if not path.exists():
            if b["state"]=="COMPLETE":
                raise ValueError("MISSING_COMPLETE_BLOCK")
            return None
        return snapshot(path)

    def _inventory(self,extra=None):
        allowed={self._path(b["index"]).name for b in self.blocks}
        if extra is not None:
            allowed.add(self._path(extra).name)
        for entry in self.registry.root.iterdir():
            if entry.name.startswith("block_") and entry.name not in allowed:
                raise ValueError("UNTRACKED_BLOCK")

    def _check_recent(self):
        for b in self.blocks[-self.window:]:
            require_unchanged(self.snapshots[b["index"]],self._snapshot(b))

    def advance(self,j,now_ns):
        """Accept one already persisted terminal block, provisionally."""
        try:
            self._identity(j,now_ns)
            blocks=j.data["blocks"]
            index=len(self.blocks)
            if len(blocks)!=index+1 or blocks[:index]!=self.blocks:
                raise ValueError("JOURNAL_PREFIX_MISMATCH")
            new=blocks[index]
            if new["state"] not in ("COMPLETE","FAILED","MISSED"):
                raise ValueError("TERMINAL_BLOCK_REQUIRED")
            if now_ns<j.plan.bounds(index)[0]*10**9:
                raise ValueError("FUTURE_TERMINAL_BLOCK")
            if new["state"]=="MISSED" and now_ns<j.plan.bounds(index)[1]*10**9:
                raise ValueError("BLOCK_NOT_ELAPSED")
            self._inventory(extra=index)
            self._check_recent()
            before=self._snapshot(new)
            receipts=deepcopy(self.receipts)
            if new["state"]=="COMPLETE":
                saved=new["evidence"]
                current=self.registry._verified(index,saved["supervisor"],now_ns)
                if current!=saved:
                    raise ValueError("PERSISTED_EVIDENCE_MISMATCH")
                receipts.append((index,deepcopy(current)))
            require_unchanged(before,self._snapshot(new))
            summary=aggregate(receipts,j.plan)
            self.blocks.append(deepcopy(new))
            self.snapshots[index]=before
            self.receipts=receipts
            return self._report("PROVISIONAL_SPARSE_INCREMENTAL_ONLY",summary)
        except BaseException:
            self.closed=True
            raise

    def finalize(self,j,now_ns):
        try:
            self._identity(j,now_ns)
            if j.plan.position(now_ns)[0]!="AFTER" or len(self.blocks)!=j.plan.count:
                raise ValueError("COMPLETE_EXPIRED_HORIZON_REQUIRED")
            if j.data["blocks"]!=self.blocks:
                raise ValueError("JOURNAL_PREFIX_MISMATCH")
            self._inventory()
            for b in self.blocks:
                require_unchanged(self.snapshots[b["index"]],self._snapshot(b))
            full=self.registry._reconcile(j,now_ns)
            if full!=self.receipts:
                raise ValueError("FINAL_RECEIPT_MISMATCH")
            for b in self.blocks:
                require_unchanged(self.snapshots[b["index"]],self._snapshot(b))
            self.closed=True
            return self._report("OFFLINE_SPARSE_FINAL_VERIFIED",aggregate(full,j.plan))
        except BaseException:
            self.closed=True
            raise

    def _report(self,status,summary):
        return dict(status=status,summary=summary,
                    complete_blocks=sum(b["state"]=="COMPLETE" for b in self.blocks),
                    failed_blocks=sum(b["state"]=="FAILED" for b in self.blocks),
                    missed_blocks=sum(b["state"]=="MISSED" for b in self.blocks),
                    authorizes_collection=False,authorizes_recovery=False,
                    authorizes_trades=False,authorizes_learning=False,
                    coverage_certified=False,evaluation_sealed=True)
