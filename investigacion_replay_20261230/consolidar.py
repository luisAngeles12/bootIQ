"""Une y valida las velas; descarta las que tienen cierres contradictorios."""
import os
TRABAJO=os.environ['BOOTIQ_TRABAJO']  # carpeta con datos/, repo/ y venv/
import pandas as pd,glob,os,numpy as np
D=TRABAJO+'/datos/'
L=[];bad=[]
for f in glob.glob(D+'velas/*.csv'):
    try: d=pd.read_csv(f)
    except Exception as e: bad.append((os.path.basename(f),str(e)[:50]));continue
    if not {'from','open','close','max','min','activo'}<=set(d.columns): bad.append((os.path.basename(f),list(d.columns)[:6]));continue
    d=d[['tipo','activo','from','open','close','max','min']+(['volume'] if 'volume' in d else [])].copy(); d['src']=os.path.basename(f); L.append(d)
a=pd.concat(L,ignore_index=True); print('filas brutas',len(a),'archivos',len(L),'malos',bad[:8],len(bad))
for c in ['from','open','close','max','min']: a[c]=pd.to_numeric(a[c],errors='coerce')
a=a.dropna(subset=['from','open','close','max','min']); a['from']=a['from'].astype('int64')
print('no multiplo 60:',(a['from']%60!=0).sum())
ok=(a['max']>=a[['open','close']].max(axis=1))&(a['min']<=a[['open','close']].min(axis=1))&(a['min']>0); print('ohlc invalidas',(~ok).sum()); a=a[ok&(a['from']%60==0)]
u=a.drop_duplicates(['activo','from','open','close','max','min'])
conf=u[u.duplicated(['activo','from'],keep=False)]
print('unicas activo/min',u.groupby(['activo','from']).ngroups,'con conflicto OHLC',conf.groupby(['activo','from']).ngroups)
dd=conf.groupby(['activo','from'])['close'].agg(['min','max']); print('conflicto cierre rel mediana',((dd['max']-dd['min'])/dd['min']).median())
g=conf.groupby(['activo','from']).agg(o=('open','nunique'),c=('close','nunique'),t=('tipo','nunique'));print(g.describe().loc[['mean']])
# eliminar todas las velas en conflicto de cierre/apertura: no se puede saber cual es final
mal=pd.MultiIndex.from_frame(conf[['activo','from']].drop_duplicates())
u=u[~pd.MultiIndex.from_frame(u[['activo','from']]).isin(mal)].sort_values(['activo','from'])
u.to_parquet(D+'velas.parquet'); 
t=pd.to_datetime(u['from'],unit='s'); print('finales',len(u),'activos',u.activo.nunique(),t.min(),t.max())
print(t.dt.strftime('%Y-%m-%d').value_counts().sort_index().to_string())
