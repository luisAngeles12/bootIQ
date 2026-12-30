"""Techo predictivo: contexto hasta 180 velas, expiraciones 1-15 min y adelanto entre activos."""
import os
TRABAJO=os.environ['BOOTIQ_TRABAJO']  # carpeta con datos/, repo/ y venv/
import pandas as pd,numpy as np,time
from sklearn.ensemble import HistGradientBoostingClassifier as H
T=time.time()
d=pd.read_parquet(TRABAJO+'/datos/velas.parquet',columns=['activo','from','open','close','max','min']).sort_values(['activo','from']).reset_index(drop=True)
d['seg']=((d.activo!=d.activo.shift())|(d['from'].diff()!=60)).cumsum()
g=d.groupby('seg',sort=False); n=g.cumcount()
def roll(s,w,f): return getattr(s.groupby(d.seg,sort=False).rolling(w),f)().reset_index(level=0,drop=True).sort_index()
rg=d['max']-d['min']; atr=roll(rg,14,'mean').replace(0,np.nan)
X={}
for k in range(6):
    X[f'cu{k}']=((d.close-d.open)/atr).groupby(d.seg).shift(k); 
    X[f'ms{k}']=((d['max']-d[['open','close']].max(axis=1))/atr).groupby(d.seg).shift(k); X[f'mi{k}']=((d[['open','close']].min(axis=1)-d['min'])/atr).groupby(d.seg).shift(k)
for k in (2,3,5,10,20,40,80,160): X[f'mv{k}']=(d.close-g.close.shift(k))/atr
for s in (9,21,50): X[f'ema{s}']=(d.close-d.close.groupby(d.seg).ewm(span=s).mean().reset_index(level=0,drop=True).sort_index())/atr
for w in (20,60,180): X[f'hi{w}']=(roll(d['max'],w,'max')-d.close)/atr; X[f'lo{w}']=(d.close-roll(d['min'],w,'min'))/atr
X['bb']=(d.close-roll(d.close,20,'mean'))/roll(d.close,20,'std').replace(0,np.nan)
X['vr']=atr/roll(rg,100,'mean'); X['min']=(d['from']//60)%60; X['hora']=(d['from']//3600)%24
r1=(d.close-d.open)/atr; X['mkt']=r1.groupby(d['from']).transform('mean'); X['mkt1']=X['mkt'].groupby(d.seg).shift(1)
X=pd.DataFrame(X).astype('float32'); ok=(n>=181)&atr.notna()
ts=lambda s:int(pd.Timestamp(s).timestamp()); f=d['from']; tr=f<ts('2026-07-04');t1=(f>=ts('2026-07-15'))&(f<ts('2026-07-23'));t2=f>=ts('2026-08-14')
print('prep',round(time.time()-T),'filas',int(ok.sum()),[int((ok&m).sum()) for m in(tr,t1,t2)])
o1=g.open.shift(-1)
for h in (1,2,3,5,15):
    y=np.sign(g.close.shift(-h)-o1); q=ok&y.notna()&(y!=0)
    a=q&tr&(f<ts('2026-07-04')-h*60)
    if h>1: a&=((f//60)%h==0)
    m=H(max_iter=120,learning_rate=.05,max_leaf_nodes=31,min_samples_leaf=400,l2_regularization=5,random_state=0).fit(X[a],y[a]>0)
    out=[f'exp {h}m ntr={int(a.sum())} train={100*((m.predict_proba(X[a])[:,1]>.5)==(y[a]>0)).mean():.1f}%']
    p0=np.abs(m.predict_proba(X[a])[:,1]-.5); cor=[np.quantile(p0,z) for z in (0,.9,.99)]
    for nm,t in (('T1',t1),('T2',t2)):
        b=q&t; p=m.predict_proba(X[b])[:,1]; w=(p>.5)==(y[b]>0).values
        out.append(nm+' '+' / '.join(f'{100*w[np.abs(p-.5)>=c].mean():.2f}%({int((np.abs(p-.5)>=c).sum())})' for c in cor))
    print(' | '.join(out),flush=True)
# adelanto entre activos
R=d.assign(r=r1).pivot(index='from',columns='activo',values='r').astype('float32'); Y=R.shift(-1).where(pd.Series(R.index,index=R.index).diff().shift(-1).eq(60),axis=0)
def cc(M):
    a=R[M].values;b=Y[M].values;ma=~np.isnan(a);mb=~np.isnan(b);a=np.where(ma,np.clip(a,-3,3),0);b=np.where(mb,np.clip(b,-3,3),0); n=ma.T.astype('f4')@mb.astype('f4')
    return (a.T@b)/np.sqrt(((a**2).T@mb)*(ma.T@(b**2))+1e-9),n
i=R.index; A,nA=cc(i<ts('2026-07-04'));B,nB=cc((i>=ts('2026-07-15'))); k=(nA>1500)&(nB>1500); z=A*np.sqrt(nA); zb=B*np.sqrt(nB)
print('pares',k.sum(),'z TRAIN sd',z[k].std().round(3),'corr TRAIN/TEST',np.corrcoef(z[k],zb[k])[0,1].round(3)); ii=np.argsort(-np.abs(np.where(k,z,0)).ravel())[:8]
for j in ii: x,yv=divmod(j,z.shape[1]); print(R.columns[x],'->',R.columns[yv],'zTR',z[x,yv].round(2),'zTE',zb[x,yv].round(2),'corrTE',B[x,yv].round(3))
print('seg',round(time.time()-T))
