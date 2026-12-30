"""Resultado de las ordenes PRACTICE recuperadas del historial."""
import os
TRABAJO=os.environ['BOOTIQ_TRABAJO']  # carpeta con datos/, repo/ y venv/
import pandas as pd,glob,os,numpy as np
D=TRABAJO+'/datos/hist/'
L=[]
for f in sorted(glob.glob(D+'historial_bot*.csv')):
    try:d=pd.read_csv(f,dtype=str,encoding='utf-8-sig',on_bad_lines='skip')
    except Exception as e: print(f[-20:],e);continue
    d['src']=os.path.basename(f);L.append(d);print(os.path.basename(f),len(d),d.get('fecha',pd.Series(['?'])).min(),d.get('fecha',pd.Series(['?'])).max())
a=pd.concat(L); print(a.columns.tolist())
a=a[a.order_id.notna()&(a.order_id!='')] if 'order_id' in a else a
a['r']=pd.to_numeric(a.resultado,errors='coerce')
a['n']=a.notna().sum(axis=1); a=a.sort_values('n').drop_duplicates('order_id',keep='last').sort_values('fecha')
c=a[a.r.notna()].copy(); print('ordenes unicas',len(a),'cerradas',len(c)); print(c.resultado.value_counts().head(12))
c.to_pickle(D+'../reales.pkl')
c['w']=np.sign(c.r)
def s(g): 
    w=(g.w>0).sum();l=(g.w<0).sum();return pd.Series(dict(n=w+l,emp=(g.w==0).sum(),wr=round(100*w/max(w+l,1),2),neto=round(g.r.sum(),1)))
print(s(c)); print(c.groupby(c.fecha.str[:10]).apply(s,include_groups=False).to_string())
for k in ['tipo','direccion','origen_autoridad','nivel_probabilidad_principal']:
    if k in c: print(c.groupby(k).apply(s,include_groups=False).to_string())
c['pv']=pd.to_numeric(c.probabilidad_v3,errors='coerce'); print(c.groupby(pd.cut(c.pv,[0,45,50,55,60,65,70,101]),observed=False).apply(s,include_groups=False))
c['pu']=pd.to_numeric(c.puntaje,errors='coerce'); print(c.groupby(pd.cut(c.pu,[0,12,16,20,24,99]),observed=False).apply(s,include_groups=False))
t=c.groupby('patron').apply(s,include_groups=False).sort_values('n',ascending=False).head(15);print(t.to_string())
w=(c.w[c.w!=0]>0).astype(int).values; b=[w[i:i+20].sum() for i in range(0,len(w)-19,20)]; print('bloques',len(b),'>=12:',sum(x>=12 for x in b),b)
