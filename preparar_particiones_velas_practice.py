"""Particiones cronologicas M1 aisladas; no ejecuta bot ni entrena memoria."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from auditar_datasets_fase59_practice import inspeccionar_archivo

PARTES = ("train", "validacion", "oos")
MINIMO = 200


def huella(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def preparar(origen, destino):
    origen, destino = Path(origen).resolve(), Path(destino).resolve()
    if destino == origen or origen in destino.parents or destino in origen.parents:
        raise ValueError("CARPETAS_NO_INDEPENDIENTES")
    if destino.exists():
        raise FileExistsError("DESTINO_EXISTENTE")
    series = {}
    for p in sorted(origen.glob("*.csv")):
        info = inspeccionar_archivo(p)
        if not info["carga_minima_200"]:
            raise ValueError("DATASET_INVALIDO:" + p.name)
        with p.open(encoding="utf-8-sig", newline="") as f:
            lector = csv.DictReader(f)
            campos = lector.fieldnames
            filas = list(lector)
        activo = str(filas[0].get("activo") or "").strip().upper()
        if not activo or activo in series:
            raise ValueError("ACTIVO_AUSENTE_O_REPETIDO")
        tiempos = [int(float(f["from"])) for f in filas]
        if any(t <= 0 or t % 60 for t in tiempos):
            raise ValueError("TIMESTAMP_M1_INVALIDO")
        if huella(p) != info["sha256"]:
            raise ValueError("ORIGEN_CAMBIO_DURANTE_LECTURA")
        series[activo] = (p, campos, filas, tiempos, info["sha256"])
    if not series:
        raise ValueError("SIN_DATASETS")
    inicio = max(s[3][0] for s in series.values())
    fin = min(s[3][-1] for s in series.values())
    minutos = (fin-inicio)//60 + 1
    if minutos < 1000:
        raise ValueError("INTERVALO_COMUN_INSUFICIENTE")
    corte1 = inicio + (minutos*60//100)*60
    corte2 = inicio + (minutos*80//100)*60
    plan = []
    for activo, (p, campos, filas, tiempos, sha) in series.items():
        for parte, lo, hi in zip(PARTES, (inicio,corte1,corte2), (corte1,corte2,fin+60)):
            seleccion = [(t,f) for t,f in zip(tiempos,filas) if lo <= t < hi]
            ts = [t for t,_ in seleccion]
            racha = mayor = 0
            anterior = None
            for t in ts:
                racha = racha+1 if anterior is not None and t-anterior == 60 else 1
                mayor = max(mayor,racha)
                anterior = t
            if len(ts) < MINIMO or mayor < 182:
                raise ValueError("PARTICION_INSUFICIENTE:" + activo + ":" + parte)
            plan.append((parte,p,campos,seleccion,sha,activo,mayor))
    destino.mkdir(parents=True, exist_ok=False)
    for parte in PARTES:
        (destino / parte).mkdir()
    registros = []
    for parte,p,campos,seleccion,sha,activo,mayor in plan:
        salida = destino / parte / p.name
        with salida.open("x", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=campos)
            w.writeheader()
            w.writerows(fila for _,fila in seleccion)
        registros.append({"parte":parte,"activo":activo,"archivo":salida.name,
            "sha256_origen":sha,"sha256":huella(salida),"velas":len(seleccion),
            "inicio":seleccion[0][0],"fin":seleccion[-1][0],"racha_maxima":mayor})
    informe = {"modo":"PARTICIONES_EXPERIMENTALES_SIN_ENTRENAMIENTO",
        "inicio_comun":inicio,"fin_comun":fin,"corte_validacion":corte1,"corte_oos":corte2,
        "total_original":sum(len(s[2]) for s in series.values()),
        "total_particionado":sum(r["velas"] for r in registros),
        "registros":registros,"oos_reservado":True,"autoriza_memoria_productiva":False,
        "autoriza_operaciones":False}
    with (destino/"manifiesto.json").open("x",encoding="utf-8") as f:
        json.dump(informe,f,indent=2)
    return informe


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--origen",default="data_backtest_investigacion")
    p.add_argument("--destino",default="data_backtest_particiones")
    a=p.parse_args()
    print(json.dumps(preparar(a.origen,a.destino),indent=2))
