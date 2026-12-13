"""Offline comparison of raw pullback detectors, not full production pipeline."""
import csv
from pathlib import Path
from collections import Counter, defaultdict
from math import isfinite
from zonas import entrada_pullback
from price_action import patron_price_action_avanzado, rechazo_real
from indicadores import volatilidad
from estrategia_pullback_ema_estructural_v1 import ema_causal, pullback_ema_estructural
from estrategia_pullback_ema_estructural_v2 import pullback_ema_v2
from estrategias_contexto_fresco import _validar
from contexto_mercado_fresco import diagnosticar_contexto
from comparar_rechazo_mecha_v3 import resumen

def evaluar(v):
    counts=defaultdict(Counter)
    oportunidades=0
    for i in range(181,len(v)):
        x,s=v[i-181:i],v[i]
        if not _validar(x+[s],182)[0]:
            continue
        if diagnosticar_contexto(x)["estado"] in ("SUCIO","CAOTICO"):
            continue
        oportunidades+=1
        o,c,h,l=([b[k] for b in x] for k in ("open","close","high","low"))
        p,_,_=patron_price_action_avanzado(o,c,h,l)
        r,_=rechazo_real(o,c,h,l)
        vol=volatilidad(h,l,14)
        e=ema_causal(c,21)
        # Original detector does not use its support/resistance arguments.
        base=[d for d in ("call","put") if vol>0 and entrada_pullback(d,c[-1],e,None,None,vol,p,r)]
        nueva=pullback_ema_estructural(x)["direccion"]
        v2=pullback_ema_v2(x)
        d2=v2["direccion"]
        for nombre,ds in (("BASE_DETECTOR",base),("ESTRUCTURAL_V1",[nueva] if nueva else []),("ESTRUCTURAL_V2",[d2] if d2 else [])):
            for d in ds:
                delta=s["close"]-s["open"]
                y="FLAT" if delta==0 else "WIN" if (delta>0)==(d=="call") else "LOSS"
                for k in (nombre,nombre+":"+d,nombre+":DIA:"+str(s["from"]//86400)):
                    counts[k][y]+=1
                if nombre=="ESTRUCTURAL_V2":
                    counts[nombre+":DURACION:"+str(v2["evidencia"]["duracion_velas"])][y]+=1
    return counts,oportunidades

def main():
    for carpeta in ("data_backtest_investigacion","data_prospectiva_desarrollo_v1"):
        archivos=sorted(Path(carpeta).glob("*.csv"))
        if not archivos:
            raise FileNotFoundError(carpeta)
        total=defaultdict(Counter)
        n=0
        print("\n====",carpeta,"====")
        for f in archivos:
            with f.open(encoding="utf-8-sig") as handle:
                v=[dict({"from":int(r["from"]),"end":int(r["from"])+60},
                        open=float(r["open"]),close=float(r["close"]),
                        high=float(r["max"]),low=float(r["min"])) for r in csv.DictReader(handle)]
            local,k=evaluar(v)
            n+=k
            for key,c in local.items():
                total[key].update(c)
            print(f.name,{key:resumen(local[key]) for key in ("BASE_DETECTOR","ESTRUCTURAL_V1","ESTRUCTURAL_V2")})
        print("OPORTUNIDADES",n)
        for key in ("BASE_DETECTOR","ESTRUCTURAL_V1","ESTRUCTURAL_V2","BASE_DETECTOR:call","BASE_DETECTOR:put","ESTRUCTURAL_V1:call","ESTRUCTURAL_V1:put","ESTRUCTURAL_V2:call","ESTRUCTURAL_V2:put"):
            print(key,resumen(total[key]))
        for key in sorted(total):
            if ":DIA:" in key or ":DURACION:" in key:
                print(key,resumen(total[key]))
    print("FIN OFFLINE: DETECTORES CRUDOS; NO PARIDAD LIVE NI VALIDACION INDEPENDIENTE")

if __name__=="__main__":
    main()
