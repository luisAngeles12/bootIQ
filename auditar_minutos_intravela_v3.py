"""Read-only coverage audit with strict 1s -> 60s reconstruction.
Observed last quotes are not certified broker closes. Never merge sessions.
"""
import json
from collections import defaultdict, Counter
from pathlib import Path
from math import isfinite
from almacenar_intravela_v2 import verify, open_segment
from contexto_mercado_fresco import consolidar_minutos

def reconstruir(rows, *, receipt_metadata=False, quote_metadata=False):
    receipt_metadata = receipt_metadata or quote_metadata
    """Coverage-only reconstruction using observed boundary updates.
    Reject conflicting seconds; never infer broker settlement or decision availability.
    """
    grupos=defaultdict(lambda: defaultdict(list))
    limites={}
    ns1=10**9
    for r in rows:
        if r.get("channel")!="candles-generated":
            continue
        q=r["quality"]
        ns=q["event_ns_candidate"]
        asset=r["asset"]
        c=r["payload"].get("candles",{}).get("1")
        if type(ns) is not int or not isinstance(c,dict):
            continue
        t=c.get("from")
        if type(t) is not int or c.get("to")!=t+1:
            continue
        # Only the observed boundary interval, not arbitrary late updates.
        if not t*ns1<=ns<(t+2)*ns1:
            continue
        lo,hi=limites.get(asset,(ns,ns))
        limites[asset]=(min(lo,ns),max(hi,ns))
        if q.get("out_of_order") or q.get("duplicate_in_cache"):
            continue
        try:
            o,h,l,z=(float(v) for v in (c["open"],c["max"],c["min"],r["payload"]["value"]))
        except (KeyError,TypeError,ValueError):
            continue
        if not all(isfinite(v) for v in (o,h,l,z)) or not l<=min(o,z)<=max(o,z)<=h:
            continue
        grupos[asset][t].append((ns,r["monotonic_ns"],o,h,l,z,r.get("sequence"),r.get("receive_ns")))
    out={}
    for asset,series in grupos.items():
        segundos={}
        receipts={}
        openings={}
        first_quotes={}
        boundary_quotes={}
        for t,updates in series.items():
            intra=[x for x in updates if x[0]<(t+1)*ns1]
            final=[x for x in updates if x[0]>=(t+1)*ns1]
            # A boundary observation is required; no forward fill.
            if not final:
                continue
            # Multiple distinct boundary observations are ambiguous.
            if len({x[2:6] for x in final})!=1:
                continue
            last=max(final,key=lambda x:(x[0],x[1],x[6] if type(x[6]) is int else -1))
            def anterior(x):
                if x[1]!=last[1]:
                    return x[1]<last[1]
                return (type(x[6]) is int and type(last[6]) is int
                        and 0<x[6]<last[6])
            if any(not anterior(x) or x[2]!=last[2] or x[3]>last[3] or x[4]<last[4] for x in intra):
                continue
            _,_,o,h,l,z,_,_=last
            segundos[t]=dict({"from":t},open=o,max=h,min=l,close=z)
            if receipt_metadata:
                def valid(x):
                    return all(type(x[i]) is int and x[i]>=0 for i in (1,6,7)) and x[6]>0
                if all(valid(x) for x in updates):
                    receipts[t]=max((x[1],x[6]) for x in updates)
                    openings[t]=min((x[1],x[6]) for x in updates)
                    if quote_metadata:
                        def quote(x):
                            return dict(value=x[5], event_ns=x[0], monotonic_ns=x[1],
                                        sequence=x[6], receive_ns=x[7])
                        first_quotes[t]=quote(min(updates,key=lambda x:(x[1],x[6])))
                        boundary_quotes[t]=quote(last)
        lo,hi=limites[asset]
        bars=consolidar_minutos(segundos)
        out[asset]=[b for b in bars if b["from"]*ns1>=lo and b["end"]*ns1<=hi]
        if receipt_metadata:
            for b in out[asset]:
                ts=range(b["from"],b["end"])
                b["receipt_ready"]=max(receipts[t] for t in ts) if all(t in receipts for t in ts) else None
                b["first_second_observed"]=openings.get(b["from"])
                if quote_metadata:
                    b["entry_observation"]=first_quotes.get(b["from"])
                    b["close_observation"]=boundary_quotes.get(b["end"]-1)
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
