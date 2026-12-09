"""Offline cumulative storage preflight; no broker or capture."""
import os
import stat
import shutil
from pathlib import Path
from plan_captura_desarrollo_v2 import Plan

def inventory(root):
    """Count every regular file, including failed attempts and metadata.
    Caller must exclude concurrent writers. Reject links and special files.
    Logical sizes, not physical allocation or filesystem reservations.
    """
    root = Path(root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("INVALID_ROOT")
    total = files = 0
    pending = [root]
    while pending:
        directory = pending.pop()
        with os.scandir(directory) as entries:
            for entry in entries:
                info = entry.stat(follow_symlinks=False)
                if (entry.is_symlink()
                        or getattr(info, "st_file_attributes", 0) & 0x400):
                    raise ValueError("LINK_IN_DATASET")
                if stat.S_ISDIR(info.st_mode):
                    pending.append(Path(entry.path))
                elif stat.S_ISREG(info.st_mode):
                    total += info.st_size
                    files += 1
                else:
                    raise ValueError("SPECIAL_FILE")
    return dict(files=files, stored_bytes=total)

def preflight(root, plan, *, usage=shutil.disk_usage):
    if not isinstance(plan, Plan):
        raise TypeError("INVALID_PLAN")
    report = inventory(root)
    free = usage(root).free
    # Reserve the worst-case logical allowance for all attempts in a block,
    # plus coordinator metadata. Not an OS-level reservation.
    required = plan.max_attempts * plan.max_session_bytes + 2*1024*1024
    if type(free) is not int or free < 0:
        raise ValueError("INVALID_FREE_SPACE")
    if report["stored_bytes"] + required > plan.max_total_bytes:
        raise RuntimeError("TOTAL_DISK_BUDGET")
    if free < plan.min_free_bytes + required:
        raise RuntimeError("FREE_DISK_RESERVE")
    return dict(report, free_bytes=free, required_bytes=required,
                authorizes_trades=False, authorizes_learning=False,
                evaluation_sealed=True)
