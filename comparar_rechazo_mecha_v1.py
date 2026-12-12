"""Comparacion retrospectiva de rechazo de zona vs mecha. Solo lectura."""
import csv
import json
from pathlib import Path
from collections import Counter, defaultdict
from estrategias_contexto_fresco import rechazo_zona
from estrategia_rechazo_mecha_v1 import rechazo_mecha
from contexto_mercado_fresco import diagnosticar_contexto

def resumen(c):
    w,l,f=(c[k] for k in ("WIN","LOSS","FLAT"))
    return dict(WIN=w,LOSS=l,FLAT=f,WR=round(100*w/(w+l),2) if w+l else None,
                PNL83=round(.83*w-l,2),PNL75=round(.75*w-l,2))

def comparar(velas):
    total=defaultdict(Counter)
    dias=defaultdict(Counter)
    for i in range(24,len(velas)):
        x,s=velas[i-24:i],velas[i]
        if any(b["from"]-a["from"]!=60 for a,b in zip(x,x[1:]+[s])):
            continue
        estado=diagnosticar_contexto(x)["estado"]
        if estado in ("SUCIO","CAOTICO"):
            continue
        for nombre,r in (("BASE",rechazo_zona(x,estado)),
                         ("MECHA",rechazo_mecha(x))):
            d=r["direccion"]
            if not d:
                continue
            delta=s["close"]-s["open"]
            resultado="FLAT" if delta==0 else "WIN" if (delta>0)==(d=="call") else "LOSS"
            total[nombre][resultado]+=1
            total[nombre+":"+d][resultado]+=1
            dias[nombre+":"+str(s["from"]//86400)][resultado]+=1
    return total,dias

def main():
    for carpeta in ("data_backtest_investigacion","data_prospectiva_desarrollo_v1"):
        archivos=sorted(Path(carpeta).glob("*.csv"))
        if not archivos:
            raise FileNotFoundError(carpeta)
        total=defaultdict(Counter)
        dias=defaultdict(Counter)
        print("\n====",carpeta,"====")
        for archivo in archivos:
            with archivo.open(encoding="utf-8-sig",newline="") as f:
                v=[{"from":int(r["from"]),"end":int(r["from"])+60,
                    "open":float(r["open"]),"close":float(r["close"]),
                    "high":float(r["max"]),"low":float(r["min"])} for r in csv.DictReader(f)]
            local,diario=comparar(v)
            for k,c in local.items():
                total[k].update(c)
            for k,c in diario.items():
                dias[k].update(c)
            print(archivo.name,json.dumps({k:resumen(local[k]) for k in ("BASE","MECHA")}))
        for k in ("BASE","MECHA","BASE:call","BASE:put","MECHA:call","MECHA:put"):
            print(k,json.dumps(resumen(total[k])))
        for k,c in sorted(dias.items()):
            print("DIA",k,json.dumps(resumen(c)))
    print("FIN: PROXY SIN BROKER; NO VALIDACION INDEPENDIENTE")

if __name__=="__main__":
    main()
