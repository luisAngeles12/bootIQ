"""Reversion y continuacion por vela y por activo."""
import os
TRABAJO=os.environ['BOOTIQ_TRABAJO']  # carpeta con datos/, repo/ y venv/
import pandas as pd,numpy as np
from scipy.stats import binomtest
d=pd.read_parquet(TRABAJO+'/datos/velas.parquet').sort_values(['activo','from']).reset_index(drop=True)
g=d.groupby('activo')
d['o1']=g['open'].shift(-1);d['c1']=g['close'].shift(-1);d['f1']=g['from'].shift(-1)
for k in range(1,6): d[f'cp{k}']=g['close'].shift(k); d[f'fp{k}']=g['from'].shift(k)
d['atr']=(d['max']-d['min']).groupby(d.activo).transform(lambda s:s.rolling(14).mean())
v=d[(d.f1-d['from']==60)&(d['from']-d.fp5==300)&(d.atr>0)].copy()
v['gap']=(v.o1-v.close)/v.atr; print('ventanas',len(v),'gap medio abs/ATR',v.gap.abs().mean(),'gap==0',(v.gap==0).mean())
v['ret']=(v.close-v.open)/v.atr
v['y_c']=np.sign(v.c1-v.close); v['y_o']=np.sign(v.c1-v.o1)
v['otc']=v.activo.str.contains('OTC'); v['dia']=pd.to_datetime(v['from'],unit='s').dt.strftime('%m-%d')
print('empates close-close',(v.y_c==0).mean(),'open-close',(v.y_o==0).mean(),'alzas',(v.y_o>0).mean())
corte=v['from'].quantile(.6); v['p']=np.where(v['from']<corte,'A','B'); print('corte',pd.to_datetime(corte,unit='s'))
def rep(n,sig,yc='y_o'):
    out=[]
    for p in 'AB':
        m=(v.p==p)&(sig!=0)&(v[yc]!=0); w=int((sig[m]==v[yc][m]).sum());k=int(m.sum()); out.append(f'{p}: {100*w/max(k,1):.2f}% n={k}')
    print(f'{n:44s}',yc,' | '.join(out))
s=np.sign(v.close-v.open)
for yc in ['y_c','y_o']:
    rep('reversion 1 vela',-s,yc)
    for t in [1,1.5,2,3]: rep(f'reversion cuerpo>{t} ATR',-s*(v.ret.abs()>t),yc)
    mov=(v.close-v.cp5)/v.atr
    for t in [2,3,4,6]: rep(f'reversion mov5>{t} ATR',-np.sign(mov)*(mov.abs()>t),yc)
    st=sum(np.sign((v.close if k==0 else v[f'cp{k}'])-v[f'cp{k+1}']) for k in range(5)); rep('reversion racha 5',-np.sign(st)*(st.abs()==5),yc)
    rg=(v['max']-v['min']); pos=np.where(rg>0,(v.close-v['min'])/rg.replace(0,np.nan),.5); rep('contra cierre en extremo (>.95)',pd.Series(np.where(pos>.95,-1,np.where(pos<.05,1,0)),index=v.index),yc)
# por activo: reversion/continuacion
r=[]
for a,x in v[v.y_o!=0].groupby('activo'):
    ss=np.sign(x.close-x.open); x=x[ss!=0]; ss=ss[ss!=0]; ac=(ss==x.y_o); A=ac[x.p=='A'];B=ac[x.p=='B']
    if len(A)>1000 and len(B)>1000: r.append((a,len(A),A.mean()*100,len(B),B.mean()*100))
r=pd.DataFrame(r,columns=['a','nA','contA','nB','contB']); print('activos',len(r),'corr A/B',r.contA.corr(r.contB)); print(r.sort_values('contA').head(6).round(2).to_string());print(r.sort_values('contA').tail(6).round(2).to_string()); print('ruido esperado sd',(50/np.sqrt(r.nA)).mean(),'sd obs',r.contA.std(),r.contB.std())
