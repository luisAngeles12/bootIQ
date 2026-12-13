"""Offline diagnostic of V2 conditions, not a candidate selector."""
import csv
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median
from estrategia_rechazo_mecha_v1 import rechazo_mecha
from estrategia_rechazo_mecha_v2 import rechazo_mecha_v2
from comparar_rechazo_mecha_v2 import resumen

def condiciones(x, direccion):
    contexto,b,q=x[-22:-2],*x[-2:]
    lo=min(v["low"] for v in contexto)
    hi=max(v["high"] for v in contexto)
    m=median(v["high"]-v["low"] for v in contexto)
    call=direccion=="call"
    penetracion=lo-b["low"] if call else b["high"]-hi
    cuerpo=abs(b["close"]-b["open"])
    opuesta=b["high"]-max(b["open"],b["close"]) if call else min(b["open"],b["close"])-b["low"]
    toques=sum(v["low"]<=lo+.10*m if call else v["high"]>=hi-.10*m for v in contexto)
    recuperacion=q["close"]-lo if call else hi-q["close"]
    medio=lo+(hi-lo)*.5
    return {
        "TOQUES":toques>=2,
        "PENETRACION":penetracion>=.20*m,
        "MECHA_CUERPO":penetracion>=.75*cuerpo,
        "MECHA_OPUESTA":opuesta<=penetracion,
        "RECUPERACION":recuperacion>=(hi-lo)*.5,
        "CRUCE_MEDIO":q["close"]>medio if call else q["close"]<medio,
    }

def main():
    for carpeta in ("data_backtest_investigacion","data_prospectiva_desarrollo_v1"):
        archivos=sorted(Path(carpeta).glob("*.csv"))
        if not archivos:
            raise FileNotFoundError(carpeta)
        counts=defaultdict(Counter)
        motivos=Counter()
        discrepancias=0
        for archivo in archivos:
            with archivo.open(encoding="utf-8-sig") as f:
                v=[dict({"from":int(r["from"]),"end":int(r["from"])+60},
                        open=float(r["open"]),close=float(r["close"]),
                        high=float(r["max"]),low=float(r["min"])) for r in csv.DictReader(f)]
            for i in range(24,len(v)):
                x,s=v[i-24:i],v[i]
                if any(b["from"]-a["from"]!=60 for a,b in zip(x,x[1:]+[s])):
                    continue
                r=rechazo_mecha(x)
                d=r["direccion"]
                if not d:
                    continue
                delta=s["close"]-s["open"]
                y="FLAT" if delta==0 else "WIN" if (delta>0)==(d=="call") else "LOSS"
                flags=condiciones(x,d)
                v2=rechazo_mecha_v2(x)
                motivos[v2["razon"]]+=1
                discrepancias+=int(all(flags.values()) != bool(v2["direccion"]))
                counts["V1"][y]+=1
                for k,ok in flags.items():
                    counts[k+(":PASA" if ok else ":FALLA")][y]+=1
                if all(flags.values()):
                    counts["TODAS"][y]+=1
        print("\n====",carpeta,"====")
        for k,c in sorted(counts.items()):
            print(k,resumen(c))
        print("PRIMER_MOTIVO_V2",dict(motivos))
        print("DISCREPANCIAS",discrepancias)
        if discrepancias:
            raise AssertionError("diagnostico no reproduce V2")
    print("FIN DIAGNOSTICO OFFLINE; NO SELECCION NI OPTIMIZACION")

if __name__=="__main__":
    main()
