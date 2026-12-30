import os; TRABAJO=os.environ['BOOTIQ_TRABAJO']
import sys,collections;sys.path.insert(0,TRABAJO+'/repo')
from analizar_embudo_replay_v1 import cargar,linea,signo
import pandas as pd,os
U={}
for k in sys.argv[1:]:
    R,_=cargar(TRABAJO+'/datos/replay/'+k); o=[r for r in R if r['estado_operacion'].startswith('OPERADA')]; print(linea(k,[signo(r['resultado']) for r in o],.85))
    for r in o:U[(r['activo'],r['fecha_senal'])]=r
print(linea('union sin duplicar',[signo(r['resultado']) for r in U.values()],.85)); print(collections.Counter((r['patron'],r.get('origen_autoridad') or '') for r in U.values()).most_common(8)); print('activos',len({r['activo'] for r in U.values()}),'dias',len({r['fecha_senal']//86400 for r in U.values()}))
c=pd.read_pickle(TRABAJO+'/datos/reales.pkl'); q=c[c.origen_autoridad.fillna('')!='']; print('REAL autorizadas por Cerebro V3:',linea('',[(x>0)-(x<0) for x in q.r],.85))
