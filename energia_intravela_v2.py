"""Temporary thread-scoped idle sleep request; never changes power plans."""
import sys
import ctypes
from contextlib import contextmanager

ES_CONTINUOUS=0x80000000
ES_SYSTEM_REQUIRED=0x00000001

def _windows_setter():
    fn=ctypes.windll.kernel32.SetThreadExecutionState
    fn.argtypes=[ctypes.c_uint32]
    fn.restype=ctypes.c_uint32
    return fn

@contextmanager
def prevent_idle_sleep(enabled=False, *, platform=None, setter=None):
    if not enabled or (sys.platform if platform is None else platform)!="win32":
        yield False
        return
    fn=_windows_setter() if setter is None else setter
    if not fn(ES_CONTINUOUS | ES_SYSTEM_REQUIRED):
        raise RuntimeError("SLEEP_PREVENTION_FAILED")
    try:
        yield True
    finally:
        if not fn(ES_CONTINUOUS):
            raise RuntimeError("SLEEP_PREVENTION_RELEASE_FAILED")
