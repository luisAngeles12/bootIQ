"""Offline progress journal for development capture. No broker or runner.

Caller must hold a CaptureLock around open and every transition, including
any future subprocess lifetime. A completed block is not certified coverage.
"""
import json
from dataclasses import asdict
from pathlib import Path
from almacenar_intravela_v2 import atomic_json
from plan_captura_desarrollo_v2 import Plan

class Journal:
    def __init__(self, root, plan):
        if not isinstance(plan, Plan):
            raise TypeError("INVALID_PLAN")
        self.root = Path(root)
        self.path = self.root / "progress.json"
        self.plan = plan
        self.root.mkdir(parents=True, exist_ok=True)
        if self.path.with_suffix(".tmp").exists():
            raise RuntimeError("UNRESOLVED_JOURNAL_TEMP")
        if self.path.exists():
            self.data = json.loads(self.path.read_text(encoding="utf-8"))
            self.validate(self.data)
        else:
            if any(self.root.iterdir()):
                raise RuntimeError("UNTRACKED_ROOT")
            self.data = dict(version=1, plan=asdict(plan), blocks=[],
                             authorizes_trades=False, authorizes_learning=False,
                             evaluation_sealed=True, status="DESIGN_ONLY")
            atomic_json(self.path, self.data)

    def validate(self, data):
        if (data.get("version") != 1 or data.get("plan") != asdict(self.plan)
                or data.get("authorizes_trades") is not False
                or data.get("authorizes_learning") is not False
                or data.get("evaluation_sealed") is not True
                or data.get("status") != "DESIGN_ONLY"):
            raise ValueError("JOURNAL_POLICY_MISMATCH")
        blocks = data["blocks"]
        if not isinstance(blocks, list) or len(blocks) > self.plan.count:
            raise ValueError("INVALID_BLOCKS")
        for i, block in enumerate(blocks):
            if type(block["index"]) is not int or block["index"] != i:
                raise ValueError("INVALID_BLOCK_ORDER")
            if block["bounds"] != list(self.plan.bounds(i)):
                raise ValueError("INVALID_BLOCK_BOUNDS")
            state = block["state"]
            if state not in ("RUNNING", "COMPLETE", "FAILED", "MISSED"):
                raise ValueError("INVALID_BLOCK_STATE")
            if state == "RUNNING" and i != len(blocks)-1:
                raise ValueError("UNRESOLVED_BLOCK")
            if not isinstance(block["reason"], str):
                raise ValueError("INVALID_REASON")
            if state == "COMPLETE":
                evidence = block.get("evidence")
                if not isinstance(evidence, dict):
                    raise ValueError("MISSING_EVIDENCE")
                self.validate_evidence(i, evidence)
            elif "evidence" in block:
                raise ValueError("UNEXPECTED_EVIDENCE")

    def validate_evidence(self, index, evidence):
        first, last = evidence["first_receive_ns"], evidence["last_receive_ns"]
        digest = evidence["manifest_sha256"]
        if (not self.plan.receipt_in_block(index, first)
                or not self.plan.receipt_in_block(index, last) or first > last
                or type(evidence["records"]) is not int or evidence["records"] < 1
                or not isinstance(digest, str) or len(digest) != 64
                or any(c not in "0123456789abcdef" for c in digest)):
            raise ValueError("INVALID_EVIDENCE")

    def _commit(self, blocks):
        updated = dict(self.data, blocks=blocks)
        self.validate(updated)
        atomic_json(self.path, updated)
        self.data = updated

    def _append(self, index, state, reason):
        blocks = self.data["blocks"]
        if blocks and blocks[-1]["state"] in ("RUNNING", "FAILED"):
            raise RuntimeError("STOP_UNRESOLVED_OR_FAILED")
        if type(index) is not int or index != len(blocks):
            raise ValueError("NON_SEQUENTIAL_BLOCK")
        self._commit(blocks + [dict(index=index, bounds=list(self.plan.bounds(index)),
                                   state=state, reason=reason)])

    def begin(self, index, now_ns):
        if self.plan.position(now_ns) != ("WITHIN", index):
            raise ValueError("OUTSIDE_BLOCK")
        self._append(index, "RUNNING", "STARTED")

    def miss(self, index, now_ns):
        _, end = self.plan.bounds(index)
        if type(now_ns) is not int or now_ns < end * 10**9:
            raise ValueError("BLOCK_NOT_ELAPSED")
        self._append(index, "MISSED", "ELAPSED_WITHOUT_CAPTURE")

    def _finish(self, index, state, reason, evidence=None):
        blocks = self.data["blocks"]
        if (not blocks or type(index) is not int or blocks[-1]["index"] != index
                or blocks[-1]["state"] != "RUNNING"):
            raise RuntimeError("NO_RUNNING_BLOCK")
        block = dict(blocks[-1], state=state, reason=reason)
        if evidence is not None:
            block["evidence"] = dict(evidence)
        self._commit(blocks[:-1] + [block])

    def complete(self, index, evidence):
        """Record caller-verified evidence; this journal does not read segments."""
        self.validate_evidence(index, evidence)
        self._finish(index, "COMPLETE", "CALLER_VERIFIED", evidence)

    def fail(self, index, reason):
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("INVALID_REASON")
        self._finish(index, "FAILED", reason)

    def recover(self):
        """Explicit fail-closed recovery after confirming no capture is alive."""
        blocks = self.data["blocks"]
        if blocks and blocks[-1]["state"] == "RUNNING":
            self.fail(blocks[-1]["index"], "INTERRUPTED_UNVERIFIED")
            return True
        return False
