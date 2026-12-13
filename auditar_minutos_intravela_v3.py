"""Read-only coverage audit with strict 1s -> 60s reconstruction.
Observed last quotes are not certified broker closes. Never merge sessions.
"""
import json
from collections import defaultdict, Counter
from pathlib import Path
from math import isfinite
from almacenar_intravela_v2 import verify, open_segment
from contexto_mercado_fresco import consolidar_minutos

def reconstruir(rows):
    segundos=defaultdict(dict)
    limites={}
    for r in rows:
        if r.get("channel")!="candles-generated":
            continue
        q=r["quality"]
        ns=q["event_ns_candidate"]
        asset=r["asset"]
        c=r["payload"]["candles"].get("1")
        if type(ns) is not int or not isinstance(c,dict):
            continue
        t=c.get("from")
        if type(t) is not int or c.get("to")!=t+1 or ns//10**9!=t:
            continue
        lo,hi=limites.get(asset,(ns,ns))
        limites[asset]=(min(lo,ns),max(hi,ns))
        if q.get("out_of_order") or q.get("duplicate_in_cache"):
            continue
        o,h,l,z=(float(v) for v in (c["open"],c["max"],c["min"],r["payload"]["value"]))
        if not all(isfinite(v) for v in (o,h,l,z)) or not l<=min(o,z)<=max(o,z)<=h:
            continue
        prev=segundos[asset].get(t)
        if prev is not None and ns<=prev[0]:
            continue
        segundos[asset][t]=(ns,dict({"from":t},open=o,max=h,min=l,close=z))
    out={}
    for asset,series in segundos.items():
        lo,hi=limites[asset]
        # Exclude boundary minutes; require observation after each minute.
        bars=consolidar_minutos({t:v for t,(_,v) in series.items()})
        out[asset]=[b for b in bars if b["from"]*10**9>=lo and b["end"]*10**9<=hi]
    return out

def cobertura(bars):
    run=best=windows=0
    previous=None
    for b in bars:
        run=run+1 if previous is not None and b["from"]==previous+60 else 1
        best=max(best,run)
        windows+=int(run>=25)
        previous=b["from"]
    return dict(minutos=len(bars),max_contiguos=best,ventanas_24_mas_1=windows)

def auditar(path):
    m=verify(path)
    if m.get("authorizes_trades") is not False or m.get("authorizes_learning") is not False:
        raise ValueError("AUTORIZACION_INESPERADA")
    def rows():
        for s in m["segments"]:
            with open_segment(path/s["file"],"rt") as f:
                for line in f:
                    yield json.loads(line)
    return {a:cobertura(b) for a,b in reconstruir(rows()).items()}

def main():
    totals=Counter()
    for p in sorted(Path(".").glob("data_*/**/manifest.json")):
        m=json.loads(p.read_text(encoding="utf-8"))
        if not m.get("session") or "segments" not in m:
            continue
        if m.get("capture_state")!="COMPLETE":
            print(p.parent.name,"OMITIDA_NO_COMPLETA")
            continue
        try:
            r=auditar(p.parent)
        except (ValueError,OSError,KeyError,TypeError) as e:
            print(p.parent.name,"NO_VERIFICADA",str(e))
            totals["no_verificadas"]+=1
            continue
        print(p.parent.name,json.dumps(r,sort_keys=True))
        totals["verificadas"]+=1
        for c in r.values():
            totals["minutos"]+=c["minutos"]
            totals["ventanas"]+=c["ventanas_24_mas_1"]
            totals["max_contiguos"]=max(totals["max_contiguos"],c["max_contiguos"])
    print("TOTAL",dict(totals))
    print("FIN COBERTURA; NO SETTLEMENT NI ORDENES")

if __name__=="__main__":
    main()
