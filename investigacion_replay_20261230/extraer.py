"""Extrae del historial de git los CSV de velas, historiales y memorias (no lee config.py)."""
import os
TRABAJO=os.environ['BOOTIQ_TRABAJO']  # carpeta con datos/, repo/ y venv/
# Requiere TRABAJO/blobs.txt: git rev-list --objects --all | git cat-file --batch-check='%(objecttype) %(objectsize) %(objectname) %(rest)' | grep ^blob
import subprocess,os,re,sys,ast
W=TRABAJO; R=W+'/repo'
items=[]
for l in open(W+'/blobs.txt',encoding='utf8',errors='replace'):
    p=l.rstrip('\n').split(' ',3)
    if len(p)<4: continue
    _,s,h,n=p; items.append((h,int(s),n))
want=[]
for h,s,n in items:
    if not n.lower().endswith('.csv'): continue
    if n.startswith('data') and '/' in n: want.append((h,'velas/'+n.replace('/','__')[:-4]+'__'+h[:8]+'.csv'))
    elif n.startswith(('historial_bot','aprendizaje_','e68_')): want.append((h,'hist/'+n[:-4].replace('/','_')+'__'+h[:8]+'.csv'))
p=subprocess.Popen(['git','-C',R,'cat-file','--batch'],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
def get(h):
    p.stdin.write((h+'\n').encode());p.stdin.flush()
    sz=int(p.stdout.readline().split()[2]); d=p.stdout.read(sz); p.stdout.read(1); return d
os.makedirs(W+'/datos/velas',exist_ok=True);os.makedirs(W+'/datos/hist',exist_ok=True)
for h,o in want: open(W+'/datos/'+o,'wb').write(get(h))
print('extraidos',len(want))
