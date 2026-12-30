import os; TRABAJO=os.environ['BOOTIQ_TRABAJO']
import sys,collections; sys.path.insert(0,TRABAJO+'/repo')
import pandas as pd
from analizar_embudo_replay_v1 import cargar,linea,signo
R,_=cargar(TRABAJO+'/datos/replay/forzado'); v=pd.read_parquet(TRABAJO+'/datos/velas.parquet',columns=['activo','from','close']); k=dict(zip(zip(v.activo,v['from']),v.close))
def et(r):
    t=int(float(r['fecha_senal']))-60; a,b=k.get((r['activo'],t)),k.get((r['activo'],t+60))
    if a is None or b is None: return None
    s=(b>a)-(b<a); return s if r['direccion']=='call' else -s
G=collections.defaultdict(list)
for r in R: G[r['estado_operacion']].append(r)
al=[(r,et(r)) for r in R]; print(linea('todas, entrada inmediata',[e for r,e in al if e is not None],.85))
for e,rs in G.items():
    print(linea(e+' inmediata',[x for x in map(et,rs) if x is not None],.85))
    if e.startswith('OPERADA'):
        print(linea(e+' entrada confirmada',[signo(r['resultado']) for r in rs],.85))
        P=collections.defaultdict(list)
        for r in rs:P[r.get('auditoria_protocolo_tipo') or r.get('protocolo_sugerido')].append(signo(r['resultado']))
        for a,b in P.items(): print(linea('   '+str(a),b,.85))
        E=collections.Counter(int(r['idx_entrada'])-int(r['idx_senal']) for r in rs); print('espera velas',dict(E))
A=collections.defaultdict(list)
for r,e in al:
    if e is not None:A[str(r.get('accion_precio'))].append(e)
print('-- por zona (tesis del usuario)')
for a in sorted(A,key=lambda a:-len(A[a])):
    if len(A[a])>=60: print(linea('   '+a,A[a],.85))
