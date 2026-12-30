"""Ejecuta el replay por trozos de 6 h en procesos separados."""
import os
TRABAJO=os.environ['BOOTIQ_TRABAJO']  # carpeta con datos/, repo/ y venv/
import sys,os,subprocess,time,datetime as dt
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
brazo,mem,a,b,paso,w=sys.argv[1:7]
ts=lambda s:int(dt.datetime.fromisoformat(s+'+00:00').timestamp())
a,b=ts(a),ts(b); W=TRABAJO; out=f'{W}/datos/replay/{brazo}'; os.makedirs(out,exist_ok=True)
f=pd.read_parquet(W+'/datos/velas.parquet',columns=['from'])['from']; H=21600
ch=sorted(set((f[(f>=a)&(f<b)]//H*H).tolist()))
env=dict(os.environ,BOOTIQ_RUTA_APRENDIZAJE=mem,PYTHONIOENCODING='utf8',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
def go(c):
    o=f'{out}/{c}.pkl'
    if os.path.exists(o): return 'ya'
    r=subprocess.run([W+'/venv/Scripts/python.exe',W+'/repo/replay_operativo_offline_v1.py',W+'/datos/velas.parquet',o,str(c),str(c+H),paso],cwd=W+'/run',env=env,capture_output=True,text=True,encoding='utf8',errors='replace')
    return 'ok' if r.returncode==0 else f'ERR {c} '+r.stderr[-400:]
t=time.time()
with ThreadPoolExecutor(int(w)) as ex: R=list(ex.map(go,ch))
print(brazo,'trozos',len(ch),'ok',sum(x in('ok','ya') for x in R),'seg',round(time.time()-t)); [print(x) for x in R if x.startswith('ERR')][:3]
