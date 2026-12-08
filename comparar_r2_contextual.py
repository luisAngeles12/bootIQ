"""Offline TRAIN research only; not a replay of authorized trades."""
import argparse
import csv
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from auditoria_causal_m1 import preparar_registros
from auditar_geometria_m1 import load_candles
from evaluar_confirmaciones_secuenciales import COHORT, first_confirmation, label
from comparar_incremento_r2 import summarize
from motor_confirmacion import decidir_confirmacion, CONFIRMACION_USA_RIESGO_LEGACY
from motor_protocolos import _protocolo_sweep, _protocolo_pullback

INPUTS = {"modo_entrada_setup","estado_operativo_setup","requiere_ruptura_setup",
          "requiere_confirmacion_setup","riesgo_estructural_critico_setup","riesgo_protocolo"}


def context(row):
    if CONFIRMACION_USA_RIESGO_LEGACY:
        raise ValueError("LEGACY_ENABLED")
    inputs=json.loads(row["confirmacion_sombra_inputs"])
    if set(inputs)!=INPUTS or any(inputs[k] is None for k in INPUTS-{"riesgo_protocolo"}):
        raise ValueError("INCOMPLETE_CONTEXT")
    for k in ("requiere_ruptura_setup","requiere_confirmacion_setup","riesgo_estructural_critico_setup"):
        if not isinstance(inputs[k],bool):
            raise ValueError("INVALID_SETUP_BOOLEAN")
    d=decidir_confirmacion(inputs)
    for k in ("nivel","accion","razon","usa_riesgo_legacy"):
        if str(d[k])!=row["confirmacion_sombra_"+k]:
            raise ValueError("DIAGNOSTIC_MISMATCH")
    if float(row["confirmacion_sombra_indice"])!=d["indice"]:
        raise ValueError("DIAGNOSTIC_MISMATCH")
    if d["accion"] not in ("ESPERAR_2","ESPERAR_3"):
        raise ValueError("INVALID_WAIT")
    return inputs,d,int(d["accion"][-1])


def compare_window(velas,row):
    inputs,d,wait=context(row)
    family,subtype=(row[k].strip().upper() for k in ("protocolo_sugerido","subtipo_setup"))
    if (family,subtype) not in COHORT:
        raise ValueError("INVALID_COHORT")
    if row["calidad_mercado"].strip().upper() not in ("NORMAL","LIMPIO"):
        return None,None,"QUALITY_EXCLUDED",wait
    mode=str(inputs["modo_entrada_setup"]).strip().upper()
    if mode in ("NO_OPERAR","CANCELAR") or inputs["riesgo_estructural_critico_setup"]:
        return None,None,"STRUCTURAL_CANCEL",wait
    trend=(row.get("tendencia") or row.get("estado_tendencia") or "").strip().lower()
    if family=="PROTOCOLO_PULLBACK" and not trend:
        return None,None,"MISSING_TREND",wait
    if family=="PROTOCOLO_PULLBACK" and "agotada" in trend:
        return None,None,"STRUCTURAL_CANCEL",wait
    direction=row["direccion"].strip().lower()
    if direction not in ("call","put"):
        raise ValueError("INVALID_DIRECTION")
    s=dict(row)
    s.update(inputs)
    s.update(direccion=direction,subtipo_setup=subtype,
             accion_confirmacion_ia=d["accion"],nivel_confirmacion_ia=d["nivel"])
    fn=_protocolo_sweep if family=="PROTOCOLO_SWEEP" else _protocolo_pullback
    # Only candles closed by the current step plus a flat placeholder
    # for the original function's reserved outcome candle.
    original=None
    for j in range(3,3+wait):
        last=velas[j]["close"]
        placeholder={"open":last,"close":last,"max":last,"min":last}
        if "from" in velas[j]:
            placeholder["from"]=velas[j]["from"]+60
        candidate,_=fn(velas[:j+1]+[placeholder],2,dict(s))
        if candidate is not None:
            if candidate!=j:
                raise ValueError("NON_CAUSAL_CONFIRMATION")
            original=candidate
            break
    r2=first_confirmation(velas[:3+wait],direction,"R2",wait)
    return original,r2,"COMPARABLE",wait


def evaluate(rows,candles,payout=.83):
    if not 0<payout<=1:
        raise ValueError("INVALID_PAYOUT")
    rows=list(rows)
    events=preparar_registros(rows)
    index={(int(r["fecha_senal"]),r["activo"].strip().upper()):r for r in rows}
    status=Counter()
    waits=Counter()
    data=[]
    breakdown=defaultdict(list)
    for t,asset,_,immediate in events:
        row=index[t,asset]
        if tuple(row[k].strip().upper() for k in ("protocolo_sugerido","subtipo_setup")) not in COHORT:
            continue
        if row["calidad_mercado"].strip().upper() not in ("NORMAL","LIMPIO"):
            continue
        if row["cerebro_unico_decision"]!="NO_OPERAR" or row["estado_operacion"]!="CANCELADA_CEREBRO":
            raise ValueError("UNEXPECTED_SOURCE_DECISION")
        _,_,wait=context(row)
        ts=[t+60*i for i in range(-3,4)]
        raw=[candles.get((asset,x)) for x in ts]
        if any(v is None for v in raw):
            status["MISSING_WINDOW"]+=1
            continue
        velas=[dict(zip(("open","max","min","close"),v),**{"from":x}) for x,v in zip(ts,raw)]
        direction=row["direccion"].strip().lower()
        if direction not in ("call","put") or label(velas[2]["close"],velas[3]["close"],direction)!=immediate:
            raise ValueError("IMMEDIATE_LABEL_MISMATCH")
        a,b,state,wait=compare_window(velas,row)
        status[state]+=1
        waits[str(wait)]+=1
        if state=="COMPARABLE":
            day=datetime.fromtimestamp(t,timezone.utc).date().isoformat()
            entry=(a,b,direction,velas,day)
            data.append(entry)
            for key in ("wait:"+str(wait),"subtype:"+row["subtipo_setup"],"asset:"+asset):
                breakdown[key].append(entry)
    return {"research_only":True,"cohort":sum(status.values()),"status":dict(status),
            "waits":dict(waits),"comparison":summarize(data,payout),
            "breakdown":{k:summarize(v,payout) for k,v in sorted(breakdown.items())},
            "warning":"All source decisions remain NO_OPERAR. Conservative structural exclusions and reconstructed technical timing only. Not full protocol or LIVE parity. Hypothetical overlapping M1 close-to-close outcomes, no broker fills."}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--csv",required=True)
    p.add_argument("--candles",required=True)
    p.add_argument("--payout",type=float,default=.83)
    a=p.parse_args()
    with open(a.csv,encoding="utf-8-sig",newline="") as f:
        print(json.dumps(evaluate(csv.DictReader(f),load_candles(a.candles),a.payout),indent=2,allow_nan=False))


if __name__=="__main__":
    main()
