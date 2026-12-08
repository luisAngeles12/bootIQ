"""Read-only PRACTICE research capture; never sends orders."""
import argparse
import csv
import hashlib
import json
import math
import re
from pathlib import Path
from datetime import datetime, timezone

from descargar_velas_backtest_practice import preparar_velas, guardar_dataset, longitud_maxima_racha

FRONTERA = 1796508900
ACTIVOS = ("AUDUSD-OTC", "EURUSD-OTC", "GBPUSD-OTC", "USDINR-OTC", "USDJPY-OTC")
CAMPOS = ("open", "close", "max", "min", "volume")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def firma(row):
    values = tuple(float(row[k]) for k in CAMPOS)
    o,c,h,l,v = values
    if not all(math.isfinite(x) for x in values) or not 0 < l <= min(o,c) <= max(o,c) <= h or v < 0:
        raise ValueError("INVALID_OHLCV")
    return values


def inventario(folder, activo):
    seen = {}
    for path in sorted(Path(folder).glob(activo+"_*.csv")):
        with path.open(encoding="utf-8-sig",newline="") as f:
            local = set()
            for row in csv.DictReader(f):
                t = int(row["from"])
                if row["activo"] != activo or t < FRONTERA or t % 60 or t in local:
                    raise ValueError("INVALID_EXISTING_CAPTURE")
                local.add(t)
                value = firma(row)
                if t in seen and seen[t] != value:
                    raise ValueError("CONFLICT_EXISTING_CAPTURE")
                seen[t] = value
            if not local:
                raise ValueError("EMPTY_EXISTING_CAPTURE")
    return seen


def recuperar(iq, activo, inicio, fin):
    if activo not in ACTIVOS or inicio < FRONTERA or inicio % 60 or fin % 60 or not inicio < fin:
        raise ValueError("INVALID_INTERVAL")
    if fin-inicio > 7*86400:
        raise ValueError("INTERVAL_OVER_SEVEN_DAYS")
    cursor = fin
    result = {}
    for _ in range(math.ceil((fin-inicio)/60/999)+3):
        if iq.get_balance_mode() != "PRACTICE":
            raise RuntimeError("PRACTICE_REQUIRED")
        raw = iq.get_candles(activo,60,1000,cursor)
        if not raw:
            raise RuntimeError("EMPTY_BROKER_RESPONSE")
        page = preparar_velas(raw,activo,cursor,60)
        if not page:
            raise RuntimeError("EMPTY_CLOSED_PAGE")
        earliest = min(r["from"] for r in page)
        if earliest >= cursor:
            raise RuntimeError("PAGINATION_STALLED")
        for row in page:
            t = row["from"]
            if t % 60 or t <= 0:
                raise ValueError("INVALID_TIMESTAMP")
            value = firma(row)
            if inicio <= t < fin:
                if t in result and firma(result[t]) != value:
                    raise ValueError("CONFLICT_BROKER_CAPTURE")
                result[t] = row
        if earliest <= inicio:
            return [result[t] for t in sorted(result)]
        cursor = earliest
    raise RuntimeError("INCOMPLETE_PAGINATION")


def recopilar(iq, folder, inicio, fin, activos=ACTIVOS):
    if iq.get_balance_mode() != "PRACTICE":
        raise RuntimeError("PRACTICE_REQUIRED")
    server = float(iq.get_server_timestamp())
    if not math.isfinite(server) or fin > int(server)//60*60:
        raise ValueError("UNCLOSED_INTERVAL")
    folder = Path(folder)
    folder.mkdir(parents=True,exist_ok=True)
    report = []
    for activo in activos:
        if activo not in ACTIVOS:
            raise ValueError("INVALID_ASSET")
        seen = inventario(folder,activo)
        rows = recuperar(iq,activo,inicio,fin)
        for row in rows:
            t = row["from"]
            if t in seen and firma(row) != seen[t]:
                raise ValueError("CONFLICT_WITH_PREVIOUS_CAPTURE")
        fresh = [r for r in rows if r["from"] not in seen]
        path = guardar_dataset(fresh,folder,"turbo") if fresh else None
        report.append({"activo":activo,"received":len(rows),"new":len(fresh),
                       "duplicates":len(rows)-len(fresh),"missing_minutes":(fin-inicio)//60-len(rows),
                       "max_run":longitud_maxima_racha(rows,60),
                       "file":path.name if path else None,"sha256":sha(path) if path else None})
    manifest = {"research_only":True,"mode":"PRACTICE","boundary":FRONTERA,
                "start":inicio,"end_exclusive":fin,"assets":report,
                "created_utc":datetime.now(timezone.utc).isoformat(),
                "authorizes_trades":False,"authorizes_learning":False}
    name = folder / ("capture_"+str(inicio)+"_"+str(fin)+"_"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")+".json")
    with name.open("x",encoding="utf-8") as f:
        json.dump(manifest,f,indent=2,allow_nan=False)
    return manifest


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--inicio",type=int,required=True)
    p.add_argument("--fin",type=int,required=True)
    p.add_argument("--carpeta",default="data_prospectiva_practice")
    a=p.parse_args()
    from config import MODO_CUENTA,CANDLE_TIME
    if MODO_CUENTA!="PRACTICE" or CANDLE_TIME!=60:
        raise RuntimeError("PRACTICE_M1_REQUIRED")
    if a.inicio<FRONTERA or a.inicio%60 or a.fin%60 or not 0<a.fin-a.inicio<=7*86400:
        raise ValueError("INVALID_INTERVAL")
    import conexion
    import estado
    try:
        conexion.conectar()
        if estado.Iq is None:
            raise RuntimeError("NO_CONNECTION")
        print(json.dumps(recopilar(estado.Iq,a.carpeta,a.inicio,a.fin),indent=2,allow_nan=False))
    finally:
        if estado.Iq is not None:
            estado.Iq.api.close(timeout=2.0)


if __name__=="__main__":
    main()
