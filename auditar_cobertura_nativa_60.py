"""Read-only diagnostic of native 60s snapshots, not certified closes."""
import json
from pathlib import Path
from collections import defaultdict, Counter
from math import isfinite
from almacenar_intravela_v2 import verify, open_segment
from auditar_minutos_intravela_v3 import cobertura

def inventario(rows):
    grupos=defaultdict(dict)
    segundos=defaultdict(set)
    limites={}
    for r in rows:
        if r.get("channel")!="candles-generated":
            continue
        q=r["quality"]
        ns=q.get("event_ns_candidate")
        if type(ns) is not int or q.get("out_of_order") or q.get("duplicate_in_cache"):
            continue
        a=r["asset"]
        t=ns//10**9
        c=r["payload"]["candles"].get("60")
        if not isinstance(c,dict):
            continue
        start=c.get("from")
        if type(start) is not int or start%60 or c.get("to")!=start+60 or not start<=t<start+60:
            continue
        try:
            o,h,l,z=(float(v) for v in (c["open"],c["max"],c["min"],r["payload"]["value"]))
        except (KeyError,ValueError,TypeError,OverflowError):
            continue
        if not all(isfinite(v) for v in (o,h,l,z)) or not l<=min(o,z)<=max(o,z)<=h:
            continue
        lo,hi=limites.get(a,(ns,ns))
        limites[a]=(min(lo,ns),max(hi,ns))
        segundos[a].add(t)
        prev=grupos[a].get(start)
        if prev is None or ns>prev[0]:
            grupos[a][start]=(ns,dict({"from":start},end=start+60,open=o,high=h,low=l,close=z))
    out={}
    for a,g in grupos.items():
        lo,hi=limites[a]
        interior=[(ns,b) for ns,b in sorted(g.values(),key=lambda x:x[1]["from"])
                  if lo<=b["from"]*10**9 and hi>=b["end"]*10**9]
        # A snapshot in the final second is not proof of final settlement.
        final=[b for ns,b in interior if ns//10**9==b["end"]-1]
        out[a]={"nativos_interiores":len(interior),"snapshot_ultimo_segundo":cobertura(final),
                "segundos_observados":len(segundos[a]),
                "faltantes_ultimo_segundo":len(interior)-len(final)}
    return out

def main():
    for p in sorted(Path(".").glob("data_*/**/manifest.json")):
        m=json.loads(p.read_text(encoding="utf-8"))
        if not m.get("session") or "segments" not in m or m.get("capture_state")!="COMPLETE":
            continue
        try:
            m=verify(p.parent)
            if m.get("authorizes_trades") is not False or m.get("authorizes_learning") is not False:
                raise ValueError("AUTORIZACION_INESPERADA")
            def rows():
                for s in m["segments"]:
                    with open_segment(p.parent/s["file"],"rt") as f:
                        for line in f:
                            yield json.loads(line)
            print(p.parent.name,json.dumps(inventario(rows()),sort_keys=True))
        except (ValueError,OSError,KeyError,TypeError) as e:
            print(p.parent.name,"NO_VERIFICADA",str(e))
    print("FIN COBERTURA NATIVA; NO CIERRES CERTIFICADOS NI ORDENES")

if __name__=="__main__":
    main()
