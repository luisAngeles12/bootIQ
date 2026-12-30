"""Patrones clasicos y zonas sobre todas las velas, TRAIN y TEST."""
import os
TRABAJO=os.environ['BOOTIQ_TRABAJO']  # carpeta con datos/, repo/ y venv/
# Hipotesis del usuario sobre velas y zonas, sobre TODAS las velas. Direccion = tesis clasica; TRAIN / TEST
import pandas as pd,numpy as np
d=pd.read_parquet(TRABAJO+'/datos/velas.parquet',columns=['activo','from','open','close','max','min']).sort_values(['activo','from']).reset_index(drop=True)
d['seg']=((d.activo!=d.activo.shift())|(d['from'].diff()!=60)).cumsum(); g=d.groupby('seg',sort=False)
R=lambda s,w,f:getattr(s.groupby(d.seg,sort=False).rolling(w),f)().reset_index(level=0,drop=True).sort_index()
rg=d['max']-d['min'];atr=R(rg,14,'mean').replace(0,np.nan);cu=d.close-d.open;up=d['max']-d[['open','close']].max(axis=1);lo=d[['open','close']].min(axis=1)-d['min']
S=R(g['min'].shift(1),60,'min');Z=R(g['max'].shift(1),60,'max');t=.5*atr
toS=R((g['min'].shift(1)-S.values).abs().lt(t).astype(float),60,'sum');toZ=R((g['max'].shift(1)-Z.values).abs().lt(t).astype(float),60,'sum')
cS=(d['min']-S).abs()<t;cZ=(d['max']-Z).abs()<t;ham=(lo>2*cu.abs())&(up<.3*rg)&(rg>.8*atr);sho=(up>2*cu.abs())&(lo<.3*rg)&(rg>.8*atr)
mv=(d.close-g.close.shift(5))/atr;e=lambda s:d.close.groupby(d.seg).ewm(span=s).mean().reset_index(level=0,drop=True).sort_index();em=e(9)-e(21)
bw=R(d.close,20,'std');bm=R(d.close,20,'mean')
H={'martillo aislado':(ham,sho),'martillo EN soporte':(ham&cS,sho&cZ),'martillo en soporte + caida previa':(ham&cS&(mv<-1),sho&cZ&(mv>1)),'martillo en soporte >=3 toques':(ham&cS&(toS>=3),sho&cZ&(toZ>=3)),
'rebote en zona, cierre a favor':(cS&(cu>0),cZ&(cu<0)),'ruptura 60 velas (continuar)':(d.close>Z,d.close<S),'ruptura fuerte cuerpo>1ATR':((d.close>Z)&(cu>atr),(d.close<S)&(cu<-atr)),
'falsa ruptura (barrido y vuelve)':((d['min']<S)&(d.close>S)&(cu>0),(d['max']>Z)&(d.close<Z)&(cu<0)),'ERROR: CALL pegado a resistencia':((Z-d.close).between(0,.5*atr.fillna(0)),(d.close-S).between(0,.5*atr.fillna(0))),
'EMA9/21 a favor + vela a favor':((em>0)&(cu>0),(em<0)&(cu<0)),'pullback a EMA':((em>.3*atr)&(d['min']<e(21))&(cu>0),(em<-.3*atr)&(d['max']>e(21))&(cu<0)),'Bollinger 2sd reversion':(d.close<bm-2*bw,d.close>bm+2*bw),
'envolvente en zona':((cu>g.apply(lambda x:0) if 0 else (cu>0)&(cu.groupby(d.seg).shift(1)<0)&(cu>-cu.groupby(d.seg).shift(1))&cS),(cu<0)&(cu.groupby(d.seg).shift(1)>0)&(-cu>cu.groupby(d.seg).shift(1))&cZ)}
o=g.open.shift(-1);f=d['from'];ts=lambda s:pd.Timestamp(s).timestamp();ok=g.cumcount()>=181;otc=d.activo.str.contains('OTC')
P={'TRAIN':f<ts('2026-07-04'),'TEST':f>=ts('2026-07-15')}
for h in (1,5):
    y=np.sign(g.close.shift(-h)-o);print(f'-- expiracion {h} min')
    for n,(c,p) in H.items():
        s=c.astype(int)-p.astype(int);out=[]
        for k,m in P.items(): q=ok&m&(s!=0)&y.notna()&(y!=0);out.append(f'{k} {100*(s[q]==y[q]).mean():.2f}% (n={q.sum()})')
        print(f'{n:38s}',' | '.join(out))
s=np.sign(cu)
for nm,m in(('OTC',otc),('NO OTC',~otc)): y=np.sign(g.close.shift(-1)-o);q=ok&m&(s!=0)&y.notna()&(y!=0);print(nm,'continuacion',round(100*(s[q]==y[q]).mean(),2),int(q.sum()))
