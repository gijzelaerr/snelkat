"""usage: x690.py <case> <root>; PYTHONPATH picks the tree"""
import sys, os, shutil, subprocess, json, traceback
from pathlib import Path
T=os.environ['TREE']; sys.path[:0]=[T+'/python',T+'/tests']
import numpy as np
import snel; assert snel.__file__.startswith(T), snel.__file__
from snel import core_ms, core_ms_write, core_writeback, applycal
case,root=sys.argv[1],Path(sys.argv[2]); root.mkdir(parents=True,exist_ok=True); ms=root/'x.ms'
def report(ms):
    for c in ('CORRECTED_DATA','FLAG','WEIGHT'):
        try:
            with core_ms.open_table(ms) as t: t.getcol(c); print('   ',c,'readable')
        except Exception as e: print('   ',c,type(e).__name__,str(e)[:230])
from test_w2_commands import cli, write_config, make_ms
if case=='killchild':
    cfg=sys.argv[3]; n=0; put=core_writeback.WriteBack._put
    def w(self,name,start,v):
        global n
        put(self,name,start,v); n+=1
        if n==3: os._exit(9)
    core_writeback.WriteBack._put=w
    cli('apply',cfg,ms)
elif case=='rerun':
    make_ms(ms); cfg=write_config(root,"data: {chunk_rows: 20}\n"); cli('calibrate',cfg,ms)
    r=subprocess.run([sys.executable,__file__,'killchild',str(root),str(cfg)]); print('child exit',r.returncode); report(ms)
    from snel import core_cli
    for args in (['apply',str(cfg),str(ms)],['apply',str(cfg),str(ms),'--force','apply']):
        r=subprocess.run([sys.executable,'-c','import sys; from snel.core_cli import main; sys.exit(main(sys.argv[1:]))',*args],env={**os.environ,'PYTHONPATH':T+'/python'},capture_output=True,text=True); print(args[3:],'exit',r.returncode,(r.stderr+r.stdout)[-700:])
        report(ms)
    try:
        j=core_writeback.read_journal(ms); print('journal',j['state'],j['flag_backup']); core_writeback.restore_flags(ms,j['flag_backup']); print('restore_flags ok')
    except BaseException as e: print('restore_flags',type(e).__name__,str(e)[:300])
    report(ms)
elif case in('early','dcomplex','fused','oom'):
    from test_apply_session_646 import _complex_store, c4b
    c4b.make_ms(ms); tab=c4b.two_field(ms)
    if case=='early':
        puts=[];put=core_writeback.WriteBack._put
        core_writeback.WriteBack._put=lambda s,*a:(puts.append(a[0]),put(s,*a))
        old=applycal._compute_chunk
        def bad(*a): raise MemoryError('before any put')
        applycal._compute_chunk=bad
        try: applycal.applycal(ms,[tab],chunk_rows=13)
        except BaseException as e: print('raised',type(e).__name__,'puts',puts)
        report(ms)
    if case=='dcomplex':
        with core_ms_write.open_table(ms,readonly=False) as t:
            d=t.getcol('DATA').astype('c16')
            from snel.core_ms_write import makearrcoldesc
            t.addcols(makearrcoldesc('CORRECTED_DATA',0j,ndim=2,valuetype='dcomplex') )
            t.putcol('CORRECTED_DATA',d)
        try: applycal.applycal(ms,[tab],chunk_rows=13); print('apply ok')
        except BaseException as e: print('raised',type(e).__name__,str(e)[:400])
        report(ms)
