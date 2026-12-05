"""Descarga velas historicas PRACTICE para backtest; no envia ordenes."""
import argparse
import csv
import math
import os
import re
import tempfile
from pathlib import Path

from config import CANDLE_TIME, MODO_CUENTA, TIPOS_MERCADO

MINIMO_VELAS_DATASET = 200
MINIMA_RACHA_BACKTEST = 182
MAXIMO_VELAS_DESCARGA = 10000
MAXIMO_VELAS_POR_PETICION = 1000


def _numero_finito(valor, nombre):
    try:
        numero = float(valor)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("DATO_VELA_INVALIDO_" + nombre.upper()) from exc
    if not math.isfinite(numero):
        raise ValueError("DATO_VELA_NO_FINITO_" + nombre.upper())
    return numero


def preparar_velas(datos, activo, endtime, duracion=CANDLE_TIME):
    """Normaliza velas cerradas al CSV que consume backtest_bot_real.py."""
    if not isinstance(datos, (list, tuple)):
        raise ValueError("RESPUESTA_CANDLES_INVALIDA")
    if not isinstance(activo, str) or not activo.strip():
        raise ValueError("ACTIVO_INVALIDO")
    if type(endtime) is not int or endtime <= 0:
        raise ValueError("ENDTIME_INVALIDO")
    if type(duracion) is not int or duracion <= 0:
        raise ValueError("DURACION_VELA_INVALIDA")

    por_timestamp = {}
    for fila in datos:
        if not isinstance(fila, dict):
            raise ValueError("FILA_CANDLE_INVALIDA")
        try:
            timestamp_raw = float(fila["from"])
        except (KeyError, TypeError, ValueError, OverflowError) as exc:
            raise ValueError("TIMESTAMP_CANDLE_INVALIDO") from exc
        if (
            not math.isfinite(timestamp_raw)
            or not timestamp_raw.is_integer()
        ):
            raise ValueError("TIMESTAMP_CANDLE_INVALIDO")
        timestamp = int(timestamp_raw)

        # La vela actual puede estar abierta; no se usa en el backtest.
        if timestamp + duracion > endtime:
            continue

        apertura = _numero_finito(fila.get("open"), "open")
        cierre = _numero_finito(fila.get("close"), "close")
        maximo = _numero_finito(
            fila.get("max", fila.get("high")), "max"
        )
        minimo = _numero_finito(
            fila.get("min", fila.get("low")), "min"
        )
        if not (
            minimo <= min(apertura, cierre)
            <= max(apertura, cierre) <= maximo
        ):
            raise ValueError("OHLC_INCOHERENTE")

        volumen_raw = fila.get("volume", 0)
        volumen = _numero_finito(
            0 if volumen_raw in (None, "") else volumen_raw,
            "volume",
        )
        if volumen < 0:
            raise ValueError("VOLUMEN_NEGATIVO")
        if timestamp in por_timestamp:
            raise ValueError("TIMESTAMP_CANDLE_DUPLICADO")

        por_timestamp[timestamp] = {
            "tipo": "",
            "activo": activo.strip(),
            "from": timestamp,
            "open": apertura,
            "close": cierre,
            "max": maximo,
            "min": minimo,
            "volume": volumen,
        }

    return [por_timestamp[t] for t in sorted(por_timestamp)]


def longitud_maxima_racha(velas, duracion=CANDLE_TIME):
    mayor = 0
    racha = 0
    anterior = None
    for vela in velas:
        timestamp = vela["from"]
        racha = (
            racha + 1
            if anterior is not None and timestamp - anterior == duracion
            else 1
        )
        mayor = max(mayor, racha)
        anterior = timestamp
    return mayor


def descargar_velas(iq, activo, cantidad, duracion=CANDLE_TIME):
    """Descarga historial paginado tras confirmar cuenta PRACTICE."""
    if not isinstance(activo, str) or not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9._-]*", activo
    ):
        raise ValueError("ACTIVO_INVALIDO")
    if (
        type(cantidad) is not int
        or not MINIMO_VELAS_DATASET <= cantidad <= MAXIMO_VELAS_DESCARGA
    ):
        raise ValueError("CANTIDAD_FUERA_DE_RANGO")
    if type(duracion) is not int or duracion <= 0:
        raise ValueError("DURACION_VELA_INVALIDA")
    if iq.get_balance_mode() != "PRACTICE":
        raise RuntimeError("DESCARGA_REQUIERE_CUENTA_PRACTICE")
    endtime = iq.get_server_timestamp()
    if isinstance(endtime, bool):
        raise ValueError("ENDTIME_INVALIDO")
    endtime_raw = _numero_finito(endtime, "endtime")
    if endtime_raw <= 0:
        raise ValueError("ENDTIME_INVALIDO")
    endtime = math.floor(endtime_raw)
    if endtime <= 0:
        raise ValueError("ENDTIME_INVALIDO")

    velas_por_timestamp = {}
    endtime_pagina = endtime
    primera_pagina = True
    max_peticiones = (
        math.ceil(cantidad / MAXIMO_VELAS_POR_PETICION) + 2
    )

    for _ in range(max_peticiones):
        faltantes = cantidad - len(velas_por_timestamp)
        if faltantes <= 0:
            break
        cuenta = min(
            MAXIMO_VELAS_POR_PETICION,
            faltantes if primera_pagina else faltantes + 1,
        )
        datos = iq.get_candles(
            activo,
            duracion,
            cuenta,
            endtime_pagina,
        )
        if datos is None:
            raise RuntimeError("DESCARGA_CANDLES_SIN_RESPUESTA")

        pagina = preparar_velas(
            datos,
            activo,
            endtime_pagina,
            duracion,
        )
        if not primera_pagina:
            pagina = [
                vela
                for vela in pagina
                if vela["from"] < endtime_pagina
            ]
        if not pagina:
            break

        nuevas = pagina[-faltantes:]
        for vela in nuevas:
            timestamp = vela["from"]
            if timestamp in velas_por_timestamp:
                raise ValueError("TIMESTAMP_CANDLE_DUPLICADO")
            velas_por_timestamp[timestamp] = vela

        if len(velas_por_timestamp) >= cantidad:
            break

        nuevo_endtime = min(
            vela["from"]
            for vela in nuevas
        )
        if not primera_pagina and nuevo_endtime >= endtime_pagina:
            raise RuntimeError("PAGINACION_CANDLES_SIN_PROGRESO")
        endtime_pagina = nuevo_endtime
        primera_pagina = False

    if len(velas_por_timestamp) < cantidad:
        raise RuntimeError(
            "HISTORIAL_INSUFICIENTE_PARA_CANTIDAD_SOLICITADA: "
            f"solicitadas={cantidad}, "
            f"recuperadas={len(velas_por_timestamp)}"
        )

    velas = [
        velas_por_timestamp[timestamp]
        for timestamp in sorted(velas_por_timestamp)
    ]
    racha = longitud_maxima_racha(velas, duracion)
    if len(velas) < MINIMO_VELAS_DATASET or racha < MINIMA_RACHA_BACKTEST:
        raise RuntimeError(
            "HISTORIAL_INSUFICIENTE_PARA_BACKTEST: "
            f"velas_cerradas={len(velas)}, racha_maxima={racha}, "
            f"minimo_racha={MINIMA_RACHA_BACKTEST}"
        )
    return velas, endtime


def guardar_dataset(velas, carpeta, tipo):
    if not velas:
        raise ValueError("DATASET_VACIO")
    if not isinstance(tipo, str) or not tipo.strip():
        raise ValueError("TIPO_MERCADO_INVALIDO")
    activo = velas[0]["activo"]
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", activo):
        raise ValueError("ACTIVO_NO_APTO_PARA_NOMBRE_ARCHIVO")

    inicio = velas[0]["from"]
    fin = velas[-1]["from"]
    destino_dir = Path(carpeta)
    destino_dir.mkdir(parents=True, exist_ok=True)
    destino = destino_dir / f"{activo}_{inicio}_{fin}.csv"
    if destino.exists():
        raise FileExistsError("DATASET_EXISTENTE_NO_SE_SOBRESCRIBE")

    temporal = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            prefix=destino.name + ".",
            suffix=".tmp",
            dir=destino_dir,
            delete=False,
        ) as archivo:
            temporal = Path(archivo.name)
            escritor = csv.DictWriter(
                archivo,
                fieldnames=(
                    "tipo", "activo", "from", "open", "close",
                    "max", "min", "volume",
                ),
                extrasaction="raise",
            )
            escritor.writeheader()
            for vela in velas:
                fila = dict(vela)
                fila["tipo"] = tipo.strip()
                escritor.writerow(fila)
            archivo.flush()
            os.fsync(archivo.fileno())
        os.link(temporal, destino)
        return destino
    finally:
        if temporal is not None and temporal.exists():
            temporal.unlink()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--activo", default="USDINR-OTC")
    parser.add_argument("--cantidad", type=int, default=3000)
    tipo_default = TIPOS_MERCADO[0] if TIPOS_MERCADO else "turbo"
    parser.add_argument("--tipo", default=tipo_default)
    parser.add_argument(
        "--carpeta",
        default=os.getenv("BOOTIQ_DATASET_DIR", "data_backtest_actual"),
    )
    args = parser.parse_args(argv)

    if MODO_CUENTA != "PRACTICE":
        raise RuntimeError("DESCARGA_BLOQUEADA_MODO_NO_PRACTICE")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", args.activo):
        raise ValueError("ACTIVO_INVALIDO")
    if not MINIMO_VELAS_DATASET <= args.cantidad <= MAXIMO_VELAS_DESCARGA:
        raise ValueError(
            "CANTIDAD_FUERA_DE_RANGO: "
            f"{MINIMO_VELAS_DATASET}..{MAXIMO_VELAS_DESCARGA}"
        )
    if not args.tipo.strip():
        raise ValueError("TIPO_MERCADO_INVALIDO")

    import conexion
    import estado

    try:
        conexion.conectar()
        if estado.Iq is None:
            raise RuntimeError("CONEXION_IQ_NO_DISPONIBLE")
        velas, endtime = descargar_velas(
            estado.Iq,
            args.activo,
            args.cantidad,
        )
        destino = guardar_dataset(velas, args.carpeta, args.tipo)
        print(
            "CAPTURA HISTORICA PRACTICE | solo lectura |",
            "activo:", args.activo,
            "| velas cerradas:", len(velas),
            "| racha continua:", longitud_maxima_racha(velas),
            "| hasta:", endtime,
            "| archivo:", destino,
            flush=True,
        )
    finally:
        if estado.Iq is not None:
            estado.Iq.api.close(timeout=2.0)


if __name__ == "__main__":
    main()
