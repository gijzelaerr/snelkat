import sys,os,shutil,subprocess
from pathlib import Path
T=os.environ['TREE']; sys.path[:0]=[T+'/python',T+'/tests']
from snel import core_ms
from test_w2_commands import cli, write_config, make_ms
case,root=sys.argv[1],Path(sys.argv[2]); shutil.rmtree(root,ignore_errors=True); root.mkdir(parents=True)
ms=root/'x.ms'; make_ms(ms); base="data: {chunk_rows: 20}\n"; cfg=write_config(root,base)
RUN='import sys; from snel.core_cli import main; sys.exit(main(sys.argv[1:]))'
KILL='''import os,sys,signal
from snel import core_writeback as c
at=int(sys.argv.pop(1)); how=sys.argv.pop(1); n=0; put=c.WriteBack._put
def w(s,*a):
    global n
    put(s,*a); n+=1
    if n==at:
        if how=='int': os.kill(os.getpid(),signal.SIGINT)
        else: os._exit(9)
c.WriteBack._put=w
from snel.core_cli import main; sys.exit(main(sys.argv[1:]))'''
env={**os.environ,'PYTHONPATH':T+'/python'}
def go(*a,kill=None,how='kill'):
    pre=[sys.executable,'-c',KILL,str(kill),how] if kill else [sys.executable,'-c',RUN]
    r=subprocess.run(pre+[str(x) for x in a],env=env,capture_output=True,text=True)
    last=[l for l in r.stderr.splitlines() if 'failed' in l or 'refused' in l.lower() or 'PENDING' in l or 'rror' in l]
    print('  ',a[0],*[x for x in a[3:]],f'kill@{kill} {how}' if kill else '','-> exit',r.returncode,(last or [''])[-1][:330],flush=True); return r.returncode
def read(m):
    try:
        with core_ms.open_table(m) as t: return {c:t.getcol(c).tobytes() for c in('CORRECTED_DATA','FLAG','WEIGHT','DATA')}
    except Exception as e: return str(e)[:150]
def control(c2,*stages):
    r=root/'ctl'; r.mkdir(); make_ms(r/'x.ms'); k=write_config(r,c2)
    for s in stages: subprocess.run([sys.executable,'-c',RUN,s,str(k),str(r/'x.ms')],env=env,capture_output=True,check=True)
    return read(r/'x.ms')
def same(c2=base,*stages):
    a,b=read(ms),control(c2,*(stages or('calibrate','apply'))); print('   final:',a if isinstance(a,str) else {k:a[k]==b[k] for k in a})
print(case); cli('calibrate',cfg,ms)
if case=='sigint': go('apply',cfg,ms,kill=3,how='int'); go('apply',cfg,ms); same()
if case=='twice':
    go('apply',cfg,ms,kill=3)
    for k in(1,2,3,4,5,6): go('apply',cfg,ms,kill=k)
    go('apply',cfg,ms); same()
if case=='force': go('apply',cfg,ms,kill=3); go('apply',cfg,ms,'--force'); same()
if case=='newconfig':
    go('apply',cfg,ms,kill=3); c2=base.replace('20','16')+"apply: {calwt: true}\n"; cfg=write_config(root,c2); go('apply',cfg,ms); same(c2)
if case=='recal': go('apply',cfg,ms,kill=3); go('calibrate',cfg,ms,'--force'); go('apply',cfg,ms); same()
if case=='norundir':
    go('apply',cfg,ms,kill=3); shutil.rmtree(root/'x.ms.snel-run'); go('calibrate',cfg,ms); go('apply',cfg,ms); same()
if case=='run': go('apply',cfg,ms,kill=3); go('run',cfg,ms,'--stages','apply'); same()
if case=='moved':
    go('apply',cfg,ms,kill=3)
    for p in list(root.glob('x.ms*')): p.rename(root/p.name.replace('x.ms','y.ms'))
    ms=root/'y.ms'; go('apply',cfg,ms); same()
if case=='chunk': go('apply',cfg,ms,kill=3); cfg=write_config(root,"data: {chunk_rows: 7}\n"); go('apply',cfg,ms); same()

REST="import sys; from snel import core_writeback as c; j=c.read_journal(sys.argv[1]); print(c.restore_flags(sys.argv[1], j['flag_backup']))"
def restore():
    r=subprocess.run([sys.executable,'-c',REST,str(ms)],env=env,capture_output=True,text=True); print('   restore_flags exit',r.returncode,r.stderr[-250:])
if case=='lost+restore':
    go('apply',cfg,ms,kill=3); shutil.rmtree(root/'x.ms.snel-run'); restore(); go('calibrate',cfg,ms); go('apply',cfg,ms); same()
if case=='newconfig+restore':
    go('apply',cfg,ms,kill=3); c2=base+"apply: {calwt: true}\n"; cfg=write_config(root,c2); restore(); go('apply',cfg,ms); same(c2)
if case=='upgrade':
    go('apply',cfg,ms,kill=3)
    import json,re
    p=root/'x.ms.snel-run'/'state.json'; s=json.loads(p.read_text()); print('   ',{k:{a:b for a,b in v.items() if 'ver' in a or a=='snelkat'} for k,v in s['stages'].items()})
    for v in s['stages'].values(): v.setdefault('code',{})['snelkat']='0.6.0'
    p.write_text(json.dumps(s)); go('calibrate',cfg,ms); go('apply',cfg,ms); go('run',cfg,ms); same()
if case=='calconfig':
    go('apply',cfg,ms,kill=3); t=cfg.read_text().replace('solint: 4','solint: 2'); cfg.write_text(t); go('calibrate',cfg,ms); go('apply',cfg,ms); print('   final',read(ms) if isinstance(read(ms),str) else 'readable')
if case=='runall':
    go('run',cfg,ms,kill=9); go('run',cfg,ms); print('   final',read(ms) if isinstance(read(ms),str) else 'readable')
