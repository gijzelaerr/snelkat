"""flux at the true position (beam fit), sources by S/N; plain, mask and floor. fb.py ms-key imager:arm..."""
import subprocess,sys,json,os,glob,numpy as np
from astropy.io import fits
n=sys.argv[1]; T=sys.argv[2]; out={}
G={'plain':[],'mask':['-mgain','0.9','-auto-mask','5'],'r3':['-no-fast-subminor','-mgain','0.3','-nmiter','200'],'wr3':['-mgain','0.3','-nmiter','200'],'w8':['-mgain','0.8'],'wmask':['-mgain','0.8','-auto-mask','5']}
for a in sys.argv[3:]:
    p=f'/tmp/am4/fb_{n}_{a}'; W=a[0]=='w'
    c=(['/tmp/wsc/b/wsclean','-j',T,'-no-dirty','-use-wgridder','-weight','briggs','0','-pol','I'] if W else ['/tmp/gc_cur','-no-update-model-required','-j',T,'-weight','briggs','0'])+['-name',p,'-size','2400','2400','-scale','3asec','-niter','60000' if not W else '100000','-auto-threshold','3',*G[a]]+(['-no-update-model-required'] if W else [])+[('at/'+n+'.ms')]
    q=subprocess.run(c,capture_output=True,text=True)
    if q.returncode: print(a,q.stderr[-300:],q.stdout[-300:]); continue
    h=fits.getheader(p+'-image.fits'); im=fits.getdata(p+'-image.fits').squeeze(); rs=fits.getdata(p+'-residual.fits').squeeze(); sig=1.4826*np.median(abs(rs-np.median(rs)))
    A,B_,pa=h['BMAJ']*1200,h['BMIN']*1200,np.radians(h['BPA']); f=2*3600/4096/3; S=json.load(open('at/'+n+'.full.json')); best=None
    warn=[l[:90] for l in q.stderr.splitlines() if 'warning' in l.lower()]
    for s in(1,-1):
        r={}
        for i,g in enumerate(S):
            X,Y=1200+s*g['dx']*f,1200+g['dy']*f
            if not(5<X<2394 and 5<Y<2394): continue
            x,y=int(round(X)),int(round(Y)); yy,xx=np.mgrid[y-2:y+3,x-2:x+3]; dx,dy=xx-X,yy-Y; u=-dx*np.sin(pa)+dy*np.cos(pa); v=dx*np.cos(pa)+dy*np.sin(pa); b=np.exp(-4*np.log(2)*((u/A)**2+(v/B_)**2)); r[i]=float((im[y-2:y+3,x-2:x+3]*b).sum()/(b*b).sum())
        k=sorted(r,key=lambda i:-S[i]['flux'])[:4]; m=abs(np.median([r[i]/S[i]['flux'] for i in k])-1)
        if best is None or m<best[0]: best=(m,r)
    out[a]=(best[1],sig,warn)
    for z in glob.glob(p+'*'): os.remove(z)
json.dump({a:[{str(i):v for i,v in out[a][0].items()},float(out[a][1])] for a in out},open('/tmp/w678/fbps_'+n+'_'+'-'.join(sys.argv[3:])+'.json','w'))
k=n.split('_'); nm=11.3e-3*(4/int(k[1])/int(k[2]))**.5
print(n,'noise mJy',nm*1e3)
for a,(r,sig,w) in out.items():
    t=[]
    for lo,hi in((10,20),(20,50),(50,200),(200,1e9)):
        I=[i for i in r if lo<=S[i]['flux']/nm<hi]
        if I: t.append(f"S/N {lo}-{hi:.0f} n{len(I)}: ratio {np.median([r[i]/S[i]['flux'] for i in I]):.3f} loss/noise {np.median([(S[i]['flux']-r[i])/nm for i in I]):.1f}")
    print(' ',a,'resid/noise',round(float(sig/nm),2),t,w)
