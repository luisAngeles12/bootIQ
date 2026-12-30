import os; TRABAJO=os.environ['BOOTIQ_TRABAJO']
# Universo TEST a paso 1 (candidatas no dependen de la memoria): julio de test_causal_p1 + oficial_p1. Contraste de indicios previos.
import sys,collections,glob; sys.path.insert(0,TRABAJO+'/repo')
from analizar_embudo_replay_v1 import cargar,linea,signo
D=TRABAJO+'/datos/replay/'
T,_=cargar(D+'train_p1'); A,_=cargar(D+'test_causal_p1'); B,_=cargar(D+'oficial_p1')
v={(r['activo'],r['fecha_senal'],r['patron'],r['direccion']):r for r in A+B}; X=list(v.values()); S=lambda R:[signo(r['resultado_hipotetico']) for r in R]
print('TEST unico',len(X)); print(linea('TEST todas',S(X),.85))
for n,f in {'ruptura alcista confirmada + RSI>70':lambda r:r['accion_precio']=='RUPTURA_ALCISTA_CONFIRMADA' and float(r['rsi'])>70,'ruptura alcista confirmada':lambda r:r['accion_precio']=='RUPTURA_ALCISTA_CONFIRMADA','ruptura bajista confirmada':lambda r:r['accion_precio']=='RUPTURA_BAJISTA_CONFIRMADA',
 'CALL bajo resistencia sin ruptura':lambda r:r['accion_precio']=='CALL_RESISTENCIA_CERCA_SIN_RUPTURA','PUT sobre soporte sin ruptura':lambda r:r['accion_precio']=='PUT_SOPORTE_CERCA_SIN_RUPTURA','liquidity sweep alcista':lambda r:r['patron']=='liquidity sweep alcista','CHOCH alcista':lambda r:r['patron']=='CHOCH alcista'}.items():
    print(linea(n+' TRAIN',S([r for r in T if f(r)]),.85));print(linea(n+' TEST',S([r for r in X if f(r)]),.85))
