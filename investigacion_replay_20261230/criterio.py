"""Exigencia real del criterio de bloques de 20 y tamanos de muestra."""
import os
TRABAJO=os.environ['BOOTIQ_TRABAJO']  # carpeta con datos/, repo/ y venv/
import numpy as np
from scipy.stats import binom,norm
r=np.random.default_rng(0)
for p in (.50,.5157,.54,.60,.65):
    q=binom.sf(11,20,p); B=r.random((40000,46))<q
    def racha(B,k):
        c=np.zeros(len(B));m=np.zeros(len(B),bool)
        for i in range(B.shape[1]): c=np.where(B[:,i],c+1,0); m|=c>=k
        return m.mean()
    print(f'acierto real {p:.2%}: P(bloque>=12)={q:.1%} P(3 seguidos ya)={q**3:.1%} P(4)={q**4:.1%} | en 46 bloques: racha3 {racha(B,3):.0%} racha4 {racha(B,4):.0%}')
eq=1/1.85
for a in (.56,.58,.60): print('n para demostrar',a,'> 54.05% (alfa 5% unilateral, potencia 80%):',int(np.ceil(((1.645*np.sqrt(eq*(1-eq))+.842*np.sqrt(a*(1-a)))/(a-eq))**2)))
from scipy.stats import binomtest
print('real 477/925 vs 60%: p=',binomtest(477,925,.6,alternative='less').pvalue,'IC',[round(100*x,2) for x in binomtest(477,925).proportion_ci(method='wilson')])
