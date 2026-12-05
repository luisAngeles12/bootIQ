"""Captura exploratoria OTCharts IQ M1, sin broker ni ordenes."""
import argparse
import csv
import hashlib
import json
import os
import re
import time
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from comparar_velas_proveedores_practice import indexar

URL = "https://otcharts.com/v1/candles"


def normalizar(payload, activo, corte):
    filas = []
    if not isinstance(payload, dict) or not isinstance(payload.get("candles"), list):
        raise ValueError("RESPUESTA_CANDLES_INVALIDA")
    for bar in payload["candles"]:
        t = bar["time"]
        if type(t) is not int or t <= 0 or t % 60:
            raise ValueError("TIMESTAMP_INVALIDO")
        if t + 60 > corte:
            continue
        filas.append({"activo": activo, "from": t, "open": bar["open"],
                      "max": bar["high"], "min": bar["low"], "close": bar["close"]})
    indexar(filas)
    return sorted(filas, key=lambda x: x["from"])


def descargar(activo, limite, clave, abrir=urlopen):
    if not re.fullmatch(r"[A-Z0-9._-]+-OTC", activo):
        raise ValueError("ACTIVO_OTC_INVALIDO")
    if type(limite) is not int or not 1 <= limite <= 1000:
        raise ValueError("LIMITE_INVALIDO")
    if not clave or not clave.strip():
        raise ValueError("FALTA_OTCHARTS_API_KEY")
    corte = int(time.time())
    req = Request(URL + "?" + urlencode({"venue": "iq", "symbol": activo,
                  "tf": 60, "limit": limite}),
                  headers={"Authorization": "Bearer " + clave,
                           "User-Agent": "BootIQ-research/1.0"})
    try:
        with abrir(req, timeout=30) as respuesta:
            cuerpo = respuesta.read(4_000_001)
            if len(cuerpo) > 4_000_000:
                raise ValueError("RESPUESTA_DEMASIADO_GRANDE")
            payload = json.loads(cuerpo, parse_float=str)
    except HTTPError as exc:
        raise RuntimeError("OTCHARTS_HTTP_" + str(exc.code)) from None
    except URLError:
        raise RuntimeError("OTCHARTS_CONEXION_FALLIDA") from None
    filas = normalizar(payload, activo, corte)
    if len(filas) > limite:
        raise ValueError("RESPUESTA_SUPERA_LIMITE")
    return filas


def guardar(filas, carpeta):
    indexar(filas)
    filas = sorted(filas, key=lambda x: int(x["from"]))
    carpeta = Path(carpeta).resolve()
    carpeta.mkdir(parents=True, exist_ok=True)
    activo = filas[0]["activo"]
    if not re.fullmatch(r"[A-Z0-9._-]+-OTC", activo) or any(f["activo"] != activo for f in filas):
        raise ValueError("ACTIVO_INVALIDO_O_MIXTO")
    destino = carpeta / f"otcharts_iq_{activo}_{filas[0]['from']}_{filas[-1]['from']}.csv"
    with destino.open("x", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["activo", "from", "open", "max", "min", "close"])
        w.writeheader()
        w.writerows(filas)
    meta = {"proveedor": "OTCharts", "venue_declarado": "iq", "temporalidad": 60,
            "velas": len(filas), "sha256": hashlib.sha256(destino.read_bytes()).hexdigest(),
            "equivalencia_broker_certificada": False, "volumen_disponible": False,
            "autoriza_operaciones": False}
    with destino.with_suffix(".json").open("x", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
    return destino


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--activo", default="EURUSD-OTC")
    p.add_argument("--limite", type=int, default=1000)
    args = p.parse_args()
    filas = descargar(args.activo, args.limite, os.getenv("OTCHARTS_API_KEY"))
    print(guardar(filas, "datos_externos_exploratorios"))
