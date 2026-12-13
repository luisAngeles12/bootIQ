"""Compare frozen raw CHOCH baseline and structural V1 offline."""
import csv
from pathlib import Path
from collections import Counter, defaultdict
from estrategia_choch_estructural_v1 import choch_estructural, detectar_cambio_estructura_choch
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
        h,l,c,o=([b[k] for b in x] for k in ("high","low","close","open"))
        base,_=detectar_cambio_estructura_choch(h,l,c,o)
        nueva=choch_estructural(x)["direccion"]
        for nombre,d in (("BASE", {1:"call",-1:"put"}.get(base)),("ESTRUCTURAL_V1",nueva)):
            if not d:
                continue
            delta=s["close"]-s["open"]
            y="FLAT" if delta==0 else "WIN" if (delta>0)==(d=="call") else "LOSS"
            for k in (nombre,nombre+":"+d,nombre+":DIA:"+str(s["from"]//86400)):
                counts[k][y]+=1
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
            print(f.name,{key:resumen(local[key]) for key in ("BASE","ESTRUCTURAL_V1")})
        print("OPORTUNIDADES",n)
        for key in ("BASE","ESTRUCTURAL_V1","BASE:call","BASE:put","ESTRUCTURAL_V1:call","ESTRUCTURAL_V1:put"):
            print(key,resumen(total[key]))
        for key in sorted(total):
            if ":DIA:" in key:
                print(key,resumen(total[key]))
    print("FIN OFFLINE: DETECTORES CRUDOS; NO PARIDAD LIVE NI VALIDACION INDEPENDIENTE")

if __name__=="__main__":
    main()
