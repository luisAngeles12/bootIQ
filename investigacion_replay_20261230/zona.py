import os; TRABAJO=os.environ['BOOTIQ_TRABAJO']
import sys;sys.path.insert(0,TRABAJO+'/repo')
from analizar_embudo_replay_v1 import cargar,linea,signo
D=TRABAJO+'/datos/replay/'; T,_=cargar(D+'train_p1');X,_=cargar(D+'test_causal_p1'); p=lambda r:float(r.get('probabilidad_v3') or r.get('probabilidad_estimada') or 0)
z=lambda r:r.get('subtipo_setup')=='ZONA_RECHAZO_CONFIRMADO' and 'reacci' in r['patron']
o=lambda r:r['estado_operacion'].startswith('OPERADA')
S=lambda R:[signo(r['resultado_hipotetico']) for r in R]
print(linea('rechazo confirmado TRAIN',S(filter(z,T)),.85));print(linea('rechazo confirmado TEST',S(filter(z,X)),.85));print(linea('rechazo confirmado TEST, no autorizadas',S(r for r in X if z(r) and not o(r)),.85))
print(linea('idem no autorizadas y prob>=50',S(r for r in X if z(r) and not o(r) and p(r)>=50),.85)); print(sorted(round(p(r),1) for r in X if o(r)))
