"""Permiso experimental acotado para arrancar PRACTICE sin memoria CC2.

No declara evidencia estadistica, no cambia umbrales y nunca autoriza REAL.
La conexion se verifica otra vez inmediatamente antes de enviar la orden.
"""
from contextlib import contextmanager
from contextvars import ContextVar
import json
import os
from pathlib import Path

from config import (
    MODO_CUENTA, MIN_PRIORIDAD_OPERAR, PERMITIR_BOOTSTRAP_SIN_MEMORIA,
    CONTROL_BLOQUES_20_PRACTICE,
)

REPORTES_BLOQUES_DIR = (
    Path(__file__).resolve().parent / "reportes_bloques_20_practice"
)


_BOOTSTRAP_AISLADO = ContextVar("bootiq_bootstrap_aislado", default=False)


@contextmanager
def aislar_bootstrap_backtest():
    """Veto experimental local al contexto; no consulta informes LIVE."""
    token = _BOOTSTRAP_AISLADO.set(True)
    try:
        yield
    finally:
        _BOOTSTRAP_AISLADO.reset(token)


def _hay_bloque_practice_fallido():
    """Un bloque PRACTICE fallido o ilegible desarma el bootstrap futuro."""
    try:
        reportes = sorted(REPORTES_BLOQUES_DIR.glob("bloque20_*.json"))
    except OSError as exc:
        print(
            "BOOTSTRAP BLOQUEADO | no se pudieron consultar informes PRACTICE:",
            repr(exc),
            flush=True,
        )
        return True

    for ruta in reportes:
        try:
            with ruta.open(encoding="utf-8-sig") as archivo:
                reporte = json.load(archivo)
        except (OSError, ValueError) as exc:
            print(
                "BOOTSTRAP BLOQUEADO | informe PRACTICE ilegible:",
                ruta.name,
                repr(exc),
                flush=True,
            )
            return True

        if (
            not isinstance(reporte, dict)
            or reporte.get("estado") != "BLOQUE_20_CERRADO"
            or reporte.get("objetivo_60_pct_y_neto") is not True
        ):
            print(
                "BOOTSTRAP BLOQUEADO | bloque PRACTICE previo "
                "incompleto o sin 60% y PnL positivo:",
                ruta.name,
                flush=True,
            )
            return True
    return False


def _permiso_experimental_practice():
    """Opt-in efimero solo PRACTICE: nunca cambia config ni memoria.

    Se conserva el veto por defecto del bootstrap R9. La variable
    BOOTIQ_EXPERIMENTO_BOOTSTRAP_PRACTICE=1 permite evaluar de nuevo
    exclusivamente los setups estructurales ya protegidos abajo, con
    limite de 20 aperturas PRACTICE y sin modificar el Cerebro V3.
    Un bloque fallido o inconcluso ya registrado desarma futuros bloques.
    """
    return (
        MODO_CUENTA == "PRACTICE"
        and CONTROL_BLOQUES_20_PRACTICE is True
        and os.getenv("BOOTIQ_SOLO_OBSERVACION") != "1"
        and os.getenv("BOOTIQ_EXPERIMENTO_BOOTSTRAP_PRACTICE") == "1"
        and not _hay_bloque_practice_fallido()
    )


def habilitable_sin_memoria(evidencia, decision):
    if _BOOTSTRAP_AISLADO.get():
        return False
    # R9: el bloque oficial 20/20 bootstrap terminó con neto negativo.
    # La excepción queda suspendida por defecto hasta validación externa.
    # No afecta a las decisiones V3 con fuente estadística válida.
    if _hay_bloque_practice_fallido():
        return False
    if not PERMITIR_BOOTSTRAP_SIN_MEMORIA and not _permiso_experimental_practice():
        return False
    if MODO_CUENTA != "PRACTICE" or not isinstance(evidencia, dict):
        return False
    if decision.get("decision") != "NO_OPERAR":
        return False
    if decision.get("bloquear_por_riesgo"):
        return False
    # El V3 estadistico puede devolver bloquear_por_riesgo=False aunque
    # el detector estructural haya calculado un bloqueo independiente.
    # El permiso experimental no debe saltarse ese veto ya existente.
    riesgo_compuesto = decision.get("riesgo_compuesto") or {}
    if not isinstance(riesgo_compuesto, dict):
        return False
    if riesgo_compuesto.get("bloquear_por_riesgo") is True:
        return False
    detalle = decision.get("resultado_decision_oficial") or {}
    estadistica = decision.get("resultado_decision_estadistica_sombra") or {}
    if estadistica.get("decision") != "SIN_DATOS_ESTADISTICOS":
        return False
    if "Sin fuente histórica principal utilizable" not in str(detalle.get("motivo", "")):
        return False
    if str(evidencia.get("calidad_mercado", "")).upper() not in {"NORMAL", "LIMPIO"}:
        return False
    if evidencia.get("validacion_mercado_ok") is not True:
        return False
    # Respetar el rechazo explicito del diagnostico de Price Action.
    # No imponer un veto nuevo si el diagnostico no rechazo la entrada.
    # El bootstrap no tiene estadistica que compense evidencia estructural
    # ausente. Exigir validacion explicita, no tratar None como permiso.
    if evidencia.get("validacion_accion_precio_ok") is not True:
        return False
    if evidencia.get("validacion_zona_sr_ok") is not True:
        return False
    if evidencia.get("accion_precio_requiere_pendiente") is True:
        return False
    # El detector legado puede marcar permite=True aun sin velas, con
    # OHLC invalido o en excepcion. No convertir esa ausencia en DIRECTA.
    if str(evidencia.get("accion_precio") or "").strip().upper() in {
        "", "SIN_DATOS", "RANGO_INVALIDO", "ERROR", "DIRECCION_INVALIDA",
    }:
        return False
    # Fase 5.5: en un bloque PRACTICE fallido se observaron entradas PUT
    # con soporte cercano sin ruptura, autorizadas exclusivamente por
    # bootstrap sin muestra V3. La excepcion no puede anular este riesgo
    # direccional que el detector ya identifico explicitamente.
    # No cambia el Cerebro, las estrategias ni otras autoridades.
    direccion = str(evidencia.get("direccion") or "").strip().lower()
    accion = str(evidencia.get("accion_precio") or "").strip().upper()
    if (
        (accion.startswith("PUT_") and direccion != "put")
        or (accion.startswith("CALL_") and direccion != "call")
    ):
        return False
    if (
        (direccion == "put" and accion == "PUT_SOPORTE_CERCA_SIN_RUPTURA")
        or (direccion == "call" and accion == "CALL_RESISTENCIA_CERCA_SIN_RUPTURA")
    ):
        return False
    if evidencia.get("riesgo_estructural_critico_setup"):
        return False
    if evidencia.get("requiere_confirmacion_setup"):
        return False
    if evidencia.get("requiere_ruptura_setup"):
        return False
    if str(evidencia.get("modo_entrada_setup", "")).upper() != "DIRECTA":
        return False
    try:
        prioridad = int(evidencia.get("prioridad", 0))
    except (TypeError, ValueError):
        return False
    return prioridad >= MIN_PRIORIDAD_OPERAR


def cuenta_practice_verificada(iq):
    try:
        return MODO_CUENTA == "PRACTICE" and iq is not None and iq.get_balance_mode() == "PRACTICE"
    except Exception:
        return False
