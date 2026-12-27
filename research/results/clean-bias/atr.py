"""Flux of the first five sources over the masked image of the same data."""
import json,collections,numpy as np
D={}
for l in open('at1.jsonl'):
    e=json.loads(l); D[tuple(e['j'])]=e
g=collections.defaultdict(list)
for j,e in D.items():
    m=D.get((*j[:6],'mask'))
    if m and j[6]!='mask': g[(*j[:4],j[5],j[6])].append((e,m))
for k,v in sorted(g.items(),key=str):
    nm=11.3*(4/k[1]/k[2])**.5*(1 if k[4] else .71); sn=np.array(v[0][0]['mJy'])/nm
    R=np.array([np.array(e['rest'])/np.array(m['rest']) for e,m in v]); n=len(v); sd=R.std(0,ddof=1) if n>1 else R[0]*0
    ok=sn>=10
    low=[e for (e,m),r in zip(v,R) if (r[ok]<.95).any()]; low1=[e for (e,m),r in zip(v,R) if r[0]<.95]
    W=lambda L:sum(any('lost' in w for w in e['warn']) for e in L)
    print(k,'n',n,'S/N',sn.round()[ok],'ratio',R.mean(0)[ok].round(3),'sd',sd[ok].round(3),'loss/noise',((1-R.mean(0))*sn)[ok].round(1),'|bright low',len(low1),'warned',W(low1),'|any>=10s low',len(low),'warned',W(low),'|all warned',W([e for e,_ in v]),'resid/noise',round(np.mean([e['sig'] for e,_ in v])/nm,2),{e['stop'] for e,_ in v},round(np.mean([e['comps'] for e,_ in v])))
