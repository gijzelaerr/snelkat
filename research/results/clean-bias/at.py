"""at.py out workers c:secs:nch:sky:noise:half:arm ..."""
import os,subprocess,json,sys,time,glob,numpy as np
from astropy.io import fits
from concurrent.futures import ThreadPoolExecutor
out,w=sys.argv[1:3]
ARM={'plain':[],'mask':['-mgain','0.9','-auto-mask','5'],'r3':['-no-fast-subminor','-mgain','0.3','-nmiter','200']}
def mk(k):
    c,secs,nch,sky,ns,half=k; n='at/'+'_'.join(map(str,k))
    if os.path.isdir(n+'.ms'): return
    f=856e6+856e6*c/8; bw=856e6/1024*nch
    if nch>=1024: f=856e6; bw=856e6
    C=min(nch,16)
    noise=8000*(4/secs/nch)**.5
    subprocess.run([sys.executable,'mkms6.py',n,'L',str(secs/3600*.99),'4','-39.3','2.0','1500','1',str(noise)],check=True,env=dict(os.environ,NCH=str(C),FMIN=str(f),FMAX=str(f+bw),SEED=str(sky),NSEED=str(1000+ns)),stdout=subprocess.DEVNULL)
    if half: subprocess.run([sys.executable,'-c',"import sys;import casacore.tables as t,numpy as np;x=t.table(sys.argv[1],readonly=False,ack=False);n=x.nrows();b=np.random.default_rng(1).random(2016)<.5;f=np.resize(b,n);x.putcol('FLAG_ROW',f);d=x.getcol('FLAG');d[f]=True;x.putcol('FLAG',d);x.close()",n+'.ms'],check=True,env=dict(os.environ,PYTHONPATH='/tmp/cc'))
def gc(n,p,*a):
    return subprocess.run(['/tmp/gc_cur','-name',p,'-size','2400','2400','-scale','3asec','-weight','briggs','0','-no-update-model-required','-j','1',*a,n+'.ms'],capture_output=True,text=True)
def go(j):
    k,arm=j[:6],j[6]; n='at/'+'_'.join(map(str,k)); p='/tmp/atim/'+'_'.join(map(str,j)); t=time.time(); a=[]
    if arm.endswith('F'):
        q=gc(n,p+'q','-niter','0','-pol','Q'); th=json.load(open(p+'q-report.json'))['run']['residual_mad_sigma']; a=['-threshold',str(3*th)]
    q=gc(n,p,'-niter','60000','-auto-threshold','3',*a,*ARM[arm.rstrip('F')])
    if q.returncode: print(j,q.stderr[-300:],flush=True); return
    r=json.load(open(p+'-report.json'))['run']; im=fits.getdata(p+'-image.fits').squeeze(); sky=json.load(open(n+'.full.json')); f=2*3600/4096/3
    S=sorted([g for g in sky if max(abs(g['dx']),abs(g['dy']))*f<1190],key=lambda g:-g['flux'])[:5]; v=[]
    for s in(1,-1): v.append([float(im[(y:=int(round(1200+g['dy']*f)))-3:y+4,(x:=int(round(1200+s*g['dx']*f)))-3:x+4].max()/g['flux']) for g in S])
    best=min(v,key=lambda b:abs(np.median(b)-1))
    e=dict(j=j,stop=r['stop'],cyc=r['major_cycles'],comps=r['components'],worst=max(c['lost_share'] or 0 for c in r['cycles']),over=r['major_cycles_over_lost_share'],mJy=[round(g['flux']*1e3,1) for g in S],sig=r['residual_mad_sigma']*1e3,rest=[round(x,3) for x in best],warn=[l[:110] for l in q.stderr.splitlines() if 'warning' in l.lower()],t=round(time.time()-t))
    open(out,'a').write(json.dumps(e)+'\n')
    for z in glob.glob(p+'-*')+glob.glob(p+'q-*'): os.remove(z)
J=[tuple([*map(int,a.split(':')[:6]),a.split(':')[6]]) for a in sys.argv[3:]]
with ThreadPoolExecutor(int(w)) as ex:
    [mk(k) for k in sorted({j[:6] for j in J})]; list(ex.map(go,J))
