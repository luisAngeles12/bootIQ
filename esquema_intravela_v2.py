"""Pure offline schema for allowlisted development V2 market messages."""
import json
import hashlib
from math import isfinite
from copy import deepcopy

VERSION=1
SIZES=(1,5,10,15,30,60)
MIN_RECEIVE_NS=1796762280*10**9

def number(v):
    return type(v) in (int,float) and isfinite(v)

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode("utf-8")

def normalize(raw,*,ids,receive_ns,monotonic_ns,session,sequence):
    if (type(receive_ns) is not int or receive_ns<MIN_RECEIVE_NS
        or type(monotonic_ns) is not int or monotonic_ns<0
        or type(sequence) is not int or sequence<1 or not isinstance(session,str) or not session):
        raise ValueError("INVALID_CAPTURE_METADATA")
    message=json.loads(raw)
    if not isinstance(message,dict):
        raise ValueError("INVALID_MESSAGE")
    name=message.get("name")
    if name not in ("candles-generated","timeSync"):
        return None
    data=message.get("msg")
    if name=="timeSync":
        if not number(data):
            raise ValueError("INVALID_TIMESYNC")
        payload={"server_time_raw":data}
        asset=None
    else:
        if not isinstance(data,dict):
            raise ValueError("INVALID_CANDLE_MESSAGE")
        asset=ids.get(str(data.get("active_id")))
        if asset is None:
            return None
        if type(data.get("at")) is not int or data["at"]<=0:
            raise ValueError("INVALID_EVENT_TIMESTAMP")
        if any(not number(data.get(k)) or data[k]<=0 for k in ("bid","ask","value")):
            raise ValueError("INVALID_QUOTE")
        candles=data.get("candles")
        if not isinstance(candles,dict):
            raise ValueError("INVALID_CANDLES")
        selected={}
        for size in SIZES:
            c=candles.get(str(size))
            if c is None:
                continue
            if not isinstance(c,dict) or type(c.get("from")) is not int:
                raise ValueError("INVALID_CANDLE_OPEN")
            # Preserve broker values, not the library's overwritten close.
            selected[str(size)]=deepcopy(c)
        if not selected:
            raise ValueError("NO_SELECTED_SIZES")
        payload={k:data[k] for k in ("active_id","at","bid","ask","value")}
        payload["candles"]=selected
    digest=hashlib.sha256(canonical(dict(channel=name,asset=asset,payload=payload))).hexdigest()
    return dict(schema=VERSION,status="DEVELOPMENT_ONLY",session=session,sequence=sequence,
                receive_ns=receive_ns,monotonic_ns=monotonic_ns,channel=name,asset=asset,
                payload=payload,event_sha256=digest)

def encode(row):
    return canonical(row)+b"\n"
