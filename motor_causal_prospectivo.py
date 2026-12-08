"""Offline causal replay primitives; no broker or production memory access."""
from collections import defaultdict, deque
from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class Candle:
    asset: str
    opened: int
    open: float
    close: float
    high: float
    low: float
    volume: float

    def __post_init__(self):
        if not isinstance(self.asset,str) or not self.asset or type(self.opened) is not int or self.opened<0 or self.opened%60:
            raise ValueError("INVALID_CANDLE_ID")
        values=(self.open,self.close,self.high,self.low,self.volume)
        if not all(isfinite(x) for x in values) or not 0<self.low<=min(self.open,self.close)<=max(self.open,self.close)<=self.high or self.volume<0:
            raise ValueError("INVALID_OHLCV")


@dataclass(frozen=True)
class Opportunity:
    asset: str
    signal_ts: int
    history: tuple


@dataclass(frozen=True)
class Decision:
    asset: str
    signal_ts: int
    action: str


@dataclass(frozen=True)
class Resolved:
    decision: Decision
    maturity_ts: int
    outcome: str


def replay(candles, predictor, *, start, end, warmup=30):
    """Development-only replay using close-to-close M1 labels.

    predictor receives immutable historical candles and strictly matured
    resolved decisions only. It must not read external data or retain a
    reference to the input dataset. This interface is not a security sandbox.
    One selection per minute globally. All eligible opportunities are logged;
    missing outcome candles are reported, not silently treated as losses.
    The complete evaluation window is half-open [start,end).
    """
    if type(start) is not int or type(end) is not int or start%60 or end%60 or start>=end:
        raise ValueError("INVALID_WINDOW")
    if type(warmup) is not int or warmup<1:
        raise ValueError("INVALID_WARMUP")
    batches=defaultdict(dict)
    for c in candles:
        if not isinstance(c,Candle):
            raise ValueError("INVALID_CANDLE")
        t=c.opened+60
        if t>=end:
            continue
        if c.asset in batches[t]:
            raise ValueError("DUPLICATE_CANDLE")
        batches[t][c.asset]=c
    history=defaultdict(lambda:deque(maxlen=warmup))
    pending={}
    resolved=[]
    decisions=[]
    missing=[]
    eligible=[]
    matured=[]
    for t,batch in sorted(batches.items()):
        # Results closing at t are not available to the predictor at t.
        while len(matured)<len(resolved) and resolved[len(matured)].maturity_ts<t:
            matured.append(resolved[len(matured)])
        for asset,c in sorted(batch.items()):
            h=history[asset]
            if h and h[-1].opened+60!=c.opened:
                h.clear()
            h.append(c)
        if start<=t and t+60<end:
            opportunities=tuple(Opportunity(a,t,tuple(history[a])) for a in sorted(batch)
                                if len(history[a])==warmup)
            eligible.extend((o.asset,t) for o in opportunities)
            if opportunities:
                selection=predictor(opportunities,tuple(matured))
                if selection is not None:
                    asset,action=selection
                    if asset not in {o.asset for o in opportunities} or action not in ("CALL","PUT"):
                        raise ValueError("INVALID_SELECTION")
                    d=Decision(asset,t,action)
                    decisions.append(d)
                    pending[t+60]=(d,batch[asset].close)
        # Reveal labels only after recording the decisions at this timestamp.
        if t in pending:
            d,entry=pending.pop(t)
            next_candle=batch.get(d.asset)
            if next_candle is None:
                missing.append(d)
            else:
                outcome="CALL" if next_candle.close>entry else "PUT" if next_candle.close<entry else "FLAT"
                resolved.append(Resolved(d,t,outcome))
    missing.extend(d for d,_ in pending.values())
    return {"status":"DEVELOPMENT_ONLY","decisions":tuple(decisions),
            "resolved":tuple(resolved),"missing":tuple(missing),"eligible":tuple(eligible),
            "authorizes_trades":False,"authorizes_learning":False}
