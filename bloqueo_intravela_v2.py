"""Cooperative local checkout lock. Never unlink the lock inode."""
import json
import os
import socket
import time
import uuid
from pathlib import Path
from almacenar_intravela_v2 import atomic_json

DEFAULT_LOCK=Path(__file__).resolve().parent/".intravela_v2.lock"

def acquire_byte(f):
    f.seek(0)
    if os.name=="nt":
        import msvcrt
        msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
    else:
        import fcntl
        fcntl.flock(f.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)

def release_byte(f):
    f.seek(0)
    if os.name=="nt":
        import msvcrt
        msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
    else:
        import fcntl
        fcntl.flock(f.fileno(),fcntl.LOCK_UN)

class CaptureLock:
    def __init__(self,path=DEFAULT_LOCK):
        self.path=Path(path)
        self.file=None
        self.owner=None

    def __enter__(self):
        if self.file is not None:
            raise RuntimeError("LOCK_ALREADY_HELD")
        f=self.path.open("a+b")
        try:
            acquire_byte(f)
        except OSError as exc:
            f.close()
            raise RuntimeError("CAPTURE_LOCK_UNAVAILABLE") from exc
        self.file=f
        try:
            meta=self.path.with_name(self.path.name+".owner.json")
            previous=None
            if meta.exists():
                previous=json.loads(meta.read_text(encoding="utf-8"))
                if previous.get("state") not in ("HELD","RELEASED"):
                    raise RuntimeError("UNKNOWN_LOCK_METADATA")
            self.owner=dict(state="HELD",pid=os.getpid(),host=socket.gethostname(),
                            token=uuid.uuid4().hex,created_ns=time.time_ns())
            if previous and previous["state"]=="HELD":
                event=self.path.with_name(self.path.name+".recovered."+uuid.uuid4().hex+".json")
                atomic_json(event,dict(previous=previous,recovered_ns=time.time_ns(),
                                       new_owner=self.owner,evidence="OS_LOCK_ACQUIRED"))
            atomic_json(meta,self.owner)
            return self
        except BaseException:
            self.file=None
            f.close()
            raise

    def __exit__(self,typ,value,tb):
        f=self.file
        try:
            meta=self.path.with_name(self.path.name+".owner.json")
            current=json.loads(meta.read_text(encoding="utf-8"))
            if current.get("token")!=self.owner["token"]:
                raise RuntimeError("LOCK_OWNER_CHANGED")
            atomic_json(meta,dict(self.owner,state="RELEASED",released_ns=time.time_ns()))
        finally:
            self.file=None
            try:
                release_byte(f)
            finally:
                f.close()
        return False
