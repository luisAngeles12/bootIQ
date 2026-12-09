"""Offline C.7 planning primitives. No broker, subprocess or capture entrypoint."""
from dataclasses import dataclass
from recursos_disco_intravela_v2 import GIB, MIB

START = 1796860800
END = 1798588800

@dataclass(frozen=True)
class Plan:
    start: int = START
    end: int = END
    block_seconds: int = 900
    max_attempts: int = 3
    max_total_bytes: int = 8 * GIB
    min_free_bytes: int = 2 * GIB
    max_session_bytes: int = 128 * MIB

    def __post_init__(self):
        values = (self.start, self.end, self.block_seconds, self.max_attempts,
                  self.max_total_bytes, self.min_free_bytes, self.max_session_bytes)
        if any(type(v) is not int or v <= 0 for v in values):
            raise ValueError("INVALID_PLAN")
        if self.end <= self.start or not 10 <= self.block_seconds <= 900:
            raise ValueError("INVALID_INTERVAL")
        if (self.end - self.start) % self.block_seconds:
            raise ValueError("PARTIAL_BLOCK")
        if not 1 <= self.max_attempts <= 3:
            raise ValueError("INVALID_ATTEMPTS")
        if self.max_total_bytes < self.max_session_bytes:
            raise ValueError("INVALID_TOTAL_BUDGET")

    @property
    def count(self):
        return (self.end - self.start) // self.block_seconds

    def bounds(self, index):
        if type(index) is not int or not 0 <= index < self.count:
            raise ValueError("INVALID_BLOCK")
        start = self.start + index * self.block_seconds
        return start, start + self.block_seconds

    def position(self, now_ns):
        """Return calendar block index; never move the fixed horizon."""
        if type(now_ns) is not int or now_ns < 0:
            raise ValueError("INVALID_CLOCK")
        if now_ns < self.start * 10**9:
            return "BEFORE", None
        if now_ns >= self.end * 10**9:
            return "AFTER", None
        return "WITHIN", (now_ns - self.start * 10**9) // (self.block_seconds * 10**9)

    def check_budget(self, stored, free):
        """Conservative logical preflight for one attempt, not a reservation."""
        if any(type(v) is not int or v < 0 for v in (stored, free)):
            raise ValueError("INVALID_ACCOUNTING")
        if stored + self.max_session_bytes > self.max_total_bytes:
            raise RuntimeError("TOTAL_DISK_BUDGET")
        if free < self.min_free_bytes + self.max_session_bytes:
            raise RuntimeError("FREE_DISK_RESERVE")

    def receipt_in_block(self, index, receive_ns):
        if type(receive_ns) is not int or receive_ns < 0:
            raise ValueError("INVALID_RECEIPT")
        start, end = self.bounds(index)
        return start * 10**9 <= receive_ns < end * 10**9
