"""Replay offline del pipeline operativo original de BootIQ (181 velas).

Usa sin modificarlos: seleccionar_top_datasets (TOP20 causal), analizar_activo,
Cerebro Unico, ranking V3, motor_protocolos y capacidad live, a traves de
backtest_bot_real.ejecutar_backtest. Solo observa: registra cada candidata que
llega al Cerebro para poder medir todas las etapas sobre el mismo universo.

No conecta al broker: sustituye en memoria conexion y credenciales_local por
modulos vacios. Los parametros operativos salen del config.py versionado.

Uso: replay_operativo_offline_v1.py VELAS.parquet SALIDA.pkl DESDE HASTA PASO [DESFASE]
     (DESDE/HASTA en segundos UTC; memoria via BOOTIQ_RUTA_APRENDIZAJE)
"""
import contextlib
import functools
import io
import os
import pickle
import sys
import time
import types

os.environ["BOOTIQ_BACKTEST_ESTADISTICAS_AISLADAS"] = "1"
# Brazo experimental: envia toda senal al protocolo original para comparar
# entrada inmediata y confirmada en las mismas senales. Apagado por defecto.
FORZAR_PROTOCOLO = os.getenv("BOOTIQ_REPLAY_FORZAR_PROTOCOLO") == "1"
VELAS_CONTEXTO = 181
VELAS_COLA = 12  # margen para esperas de protocolo y expiracion


class _Nulo(io.TextIOBase):
    def write(self, texto):
        return len(texto)


def aislar_broker():
    """Impide cualquier conexion: se ejecuta antes de importar el bot."""
    if "conexion" in sys.modules or "mercado" in sys.modules:
        raise RuntimeError("AISLAR_ANTES_DE_IMPORTAR_EL_BOT")

    def prohibido(*args, **kwargs):
        raise RuntimeError("BROKER_PROHIBIDO_EN_REPLAY")

    credenciales = types.ModuleType("credenciales_local")
    credenciales.EMAIL = credenciales.PASSWORD = ""
    conexion = types.ModuleType("conexion")
    conexion.conectar = conexion.reconectar_iq = prohibido
    sys.modules["credenciales_local"] = credenciales
    sys.modules["conexion"] = conexion


def cargar_ventana(ruta, desde, hasta):
    import pandas as pd

    ini = desde - VELAS_CONTEXTO * 60
    fin = hasta + VELAS_COLA * 60
    tabla = pd.read_parquet(ruta, filters=[("from", ">=", ini), ("from", "<", fin)])
    datasets = []
    for activo, grupo in tabla.groupby("activo", sort=True):
        if len(grupo) < 200:
            continue
        grupo = grupo.sort_values("from")
        tipo = str(grupo["tipo"].iloc[0])
        velas = [
            {"tipo": tipo, "activo": activo, "from": int(f), "open": o,
             "close": c, "max": mx, "min": mn, "volume": 0.0}
            for f, o, c, mx, mn in grupo[["from", "open", "close", "max", "min"]].itertuples(index=False)
        ]
        datasets.append({"tipo": tipo, "activo": activo, "velas": velas})
    return datasets


def ejecutar(ruta, desde, hasta, paso):
    aislar_broker()
    import backtest_bot_real as bt
    import estrategia
    import motor_aprendizaje_historico as mah
    from bootstrap_practice import aislar_bootstrap_backtest

    datasets = cargar_ventana(ruta, desde, hasta)
    candidatas = []
    original = estrategia.evaluar_senal_candidata

    def observar(activo, ctx, senal):
        final = original(activo, ctx, senal)
        fuente = final if isinstance(final, dict) else senal
        candidatas.append((
            activo, observar.ts, senal.get("patron"), senal.get("direccion"),
            isinstance(final, dict), fuente.get("cerebro_unico_decision"),
            fuente.get("probabilidad_v3", fuente.get("probabilidad_estimada")),
            fuente.get("muestra_probabilidad"), fuente.get("score_final"),
            fuente.get("puntaje"), fuente.get("cerebro_unico_motivos"),
        ))
        return final

    ventana_original = bt.analizar_activo_con_ventana

    def con_hora(activo, ventana, activos_bloqueables_ronda=None):
        observar.ts = ventana[-1]["from"]
        senal = ventana_original(activo, ventana, activos_bloqueables_ronda)
        if FORZAR_PROTOCOLO and isinstance(senal, dict):
            senal["cerebro_unico_decision"] = "OPERAR_CON_PROTOCOLO"
            senal["cerebro_unico_operar"] = True
        return senal

    estrategia.evaluar_senal_candidata = observar
    bt.analizar_activo_con_ventana = con_hora
    # El original relee el CSV en cada candidata. Aqui la memoria esta congelada,
    # asi que basta leerla una vez (salida identica comparada con y sin cache).
    mah.cargar_aprendizaje = functools.lru_cache(maxsize=None)(mah.cargar_aprendizaje)
    bt.PASO_RONDA = paso
    bt.reset_estado()
    try:
        with contextlib.redirect_stdout(_Nulo()), aislar_bootstrap_backtest():
            registros = bt.ejecutar_backtest(datasets) if datasets else []
    finally:
        estrategia.evaluar_senal_candidata = original
        bt.analizar_activo_con_ventana = ventana_original
    # La cola de velas solo sirve para liquidar: no aporta senales nuevas.
    candidatas = [c for c in candidatas if c[1] < hasta]
    return registros, candidatas, len(datasets)


if __name__ == "__main__":
    ruta, salida = sys.argv[1:3]
    desde, hasta, paso = map(int, sys.argv[3:6])
    t0 = time.time()
    registros, candidatas, n = ejecutar(ruta, desde, hasta, paso)
    # Escritura atomica: un corte no deja un trozo truncado que parezca completo.
    with open(salida + ".tmp", "wb") as archivo:
        pickle.dump({"registros": registros, "candidatas": candidatas,
                     "desde": desde, "hasta": hasta, "paso": paso}, archivo)
    os.replace(salida + ".tmp", salida)
    print(os.path.basename(salida), "activos", n, "registros", len(registros),
          "candidatas", len(candidatas), "seg", round(time.time() - t0, 1))
