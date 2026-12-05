"""Lote exploratorio aislado de cinco activos OTC; no conecta al broker."""
import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from descargar_otcharts_exploratorio import descargar, guardar

ACTIVOS = ("EURUSD-OTC", "GBPUSD-OTC", "USDJPY-OTC", "ETHUSD-OTC", "AUDUSD-OTC")


def capturar(clave, carpeta, activos=ACTIVOS, limite=1000,
             descargar_fn=descargar, guardar_fn=guardar):
    activos = tuple(activos)
    if not activos or len(set(activos)) != len(activos) or any(a not in ACTIVOS for a in activos):
        raise ValueError("ACTIVOS_NO_PERMITIDOS_O_DUPLICADOS")
    if type(limite) is not int or not 1 <= limite <= 1000:
        raise ValueError("LIMITE_INVALIDO")
    if not clave or not clave.strip():
        raise ValueError("FALTA_OTCHARTS_API_KEY")
    resultados = []
    detener = False
    for activo in activos:
        if detener:
            resultados.append({"activo": activo, "estado": "NO_CONSULTADO"})
            continue
        try:
            filas = descargar_fn(activo, limite, clave)
            ruta = guardar_fn(filas, carpeta)
            tiempos = sorted(int(f["from"]) for f in filas)
            racha = mayor = 1
            for a, b in zip(tiempos, tiempos[1:]):
                racha = racha + 1 if b-a == 60 else 1
                mayor = max(mayor, racha)
            resultados.append({"activo": activo, "estado": "CAPTURADO",
                "archivo": Path(ruta).name, "velas": len(filas),
                "inicio": tiempos[0], "fin": tiempos[-1],
                "racha_m1_maxima": mayor,
                "cumple_minimos_estructurales": len(filas) >= 200 and mayor >= 182})
        except (ValueError, RuntimeError, OSError, KeyError, ArithmeticError) as exc:
            codigo = str(exc)
            # Solo devolver codigos conocidos, no texto de respuestas o claves.
            seguro = codigo if codigo in {"OTCHARTS_HTTP_401", "OTCHARTS_HTTP_403",
                "OTCHARTS_HTTP_429", "OTCHARTS_CONEXION_FALLIDA"} else type(exc).__name__
            resultados.append({"activo": activo, "estado": "ERROR", "codigo": seguro})
            detener = seguro in {"OTCHARTS_HTTP_401", "OTCHARTS_HTTP_403", "OTCHARTS_HTTP_429"}
    return {"modo": "CAPTURA_EXTERNA_EXPLORATORIA",
        "solicitudes_maximas": len(activos),
        "solicitudes_intentadas": sum(r["estado"] != "NO_CONSULTADO" for r in resultados),
        "lote_completo": all(r["estado"] == "CAPTURADO" for r in resultados),
        "resultados": resultados, "equivalencia_broker_certificada": False,
        "autoriza_operaciones": False, "autoriza_memoria_productiva": False}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--limite", type=int, default=1000)
    args = p.parse_args()
    clave = os.getenv("OTCHARTS_API_KEY")
    if not clave or not clave.strip():
        raise ValueError("FALTA_OTCHARTS_API_KEY")
    carpeta = Path("datos_externos_exploratorios") / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    carpeta.mkdir(parents=True, exist_ok=False)
    reporte = capturar(clave, carpeta, limite=args.limite)
    with (carpeta / "informe_lote.json").open("x", encoding="utf-8") as f:
        json.dump(reporte, f, indent=2)
    print(json.dumps(reporte, indent=2))


if __name__ == "__main__":
    main()
