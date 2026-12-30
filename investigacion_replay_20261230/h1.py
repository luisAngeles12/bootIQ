import os; TRABAJO=os.environ['BOOTIQ_TRABAJO']
# H1 prefijada: memoria oficial, prob>=50 y muestra>=12 supera 54.05%, en minutos no usados por el paso 5
import sys; sys.path.insert(0,TRABAJO+'/repo')
import pandas as pd
from analizar_embudo_replay_v1 import cargar,linea,bloques
_,c=cargar(TRABAJO+'/datos/replay/oficial_p1'); _,c5=cargar(TRABAJO+'/datos/replay/test_oficial'); viejo={(x[0],x[1]) for x in c5}; m5={x[1]//60%5 for x in c5}
v=pd.read_parquet(TRABAJO+'/datos/velas.parquet',columns=['activo','from','close']); k=dict(zip(zip(v.activo,v['from']),v.close))
def et(x):
    a,b=k.get((x[0],x[1])),k.get((x[0],x[1]+60))
    if a is None or b is None: return None
    s=(b>a)-(b<a); return s if x[3]=='call' else -s
L=[(x,et(x)) for x in c if (x[0],x[1]) not in viejo]; L=[(x,r) for x,r in L if r is not None]
p=lambda x:float(x[6] or 0) if (x[7] or 0)>=12 else -1
print('nuevas',len(L)); print(linea('prob>=50',[r for x,r in L if p(x)>=50],.85)); print(linea('prob 0-50',[r for x,r in L if 0<=p(x)<50],.85)); print(linea('prob>=55',[r for x,r in L if p(x)>=55],.85)); print(linea('Cerebro autoriza',[r for x,r in L if x[5] in('OPERAR','OPERAR_CON_PROTOCOLO')],.85))
s=[r for x,r in sorted(L,key=lambda z:z[0][1]) if p(x)>=50]; print('bloques',bloques(s))
q=pd.DataFrame([(pd.to_datetime(x[1],unit='s').strftime('%m-%d'),r) for x,r in L if p(x)>=50 and r],columns=['d','r']); print(q.groupby('d').r.agg(n='size',wr=lambda s:round(100*(s>0).mean(),1)).T.to_string())
