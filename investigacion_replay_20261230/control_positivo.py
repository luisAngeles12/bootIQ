"""Control positivo: el metodo detecta una ventaja artificial del 55% y 60%."""
import os
TRABAJO=os.environ['BOOTIQ_TRABAJO']  # carpeta con datos/, repo/ y venv/
# El metodo detectaria una ventaja si existiera? Se inserta una ventaja artificial conocida en etiquetas TRAIN+TEST.
import pandas as pd,numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier as H
d=pd.read_parquet(TRABAJO+'/datos/velas.parquet',columns=['activo','from','open','close','max','min']).sort_values(['activo','from']).reset_index(drop=True)
d['seg']=((d.activo!=d.activo.shift())|(d['from'].diff()!=60)).cumsum(); g=d.groupby('seg',sort=False)
atr=(d['max']-d['min']).groupby(d.seg).rolling(14).mean().reset_index(level=0,drop=True).sort_index().replace(0,np.nan)
X=pd.DataFrame({f'm{k}':(d.close-g.close.shift(k))/atr for k in(1,2,3,5,10,20)}|{f'c{k}':((d.close-d.open)/atr).groupby(d.seg).shift(k) for k in range(5)}).astype('float32')
y=np.sign(g.close.shift(-1)-g.open.shift(-1)); f=d['from']; ts=lambda s:int(pd.Timestamp(s).timestamp()); q=X.notna().all(axis=1)&y.notna()&(y!=0); rng=np.random.default_rng(1)
cond=(X.m5.abs()>2.5)&(X.c0.abs()>.8)
for p in (.50,.55,.60):
    yy=y.copy(); 
    if p>.5: s=cond&q; yy[s]=np.where(rng.random(s.sum())<p,-np.sign(X.m5[s]),np.sign(X.m5[s]))
    a=q&(f<ts('2026-07-04'));b=q&(f>=ts('2026-07-15')); m=H(max_iter=80,min_samples_leaf=400,random_state=0).fit(X[a],yy[a]>0); P=m.predict_proba(X[b])[:,1]; w=(P>.5)==(yy[b]>0).values
    e=np.abs(P-.5); c=np.quantile(e,.97); print(f'ventaja insertada {p:.0%} en {100*(cond&q).sum()/q.sum():.1f}% de ventanas -> top 3% confianza TEST: {100*w[e>=c].mean():.2f}% n={(e>=c).sum()}')
