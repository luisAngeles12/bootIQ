"""Guarda el modelo EURGBP de 5 minutos (entrenado solo con 2025) como arboles en JSON, sin depender de scikit-learn."""
import json
from pathlib import Path

import numpy as np

import buscar_88 as b

SALIDA = Path(__file__).resolve().parents[1] / "modelos_experimentales" / "eurgbp_5min_v1.json"


def exportar(modelo):
    arboles = []
    for (p,) in modelo._predictors:
        n = p.nodes
        arboles.append({"hoja": n["is_leaf"].astype(int).tolist(), "valor": n["value"].tolist(), "variable": n["feature_idx"].tolist(),
                        "corte": [float(x) if np.isfinite(x) else 1e300 for x in n["num_threshold"]], "falta_izq": n["missing_go_to_left"].astype(int).tolist(),
                        "izq": n["left"].tolist(), "der": n["right"].tolist()})
    return {"base": float(np.ravel(modelo._baseline_prediction)[0]), "arboles": arboles}


if __name__ == "__main__":
    t, c, o = b.cargar("EURGBP", b.VALIDA)
    y = b.resultados(t, c["EURGBP"], o, 5)
    X = b.variables(t, b.movimientos(c, "EURGBP"), c["EURGBP"])
    m = b.ajustar(X, y, b.en_entrenamiento(t))
    SALIDA.write_text(json.dumps(exportar(m)), encoding="utf8")
    np.savez(b.bi.D + "/paridad_eurgbp.npz", X=X[-20000:], p=m.predict_proba(X[-20000:])[:, 1])
    print(SALIDA.name, SALIDA.stat().st_size)
