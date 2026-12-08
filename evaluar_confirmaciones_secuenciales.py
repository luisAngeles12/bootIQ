"""Offline counterfactual research only. Never authorizes trades."""
import argparse
import csv
import json
from collections import defaultdict
from datetime import datetime, timezone
from auditoria_causal_m1 import preparar_registros
from auditar_geometria_m1 import load_candles
from motor_protocolos import _rechazo, _impulso, _ruptura_micro, _pullback_recuperado

MODELS = ("R0","R1","R2","R3")
COHORT = {("PROTOCOLO_SWEEP","SWEEP_RUPTURA_CONFIRMABLE"),
          ("PROTOCOLO_SWEEP","SWEEP_CON_RECHAZO_AGOTAMIENTO"),
          ("PROTOCOLO_PULLBACK","PULLBACK_GENERICO")}


def first_confirmation(velas, direction, model, wait):
    # Index 2 is the detection candle; only subsequent closed candles
    # may form the rejection and confirmation sequence.
    if model not in MODELS or wait not in (2,3) or direction not in ("call","put"):
        raise ValueError("INVALID_RULE")
    if len(velas) < 3+wait:
        raise ValueError("SHORT_WINDOW")
    rejected = False
    for j in range(3,3+wait):
        v = velas[j]
        prefix = velas[:j+1]
        rejection = _rechazo(v,direction)
        impulse = _impulso(v,direction)
        if model == "R0" and rejection and impulse:
            return j
        if rejected:
            if model == "R1" and impulse:
                return j
            if model == "R2" and _ruptura_micro(prefix,j,direction):
                return j
            if model == "R3" and _pullback_recuperado(prefix,j,direction) and impulse:
                return j
        rejected = rejected or rejection
    return None


def label(a,b,direction):
    return "WIN" if (b>a if direction=="call" else b<a) else "LOSS"


def metrics(labels,payout):
    n=len(labels)
    w=labels.count("WIN")
    return {"n":n,"wins":w,"losses":n-w,"winrate":w/n if n else None,
            "pnl_units":round(w*payout-(n-w),8)}


def evaluate(rows,candles,payout=.83):
    if not 0 < payout <= 1:
        raise ValueError("INVALID_PAYOUT")
    rows=list(rows)
    events=preparar_registros(rows)
    index={(int(r["fecha_senal"]),r["activo"].strip().upper()):r for r in rows}
    cohort=0
    missing=0
    base=[]
    results=defaultdict(list)
    for t,asset,_,original in events:
        r=index[t,asset]
        if r["calidad_mercado"].strip().upper() not in ("NORMAL","LIMPIO"):
            continue
        pair=tuple(r[k].strip().upper() for k in ("protocolo_sugerido","subtipo_setup"))
        if pair not in COHORT:
            continue
        cohort+=1
        direction=r["direccion"].strip().lower()
        if direction not in ("call","put") or original not in ("WIN","LOSS"):
            raise ValueError("INVALID_SIGNAL")
        # Common complete window for both fixed experimental waits.
        # t is detection CLOSE; source candle opens at t-60.
        timestamps=[t+60*i for i in range(-3,4)]
        raw=[candles.get((asset,ts)) for ts in timestamps]
        if any(v is None for v in raw):
            missing+=1
            continue
        velas=[dict(zip(("open","max","min","close"),v), **{"from":ts})
               for ts,v in zip(timestamps,raw)]
        immediate=label(velas[2]["close"],velas[3]["close"],direction)
        if immediate!=original:
            raise ValueError("IMMEDIATE_LABEL_MISMATCH")
        base.append(immediate)
        day=datetime.fromtimestamp(t,timezone.utc).date().isoformat()
        for wait in (2,3):
            for model in MODELS:
                j=first_confirmation(velas[:3+wait],direction,model,wait)
                if j is not None:
                    after=label(velas[j]["close"],velas[j+1]["close"],direction)
                    results[wait,model].append((immediate,after,j-2,day,asset,pair,t))
    out={}
    for wait in (2,3):
        for model in MODELS:
            data=results[wait,model]
            out[f"{model}_WAIT_{wait}"]={
                "E1":metrics([x[0] for x in data],payout),
                "E2":metrics([x[1] for x in data],payout),
                "coverage":len(data)/len(base) if base else None,
                "loss_to_win":sum(x[0]=="LOSS" and x[1]=="WIN" for x in data),
                "win_to_loss":sum(x[0]=="WIN" and x[1]=="LOSS" for x in data),
                "by_day":{d:metrics([x[1] for x in data if x[3]==d],payout)
                          for d in sorted({x[3] for x in data})},
                "by_asset":{a:metrics([x[1] for x in data if x[4]==a],payout)
                            for a in sorted({x[4] for x in data})},
                "by_subtype":{" / ".join(p):metrics([x[1] for x in data if x[5]==p],payout)
                              for p in sorted({x[5] for x in data})},
                "by_delay":{str(d):metrics([x[1] for x in data if x[2]==d],payout)
                            for d in sorted({x[2] for x in data})}}
    return {"research_only":True,"cohort":cohort,"missing_window":missing,
            "E0":metrics(base,payout),"models":out,
            "warning":"Fixed experimental waits, not actual authorization or full protocol parity. R0 is the impossible conjunction only, not the official complete protocol. E1 is retrospective selection. Close-to-close M1, overlapping signals possible, no broker execution or independent validation."}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--csv",required=True)
    p.add_argument("--candles",required=True)
    p.add_argument("--payout",type=float,default=.83)
    args=p.parse_args()
    with open(args.csv,encoding="utf-8-sig",newline="") as f:
        print(json.dumps(evaluate(csv.DictReader(f),load_candles(args.candles),args.payout),indent=2,allow_nan=False))


if __name__=="__main__":
    main()
