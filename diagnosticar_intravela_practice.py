"""Bounded PRACTICE-only availability probe; no orders or production hooks."""
import argparse
import json
import time
from collections import Counter, defaultdict
from threading import Lock
from math import isfinite
from recopilar_velas_prospectivas import ACTIVOS

SIZES=(1,5,15,60)

class Probe:
    def __init__(self,ids):
        self.ids=dict(ids)
        self.lock=Lock()
        self.counts=Counter()
        self.groups=defaultdict(lambda:dict(count=0,fields=Counter(),sizes=Counter(),at_types=Counter(),repeated=0,last=None))
        self.invalid=0

    def observe(self,raw):
        try:
            msg=json.loads(raw)
            name=msg.get("name")
            if name not in ("candle-generated","candles-generated","timeSync","commission-changed"):
                return
            data=msg.get("msg")
            with self.lock:
                self.counts[name]+=1
                if name=="timeSync":
                    self.counts["timeSync_numeric"]+=type(data) in (int,float) and isfinite(data)
                    return
                if not isinstance(data,dict):
                    self.invalid+=1
                    return
                asset=self.ids.get(str(data.get("active_id")))
                if asset is None:
                    return
                if name=="commission-changed" and data.get("instrument_type")!="turbo-option":
                    return
                g=self.groups[(asset,name)]
                g["count"]+=1
                for k in ("at","ask","bid","value","close","from","size","commission"):
                    if k in data:
                        g["fields"][k]+=1
                if "at" in data:
                    g["at_types"][type(data["at"]).__name__]+=1
                sizes=data.get("candles",{}) if name=="candles-generated" else {str(data.get("size")):None} if name=="candle-generated" else {}
                if isinstance(sizes,dict):
                    g["sizes"].update(map(str,sizes))
                sig=json.dumps(data,sort_keys=True)
                g["repeated"]+=sig==g["last"]
                g["last"]=sig
        except (ValueError,TypeError,AttributeError,OverflowError):
            with self.lock:
                self.invalid+=1

    def report(self):
        with self.lock:
            return dict(counts=dict(self.counts),invalid=self.invalid,
                groups={a:{n:{k:dict(v) if isinstance(v,Counter) else v for k,v in g.items() if k!="last"}
                           for (asset,n),g in self.groups.items() if asset==a}
                        for a in self.ids.values()})

def run(iq,seconds):
    if not 10<=seconds<=120 or iq.get_balance_mode()!="PRACTICE":
        raise RuntimeError("PRACTICE_PROBE_REQUIRED")
    codes=iq.get_all_ACTIVES_OPCODE()
    if any(a not in codes for a in ACTIVOS):
        raise RuntimeError("MISSING_ASSET_OPCODE")
    ids={str(codes[a]):a for a in ACTIVOS}
    if len(ids)!=len(ACTIVOS):
        raise RuntimeError("DUPLICATE_OPCODE")
    api=iq.api
    client=api.websocket_client
    ws=client.wss
    original=ws.on_message
    handler=client.on_message
    probe=Probe(ids)
    def observe(*args):
        # The legacy WebSocketApp dispatcher is not the message handler.
        # Call the repository handler directly, with only the payload.
        raw=args[-1]
        probe.observe(raw)
        return handler(raw)
    ws.on_message=observe
    def check_session():
        if iq.api is not api or api.websocket_client is not client or client.wss is not ws or not iq.check_connect() or iq.get_balance_mode()!="PRACTICE":
            raise RuntimeError("SESSION_LOST")
    start=time.monotonic()
    try:
        for a in ACTIVOS:
            check_session()
            for size in iq.size:
                api.real_time_candles_maxdict_table[a][size]=2
            check_session()
            api.subscribe_all_size(codes[a])
            for size in SIZES:
                check_session()
                api.subscribe(codes[a],size)
        check_session()
        iq.subscribe_commission_changed("turbo-option")
        deadline=time.monotonic()+seconds
        while time.monotonic()<deadline:
            check_session()
            time.sleep(.5)
        check_session()
        return dict(status="DEVELOPMENT_ONLY",duration_seconds=time.monotonic()-start,
                    requested_sizes=list(SIZES),**probe.report(),authorizes_trades=False,
                    authorizes_learning=False,evaluation_sealed=True,
                    limitations=["Counts of received messages, not complete ticks",
                                 "Repeated counts only consecutive identical payloads",
                                 "No latency inference or historical payout reconstruction"])
    finally:
        ws.on_message=original

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--seconds",type=int,default=60)
    args=p.parse_args()
    if not 10<=args.seconds<=120:
        raise ValueError("INVALID_DURATION")
    from config import MODO_CUENTA
    if MODO_CUENTA!="PRACTICE":
        raise RuntimeError("PRACTICE_REQUIRED")
    import conexion
    import estado
    try:
        conexion.conectar()
        print(json.dumps(run(estado.Iq,args.seconds),indent=2,allow_nan=False))
    finally:
        if estado.Iq is not None:
            estado.Iq.api.close(timeout=2.0)

if __name__=="__main__":
    main()
