"""Closed-M1 proxy for the fixed MOV_COMPRESION_ALINEADA hypothesis.

Offline development only. Open-to-close OHLC proxy is NOT the receipt-time
replay, fill price, broker outcome, or an independent evaluation.
"""
import argparse
import csv
import hashlib
import io
import json
from collections import Counter
from math import isfinite
from pathlib import Path
from almacenar_intravela_v2 import verify,open_segment
from auditar_minutos_intravela_v3 import reconstruir
from contexto_mercado_fresco import diagnosticar_contexto
from estrategia_movimiento_contextual_v1 import candidates

NAME="MOV_COMPRESION_ALINEADA"
LABELS=("DIRECTIONAL_MATCH","DIRECTIONAL_MISMATCH","FLAT","UNVERIFIED")
ASSETS=("AUDUSD-OTC","EURUSD-OTC","GBPUSD-OTC","USDINR-OTC","USDJPY-OTC")

def validate_bar(b):
    t=b["from"]
    prices=[b[k] for k in ("open","high","low","close")]
    if (type(t) is not int or t<=0 or t%60 or b["end"]!=t+60
        or not all(type(v) in (int,float) and isfinite(v) and v>0 for v in prices)
        or not b["low"]<=min(b["open"],b["close"])<=max(b["open"],b["close"])<=b["high"]):
        raise ValueError("INVALID_M1_BAR")

def proxy_label(target,direction):
    if direction not in ("call","put"): raise ValueError("INVALID_DIRECTION")
    if target["close"]==target["open"]: return "FLAT"
    return "DIRECTIONAL_MATCH" if (target["close"]>target["open"])==(direction=="call") else "DIRECTIONAL_MISMATCH"

def screen(bars,asset,*,families=False,volatility=False,impulse=False, research_scope=ASSETS):
    volatility = volatility or impulse
    families = families or volatility
    if asset not in research_scope: raise ValueError("INVALID_ASSET")
    for b in bars: validate_bar(b)
    if any(a["from"]>=b["from"] for a,b in zip(bars,bars[1:])):
        raise ValueError("DUPLICATE_OR_UNSORTED_M1")
    coverage=Counter()
    signals=[]
    if families:
        from estrategias_contexto_fresco import rechazo_zona
        from estrategia_geometria_contextual_v1 import NAMES as GEO1_NAMES,candidates as geo1
        from estrategia_geometria_contextual_v2 import NAMES as GEO2_NAMES,refinements as geo2
        from estrategia_movimiento_contextual_v1 import NAMES as MOV_NAMES
        by_detector={n:[] for n in ("BASE",*GEO1_NAMES,*GEO2_NAMES,*MOV_NAMES)}
    if volatility:
        from estrategia_volatilidad_contextual_v1 import NAMES as VOL_NAMES, contrasts
        by_detector.update({n:[] for n in VOL_NAMES})
        feature_rows=[]
    if impulse:
        from estrategia_impulso_retroceso_v1 import NAMES as IMP_NAMES,candidates as impulse_candidates
        by_detector.update({n:[] for n in IMP_NAMES})
    for i in range(24,len(bars)):
        history,target=bars[i-24:i],bars[i]
        if any(a["from"]+60!=b["from"] for a,b in zip(history,history[1:]+[target])):
            coverage["gap_skipped"]+=1
            continue
        coverage["contiguous_windows"]+=1
        regime=diagnosticar_contexto(history)["estado"]
        if regime in ("SUCIO","CAOTICO"):
            coverage["blocked_regime"]+=1
            continue
        coverage["evaluated"]+=1
        movement=candidates(history,regime)
        direction=movement[NAME]
        if families:
            directions={"BASE":rechazo_zona(history,regime)["direccion"],
                        **geo1(history,regime),**geo2(history,regime),**movement}
            if volatility:
                extra,features=contrasts(history,regime)
                directions.update(extra)
                for parent,f in features.items():
                    feature_rows.append(dict(detector=parent,asset=asset,minute=target["from"],
                                             label=proxy_label(target,directions[parent]),**f))
            if impulse:
                directions.update(impulse_candidates(history,regime))
            for name,d in directions.items():
                if d:
                    by_detector[name].append(dict(asset=asset,minute=target["from"],direction=d,
                                                  regime=regime,label=proxy_label(target,d)))
        if direction:
            signals.append(dict(asset=asset,minute=target["from"],direction=direction,regime=regime,
                                label=proxy_label(target,direction)))
    result=dict(coverage=dict(coverage),signals=signals,
                counts=dict(Counter(s["label"] for s in signals)))
    if families:
        result["families"]={n:dict(counts=dict(Counter(s["label"] for s in rows)),signals=rows)
                            for n,rows in by_detector.items()}
    if volatility:
        result["context_features"]=feature_rows
    return result

def match_proxy(proxy,replay):
    def index(rows):
        keys={}
        for s in rows:
            k=(s["asset"],s["minute"])
            if k in keys: raise ValueError("DUPLICATE_SIGNAL_WINDOW")
            keys[k]=s
        return keys
    p,r=index(proxy),index(replay)
    changes=Counter()
    for k in p.keys()&r.keys():
        if p[k]["direction"]!=r[k]["direction"]:
            changes["DIRECTION_CHANGED"]+=1
        else:
            label=r[k]["labels"]["100"]
            if label not in LABELS: raise ValueError("INVALID_REPLAY_LABEL")
            changes[p[k]["label"]+"->"+label]+=1
    return dict(proxy_only=len(p.keys()-r.keys()),replay_only=len(r.keys()-p.keys()),
                shared=len(p.keys()&r.keys()),label_transitions=dict(changes))

def capture_study(path,sha,report_path):
    path=Path(path)
    raw=(path/"manifest.json").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=sha: raise ValueError("MANIFEST_HASH_MISMATCH")
    m=verify(path)
    report_raw=Path(report_path).read_bytes()
    r=json.loads(report_raw)
    if (r["session"]!=m["session"] or r["manifest_sha256"]!=sha or
        r["status"]!="DEVELOPMENT_DIRECTIONAL_STUDY_ONLY" or r["authorizes_trades"] is not False
        or r["authorizes_learning"] is not False or r["evaluation_sealed"] is not True):
        raise ValueError("UNSAFE_OR_MISMATCHED_REPLAY")
    def rows():
        for s in m["segments"]:
            with open_segment(path/s["file"],"rt") as f:
                for line in f: yield json.loads(line)
    results={a:screen(b,a) for a,b in reconstruir(rows()).items()}
    if (path/"manifest.json").read_bytes()!=raw: raise ValueError("MANIFEST_CHANGED")
    proxy=[s for a in results.values() for s in a["signals"]]
    replay=[s for s in r["windows"]["24"]["signals"] if s["detector"]==NAME]
    expected=r["windows"]["24"]["detectors"][NAME]["100"]
    actual=Counter(s["labels"]["100"] for s in replay)
    if len(replay)!=expected["candidates"] or any(actual[k]!=expected[k] for k in LABELS):
        raise ValueError("REPLAY_TOTAL_MISMATCH")
    return dict(session=m["session"],manifest_sha256=sha,
                derived_replay_sha256=hashlib.sha256(report_raw).hexdigest(),by_asset=results,
                comparison=match_proxy(proxy,replay),**seals())

def seals():
    return dict(status="DEVELOPMENT_M1_PROXY_ONLY",authorizes_trades=False,
                authorizes_learning=False,evaluation_sealed=True,
                limitations=["Open-to-close proxy; no receipt-time availability or execution proof",
                             "Reconstructed M1 and broker historical M1 are distinct sources",
                             "Development only; no independent validation"])

def csv_study(path,sha,asset,*,families=False,volatility=False,impulse=False):
    raw=Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=sha:raise ValueError("CSV_HASH_MISMATCH")
    reader=csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    required={"activo","from","open","max","min","close"}
    if reader.fieldnames is None or not required<=set(reader.fieldnames) or len(reader.fieldnames)!=len(set(reader.fieldnames)):
        raise ValueError("INVALID_CSV_HEADER")
    bars=[]
    for row in reader:
        if row["activo"]!=asset:raise ValueError("MIXED_ASSET_CSV")
        t=int(row["from"])
        bars.append(dict(**{"from":t},end=t+60,open=float(row["open"]),high=float(row["max"]),
                         low=float(row["min"]),close=float(row["close"])))
    if not bars:raise ValueError("EMPTY_CSV")
    return dict(asset=asset,csv_sha256=sha,first_minute=bars[0]["from"],
                last_minute=bars[-1]["from"],**screen(bars,asset,families=families,volatility=volatility,impulse=impulse),**seals())

def main():
    p=argparse.ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--capture",type=Path)
    mode.add_argument("--csv",type=Path)
    p.add_argument("--sha",required=True)
    p.add_argument("--replay-report",type=Path)
    p.add_argument("--asset")
    p.add_argument("--familias",action="store_true",help="All 12 frozen exploratory hypotheses and BASE; CSV only")
    p.add_argument("--volatilidad",action="store_true",help="Fixed volatility contrasts; CSV only")
    p.add_argument("--impulso",action="store_true",help="Fixed impulse/pullback comparison; CSV only")
    a=p.parse_args()
    if a.capture and a.replay_report and not a.asset and not a.familias and not a.volatilidad and not a.impulso:
        r=capture_study(a.capture,a.sha,a.replay_report)
    elif a.csv and a.asset and not a.replay_report:
        r=csv_study(a.csv,a.sha,a.asset,families=a.familias,volatility=a.volatilidad,impulse=a.impulso)
    else:p.error("capture requires replay-report; csv requires asset")
    print(json.dumps(r,indent=2,allow_nan=False))

if __name__=="__main__":main()
