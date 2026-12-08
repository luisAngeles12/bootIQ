"""Offline development snapshot. Future evaluation is deliberately not exported."""
import argparse
import csv
import hashlib
import io
import json
import tempfile
from pathlib import Path
from descargar_velas_backtest_practice import guardar_dataset, longitud_maxima_racha
from recopilar_velas_prospectivas import FRONTERA, ACTIVOS, firma

CORTE_DESARROLLO = 1796762280
LOTE_INICIAL = "capture_1796508900_1796762280_20261208T204007446804"
HASHES_INICIALES = {
    "AUDUSD-OTC": "cab7b23df4aceb8a2a17d77eb173bf322946d7eabea662acf3659eabf6c3ca29",
    "EURUSD-OTC": "fcd57face62fea69c2dc48104c9c0aa9de1c0468d9447a7bce2f21f4e74ce358",
    "GBPUSD-OTC": "e1a5af266a0cfca7a6ddc221ce4e6d74a70887ce3a4e1e7ef2fdb60111746b9e",
    "USDINR-OTC": "e6a4dfb210d92b7e1b4f52312afb64d05e47e9c735b1ad3a65cb52e451bbc27f",
    "USDJPY-OTC": "2872004e369e92d0868d2e7afaba40c317b13173baf47b8ca449f253c7424a59",
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def leer_lote(batch, hashes):
    raw = (batch/"manifest.json").read_bytes()
    m = json.loads(raw)
    if (m.get("mode") != "PRACTICE" or m.get("boundary") != FRONTERA
        or m.get("research_only") is not True or m.get("authorizes_trades") is not False
        or m.get("authorizes_learning") is not False or m.get("start") != FRONTERA
        or m.get("end_exclusive") != CORTE_DESARROLLO):
        raise ValueError("INVALID_DEVELOPMENT_MANIFEST")
    rows = {}
    names = set()
    for item in m["assets"]:
        asset, name = item["activo"], item["file"]
        if asset not in ACTIVOS or asset in rows or not name or Path(name).name != name or name in names:
            raise ValueError("INVALID_ASSET_FILE")
        names.add(name)
        data = (batch/name).read_bytes()
        if digest(data) != item["sha256"] or digest(data) != hashes[asset]:
            raise ValueError("SOURCE_HASH_MISMATCH")
        records = []
        previous = None
        for r in csv.DictReader(io.StringIO(data.decode("utf-8-sig"))):
            t = int(r["from"])
            if r["activo"] != asset or r["tipo"] != "turbo" or not FRONTERA <= t < CORTE_DESARROLLO or t % 60:
                raise ValueError("INVALID_DEVELOPMENT_ROW")
            if previous is not None and t <= previous:
                raise ValueError("DUPLICATE_OR_UNORDERED")
            previous = t
            o,c,h,l,v = firma(r)
            records.append(dict(tipo="turbo",activo=asset, **{"from":t},open=o,close=c,max=h,min=l,volume=v))
        if not records or len(records) != item["new"] or item["received"] != len(records) or item["duplicates"] != 0:
            raise ValueError("SOURCE_COUNT_MISMATCH")
        if item["missing_minutes"] != (CORTE_DESARROLLO-FRONTERA)//60-len(records) or item["max_run"] != longitud_maxima_racha(records,60):
            raise ValueError("SOURCE_COVERAGE_MISMATCH")
        rows[asset] = records
    if set(rows) != set(ACTIVOS) or names != {p.name for p in batch.glob("*.csv")}:
        raise ValueError("SOURCE_FILE_SET_MISMATCH")
    return rows, digest(raw)


def preparar(root, output):
    root, output = Path(root).resolve(), Path(output).resolve()
    if root == output or root in output.parents or output in root.parents:
        raise ValueError("SOURCE_OUTPUT_OVERLAP")
    if output.exists():
        raise FileExistsError("OUTPUT_EXISTS")
    if (root/".capture.lock").exists():
        raise RuntimeError("CAPTURE_IN_PROGRESS")
    # Read only the explicitly frozen batch, never later captures.
    rows, source_hash = leer_lote(root/LOTE_INICIAL,HASHES_INICIALES)
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent,prefix=".dev_") as tmp:
        stage=Path(tmp)/"snapshot"
        stage.mkdir()
        files=[]
        for asset in ACTIVOS:
            path=guardar_dataset(rows[asset],stage,"turbo")
            files.append({"asset":asset,"file":path.name,"sha256":digest(path.read_bytes()),
                          "source_sha256":HASHES_INICIALES[asset],"candles":len(rows[asset]),
                          "first":rows[asset][0]["from"],"last":rows[asset][-1]["from"]})
        manifest={"partition":"development_only","source_batch":LOTE_INICIAL,
                  "source_manifest_sha256":source_hash,"start":FRONTERA,
                  "end_exclusive":CORTE_DESARROLLO,"files":files,
                  "evaluation_sealed":True,"evaluation_start":None,
                  "label_maturity_rule":"strictly before evaluation start; enforce in evaluator",
                  "authorizes_trades":False,"authorizes_learning":False}
        (stage/"manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
        if output.exists():
            raise FileExistsError("OUTPUT_EXISTS")
        stage.rename(output)
    return manifest


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",default="data_prospectiva_practice")
    p.add_argument("--output",default="data_prospectiva_desarrollo_v1")
    a=p.parse_args()
    print(json.dumps(preparar(a.source,a.output),indent=2))


if __name__=="__main__":
    main()
