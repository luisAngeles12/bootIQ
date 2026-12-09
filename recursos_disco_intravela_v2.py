"""Experimental disk guard. Logical byte budgets, not filesystem reservations."""
import shutil
from pathlib import Path

MIB=1024*1024
GIB=1024*MIB

class DiskLimit(RuntimeError):
    pass

class DiskBudget:
    def __init__(self,*,min_free=2*GIB,max_session=128*MIB,metadata_reserve=2*MIB,usage=None):
        if any(type(v) is not int or v<1 for v in (min_free,max_session,metadata_reserve)):
            raise ValueError("INVALID_DISK_LIMIT")
        if max_session<=metadata_reserve:
            raise ValueError("INVALID_DISK_BUDGET")
        self.min_free=min_free
        self.max_session=max_session
        self.metadata_reserve=metadata_reserve
        self.usage=usage or shutil.disk_usage

    def check(self,path,*,stored,raw,additional=0,compress=False):
        if any(type(v) is not int or v<0 for v in (stored,raw,additional)):
            raise ValueError("INVALID_DISK_ACCOUNTING")
        # Conservative scratch allowance for gzip expansion and simultaneous raw copy.
        future=raw+additional
        scratch=2*future+65536 if compress and future else 0
        required=additional+scratch+self.metadata_reserve
        projected=stored+future+scratch+self.metadata_reserve
        if projected>self.max_session:
            raise DiskLimit("SESSION_DISK_BUDGET")
        p=Path(path)
        while not p.exists():
            p=p.parent
        free=self.usage(p).free
        if free<self.min_free+required:
            raise DiskLimit("DISK_FREE_RESERVE")
        return dict(free_bytes=free,projected_bytes=projected,
                    required_extra_bytes=required)

    def policy(self):
        return dict(min_free=self.min_free,max_session=self.max_session,
                    metadata_reserve=self.metadata_reserve,
                    limitations="Logical per-session estimate; concurrent external disk use can invalidate checks")
