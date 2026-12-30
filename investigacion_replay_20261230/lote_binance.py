"""Replay del bot original sobre los marcos de Binance, solo TRAIN y VALIDACION.

Trozos de 360 barras. El muestreo iguala ~145 mil ventanas por marco:
1 min usa uno de cada 5 trozos. Uso: lote_binance.py [PROCESOS]
"""
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

W = os.environ["BOOTIQ_TRABAJO"]
FINAL = pd.Timestamp("2026-09-01").timestamp()
PLAN = {60: (1, 1), 15: (4, 1), 5: (12, 1), 1: (12, 5)}  # minutos: (paso, un trozo de cada k)
TROZO = 360 * 60


def tarea(t):
    m, c, hasta, paso = t
    salida = f"{W}/datos/replay/bin_{m}m/{c}.pkl"
    if os.path.exists(salida):
        return ""
    r = subprocess.run([sys.executable, W + "/repo/replay_operativo_offline_v1.py", f"{W}/datos/binance_{m}m.parquet",
                        salida, str(c), str(hasta), str(paso)], cwd=W + "/run", capture_output=True, text=True,
                       encoding="utf8", errors="replace",
                       env=dict(os.environ, BOOTIQ_RUTA_APRENDIZAJE="SIN_MEMORIA.csv", OMP_NUM_THREADS="1", PYTHONIOENCODING="utf8"))
    return "" if r.returncode == 0 else f"{m}m {c}: {r.stderr[-300:]}"


if __name__ == "__main__":
    tareas = []
    for m, (paso, cada) in PLAN.items():
        os.makedirs(f"{W}/datos/replay/bin_{m}m", exist_ok=True)
        f = pd.read_parquet(f"{W}/datos/binance_{m}m.parquet", columns=["from", "real"])
        ini, fin = int(f["from"].min()), int(f.loc[f["real"] < FINAL, "from"].max()) + 60
        for i, c in enumerate(range(ini, fin, TROZO)):
            if i % cada == 0:
                # 24 barras de margen: ninguna senal ni salida toca FINAL
                hasta = min(c + TROZO, fin - 24 * 60)
                if hasta > c:
                    tareas.append((m, c, hasta, paso))
    t0 = time.time()
    with ThreadPoolExecutor(int(sys.argv[1]) if len(sys.argv) > 1 else 3) as ex:
        errores = [e for e in ex.map(tarea, tareas) if e]
    print("trozos", len(tareas), "errores", len(errores), "seg", round(time.time() - t0))
    print("\n".join(errores[:3]))
