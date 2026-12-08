"""Run existing backtest offline in a separate working directory, development only."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from ejecutar_investigacion_prospectiva import load_development
from preparar_particiones_prospectivas import HASHES_INICIALES

REPO=Path(__file__).resolve().parent
RESULT="backtest_bootiq_9X14_CANONICO.csv"
CHILD="""
import sys
sys.path.insert(0, sys.argv[1])
from config import MODO_CUENTA, CANDLE_TIME
if MODO_CUENTA != 'PRACTICE' or CANDLE_TIME != 60:
    raise RuntimeError('PRACTICE_M1_REQUIRED')
import backtest_bot_real as bt
if (bt.ACTUALIZAR_APRENDIZAJE or bt.ACTUALIZAR_APRENDIZAJE_PROTOCOLO
    or bt.MODO_EXPERIMENTO != bt.MODO_EXPERIMENTO_OUT_OF_SAMPLE
    or bt.MODO_BACKTEST != bt.MODO_BACKTEST_FILTRADO
    or bt.MAX_ACTIVOS_ANALIZAR != 20 or bt.PASO_RONDA != 1):
    raise RuntimeError('UNEXPECTED_BACKTEST_CONFIGURATION')
bt.main()
"""


def run(source, output):
    source,output=Path(source).resolve(),Path(output).resolve()
    if output.exists() or source==output or source in output.parents or output in source.parents:
        raise ValueError("INVALID_OUTPUT")
    candles=load_development(source)
    manifest=json.loads((source/"manifest.json").read_text(encoding="utf-8"))
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="bootiq_m4_") as tmp:
        work=Path(tmp)
        data=work/"dataset"
        data.mkdir()
        for item in manifest["files"]:
            name,asset=item["file"],item["asset"]
            if Path(name).name!=name or asset not in HASHES_INICIALES:
                raise ValueError("INVALID_SOURCE_FILE")
            raw=(source/name).read_bytes()
            if hashlib.sha256(raw).hexdigest()!=HASHES_INICIALES[asset]:
                raise ValueError("SOURCE_CHANGED")
            (data/name).write_bytes(raw)
        env=os.environ.copy()
        env.update(BOOTIQ_DATASET_DIR=str(data),
                   BOOTIQ_RUTA_APRENDIZAJE=str(work/"absent_memory.csv"),
                   BOOTIQ_BACKTEST_ESTADISTICAS_AISLADAS="1",
                   BOOTIQ_EXPERIMENTO_BOOTSTRAP_PRACTICE="0",
                   BOOTIQ_SOLO_OBSERVACION="1",
                   PYTHONIOENCODING="utf-8")
        subprocess.run([sys.executable,"-u","-c",CHILD,str(REPO)],
                       cwd=work,env=env,check=True)
        result=work/RESULT
        if not result.is_file():
            raise RuntimeError("MISSING_BACKTEST_RESULT")
        if (work/"absent_memory.csv").exists():
            raise RuntimeError("UNEXPECTED_MEMORY_WRITE")
        report={"status":"DEVELOPMENT_ONLY","reference":"M4_official_backtest_cold_start",
                "candles":len(candles),"assets":len(HASHES_INICIALES),
                "full_top20":False,"live_parity":False,
                "memory":"absent","statistics_isolated":True,
                "authorizes_trades":False,"authorizes_learning":False,
                "evaluation_sealed":True,"result":RESULT,
                "sha256":hashlib.sha256(result.read_bytes()).hexdigest()}
        with tempfile.TemporaryDirectory(dir=output.parent,prefix=".m4_") as stage:
            folder=Path(stage)/"result"
            folder.mkdir()
            shutil.copyfile(result,folder/RESULT)
            (folder/"manifest.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
            if output.exists():
                raise FileExistsError("OUTPUT_EXISTS")
            folder.rename(output)
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",default="data_prospectiva_desarrollo_v1")
    p.add_argument("--output",default="resultados_m4_desarrollo_v1")
    a=p.parse_args()
    print(json.dumps(run(a.source,a.output),indent=2))


if __name__=="__main__":
    main()
