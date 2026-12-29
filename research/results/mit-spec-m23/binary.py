# SPDX-License-Identifier: MIT
"""M23 public I/O probe. Run from the export root, isolated, warnings off."""
import sys
sys.stdout.reconfigure(errors="backslashreplace")


def show(label, fn, *args, **kwargs):
    try:
        v = fn(*args, **kwargs)
        print(label, ascii(v))
        return v
    except BaseException as e:
        print(label, type(e).__name__, ascii(str(e)))


def probe():
    import io
    import pickle
    import collections
    import numpy as np
    from snel.formats import sky as s
    np.set_printoptions(precision=17)
    a = s.Source("x",1.,-.3,2.,freq0=2.,spi=(1.,),extra={"cluster":"3"})
    b = s.Source("y",1.2,-.1,-1.)
    c = (1.,-.3)
    for n,src in enumerate(([],[a,b],[a,a],[s.Source("é",0,0,1)],[s.Source("X"*210,0,0,1)],[s.Source("",0,0,1)])):
        show("cat"+str(n),s.clustercat_from_sources,src,c)
    for val in ([2,2],[5,3],[2],["a","b"],3,1.2,False):
        show("arg"+str(val),s.clustercat_from_sources,[a,b],c,val)
    for key in ("clusters","cluster","freq","frequency","freq0"):
        show(key,s.clustercat_from_sources,[a,b],c,**{key:3})
    cat = s.clustercat_from_sources([a,b],c)
    good = {"Type":"HMP","Comp":{(1,2):np.arange(3.)},"RefFreq":np.float64(1e9)}
    full = {**good,"ModelShape":np.array([1,2,3,4]), "Other":4,"ListScales":[0,1],"DicoSMStacked":{}}
    for n,d in enumerate([good,full,{},{"ModelShape":None},{"Comp":None},{"RefFreq":"3.5","Type":b"SSD","Comp":[1,2]},
                          {"Comp":3},{"ModelShape":(1.9,"3")},{"RefFreq":[1,2]},{2:1,"a":2}, {"RefFreq":None}, []]):
        show("sum"+str(n),s.dicomodel_summary,d)
    for i in range(6):
        show("protocol"+str(i),s.restricted_load,io.BytesIO(pickle.dumps(good,protocol=i)))
    for v in [collections.OrderedDict(a=1),3,{"a":1},np.arange(2),complex(2,3), [1,2], b"ok",{"a":set()}]:
        show("stream",s.restricted_load,io.BytesIO(pickle.dumps(v,protocol=4)))
    show("bad",s.restricted_load,io.BytesIO(b"wrong"))
    show("end",s.restricted_load,io.BytesIO(pickle.dumps(2)+b"tail"))
    show("legacy",s.restricted_load,io.BytesIO(b"S'\\xff'\n."))
    show("class",lambda:s.RestrictedUnpickler(io.BytesIO(pickle.dumps(good))).load())
    from pathlib import Path
    from tempfile import TemporaryDirectory
    with TemporaryDirectory(dir=Path(__file__).resolve().parent) as root:
        folder = Path(root)
        p = folder / "test.npy"
        for n,r in enumerate([cat,np.zeros(2),np.zeros(2,[("ra","f8"),("dec","f8")]),
                              np.zeros((2,2),cat.dtype),np.zeros(2,[(k,"f4") for k in cat.dtype.names]),
                              np.zeros(1,cat.dtype.descr+[("extra","u1")]),np.zeros(1, [("ID","i4"),("x","f8")]),
                              np.array([1],object), np.zeros(1,[("o",object)]),np.zeros(1,[("Name","S30"),("ra","f8"),("dec","f8"),("SumI","f8"),("Cluster","i8")])]):
            np.save(p,r)
            orig = p.read_bytes()
            def check_read():
                out = s.read_clustercat(p)
                return type(out).__name__, out.dtype.descr, out.shape, out.tobytes() == r.tobytes()
            show("read"+str(n),check_read)
            def check_write():
                ret = s.write_clustercat(p,r)
                return ret,p.read_bytes()==orig,np.load(p,allow_pickle=False).dtype.descr
            show("write"+str(n),check_write)
        show("tuple",s.write_clustercat,p,[("a",1.,-.5,3.,2,0.,0.)])
        show("tuplesaved",lambda:np.load(p,allow_pickle=False))
        show("noext",s.write_clustercat,folder/"other",cat)
        print("paths",sorted(f.name for f in folder.iterdir()))
        for n,d in enumerate([good,full,{},{"Comp":None},1,[],{"x":"foo.npy"},np.ones(3),collections.OrderedDict(a=1)]):
            p.write_bytes(pickle.dumps(d,protocol=4))
            show("load"+str(n),s.load_dicomodel,p)
        np.savez(folder/"z.npz",ClusterCat=cat)
        def record():
            with s.read_clustercat(folder/"z.npz") as z:
                return type(z).__name__,z.files
        show("npz",record)
        for n,d in enumerate([{"Comp":{"path":"anything.npy"}},{"Type":"SSD","DicoSMStacked":{1:{"Comp":[1,2]}}},{"Type":"SSD","ListScales":[1,2]}]):
            p.write_bytes(pickle.dumps(d))
            show("other"+str(n),s.load_dicomodel,p)
            show("summary"+str(n),s.dicomodel_summary,d)


try:
    probe()
except BaseException as exc:
    print("STOP", type(exc).__name__, ascii(str(exc)))
    sys.exit(1)


# Recorded stdout from snelkat 0.7.0. See the note for normalization.
#> cat0 array([],
#>       dtype=[('Name', 'S200'), ('ra', '<f8'), ('dec', '<f8'), ('SumI', '<f8'), ('Cluster', '<i8'), ('l', '<f8'), ('m', '<f8')])
#> cat1 array([(b'x', 1. , -0.3,  2., 0, 0.                 , 0.                ),
#>        (b'y', 1.2, -0.1, -1., 1, 0.19767681165408382, 0.1928080308678921)],
#>       dtype=[('Name', 'S200'), ('ra', '<f8'), ('dec', '<f8'), ('SumI', '<f8'), ('Cluster', '<i8'), ('l', '<f8'), ('m', '<f8')])
#> cat2 array([(b'x', 1., -0.3, 2., 0, 0., 0.), (b'x', 1., -0.3, 2., 1, 0., 0.)],
#>       dtype=[('Name', 'S200'), ('ra', '<f8'), ('dec', '<f8'), ('SumI', '<f8'), ('Cluster', '<i8'), ('l', '<f8'), ('m', '<f8')])
#> cat3 array([(b'\xc3\xa9', 0., 0., 1., 0, -0.8414709848078965, 0.15967024908975094)],
#>       dtype=[('Name', 'S200'), ('ra', '<f8'), ('dec', '<f8'), ('SumI', '<f8'), ('Cluster', '<i8'), ('l', '<f8'), ('m', '<f8')])
#> cat4 array([(b'XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX', 0., 0., 1., 0, -0.8414709848078965, 0.15967024908975094)],
#>       dtype=[('Name', 'S200'), ('ra', '<f8'), ('dec', '<f8'), ('SumI', '<f8'), ('Cluster', '<i8'), ('l', '<f8'), ('m', '<f8')])
#> cat5 array([(b'', 0., 0., 1., 0, -0.8414709848078965, 0.15967024908975094)],
#>       dtype=[('Name', 'S200'), ('ra', '<f8'), ('dec', '<f8'), ('SumI', '<f8'), ('Cluster', '<i8'), ('l', '<f8'), ('m', '<f8')])
#> arg[2, 2] array([(b'x', 1. , -0.3,  2., 2, 0.                 , 0.                ),
#>        (b'y', 1.2, -0.1, -1., 2, 0.19767681165408382, 0.1928080308678921)],
#>       dtype=[('Name', 'S200'), ('ra', '<f8'), ('dec', '<f8'), ('SumI', '<f8'), ('Cluster', '<i8'), ('l', '<f8'), ('m', '<f8')])
#> arg[5, 3] array([(b'x', 1. , -0.3,  2., 5, 0.                 , 0.                ),
#>        (b'y', 1.2, -0.1, -1., 3, 0.19767681165408382, 0.1928080308678921)],
#>       dtype=[('Name', 'S200'), ('ra', '<f8'), ('dec', '<f8'), ('SumI', '<f8'), ('Cluster', '<i8'), ('l', '<f8'), ('m', '<f8')])
#> arg[2] array([(b'x', 1. , -0.3,  2., 2, 0.                 , 0.                ),
#>        (b'y', 1.2, -0.1, -1., 2, 0.19767681165408382, 0.1928080308678921)],
#>       dtype=[('Name', 'S200'), ('ra', '<f8'), ('dec', '<f8'), ('SumI', '<f8'), ('Cluster', '<i8'), ('l', '<f8'), ('m', '<f8')])
#> arg['a', 'b'] ValueError "invalid literal for int() with base 10: 'a'"
#> arg3 array([(b'x', 1. , -0.3,  2., 3, 0.                 , 0.                ),
#>        (b'y', 1.2, -0.1, -1., 3, 0.19767681165408382, 0.1928080308678921)],
#>       dtype=[('Name', 'S200'), ('ra', '<f8'), ('dec', '<f8'), ('SumI', '<f8'), ('Cluster', '<i8'), ('l', '<f8'), ('m', '<f8')])
#> arg1.2 array([(b'x', 1. , -0.3,  2., 1, 0.                 , 0.                ),
#>        (b'y', 1.2, -0.1, -1., 1, 0.19767681165408382, 0.1928080308678921)],
#>       dtype=[('Name', 'S200'), ('ra', '<f8'), ('dec', '<f8'), ('SumI', '<f8'), ('Cluster', '<i8'), ('l', '<f8'), ('m', '<f8')])
#> argFalse array([(b'x', 1. , -0.3,  2., 0, 0.                 , 0.                ),
#>        (b'y', 1.2, -0.1, -1., 0, 0.19767681165408382, 0.1928080308678921)],
#>       dtype=[('Name', 'S200'), ('ra', '<f8'), ('dec', '<f8'), ('SumI', '<f8'), ('Cluster', '<i8'), ('l', '<f8'), ('m', '<f8')])
#> clusters TypeError "clustercat_from_sources() got an unexpected keyword argument 'clusters'"
#> cluster array([(b'x', 1. , -0.3,  2., 3, 0.                 , 0.                ),
#>        (b'y', 1.2, -0.1, -1., 3, 0.19767681165408382, 0.1928080308678921)],
#>       dtype=[('Name', 'S200'), ('ra', '<f8'), ('dec', '<f8'), ('SumI', '<f8'), ('Cluster', '<i8'), ('l', '<f8'), ('m', '<f8')])
#> freq TypeError "clustercat_from_sources() got an unexpected keyword argument 'freq'"
#> frequency TypeError "clustercat_from_sources() got an unexpected keyword argument 'frequency'"
#> freq0 TypeError "clustercat_from_sources() got an unexpected keyword argument 'freq0'"
#> sum0 {'type': 'HMP', 'ref_freq': 1000000000.0, 'model_shape': [], 'components': 1, 'keys': ['Comp', 'RefFreq', 'Type']}
#> sum1 {'type': 'HMP', 'ref_freq': 1000000000.0, 'model_shape': [1, 2, 3, 4], 'components': 1, 'keys': ['Comp', 'DicoSMStacked', 'ListScales', 'ModelShape', 'Other', 'RefFreq', 'Type']}
#> sum2 {'type': None, 'ref_freq': None, 'model_shape': [], 'components': 0, 'keys': []}
#> sum3 TypeError "'NoneType' object is not iterable"
#> sum4 TypeError "object of type 'NoneType' has no len()"
#> sum5 {'type': b'SSD', 'ref_freq': 3.5, 'model_shape': [], 'components': 2, 'keys': ['Comp', 'RefFreq', 'Type']}
#> sum6 TypeError "object of type 'int' has no len()"
#> sum7 {'type': None, 'ref_freq': None, 'model_shape': [1, 3], 'components': 0, 'keys': ['ModelShape']}
#> sum8 TypeError "float() argument must be a string or a real number, not 'list'"
#> sum9 {'type': None, 'ref_freq': None, 'model_shape': [], 'components': 0, 'keys': ['2', 'a']}
#> sum10 TypeError "float() argument must be a string or a real number, not 'NoneType'"
#> sum11 AttributeError "'list' object has no attribute 'get'"
#> protocol0 UnpicklingError 'global _codecs.encode is not allowed'
#> protocol1 UnpicklingError 'global _codecs.encode is not allowed'
#> protocol2 UnpicklingError 'global _codecs.encode is not allowed'
#> protocol3 {'Type': 'HMP', 'Comp': {(1, 2): array([0., 1., 2.])}, 'RefFreq': np.float64(1000000000.0)}
#> protocol4 {'Type': 'HMP', 'Comp': {(1, 2): array([0., 1., 2.])}, 'RefFreq': np.float64(1000000000.0)}
#> protocol5 UnpicklingError 'global numpy._core.numeric._frombuffer is not allowed'
#> stream OrderedDict({'a': 1})
#> stream 3
#> stream {'a': 1}
#> stream array([0, 1])
#> stream UnpicklingError 'global builtins.complex is not allowed'
#> stream [1, 2]
#> stream b'ok'
#> stream {'a': set()}
#> bad UnpicklingError "invalid load key, 'w'."
#> end 2
#> legacy UnicodeDecodeError "'ascii' codec can't decode byte 0xff in position 0: ordinal not in range(128)"
#> class {'Type': 'HMP', 'Comp': {(1, 2): array([0., 1., 2.])}, 'RefFreq': np.float64(1000000000.0)}
#> read0 ('ndarray', [('Name', '|S200'), ('ra', '<f8'), ('dec', '<f8'), ('SumI', '<f8'), ('Cluster', '<i8'), ('l', '<f8'), ('m', '<f8')], (2,), True)
#> write0 (None, True, [('Name', '|S200'), ('ra', '<f8'), ('dec', '<f8'), ('SumI', '<f8'), ('Cluster', '<i8'), ('l', '<f8'), ('m', '<f8')])
#> read1 ('ndarray', [('', '<f8')], (2,), True)
#> write1 ValueError 'a cluster catalogue is a record array'
#> read2 ('ndarray', [('ra', '<f8'), ('dec', '<f8')], (2,), True)
#> write2 (None, True, [('ra', '<f8'), ('dec', '<f8')])
#> read3 ('ndarray', [('Name', '|S200'), ('ra', '<f8'), ('dec', '<f8'), ('SumI', '<f8'), ('Cluster', '<i8'), ('l', '<f8'), ('m', '<f8')], (2, 2), True)
#> write3 (None, True, [('Name', '|S200'), ('ra', '<f8'), ('dec', '<f8'), ('SumI', '<f8'), ('Cluster', '<i8'), ('l', '<f8'), ('m', '<f8')])
#> read4 ('ndarray', [('Name', '<f4'), ('ra', '<f4'), ('dec', '<f4'), ('SumI', '<f4'), ('Cluster', '<f4'), ('l', '<f4'), ('m', '<f4')], (2,), True)
#> write4 (None, True, [('Name', '<f4'), ('ra', '<f4'), ('dec', '<f4'), ('SumI', '<f4'), ('Cluster', '<f4'), ('l', '<f4'), ('m', '<f4')])
#> read5 ('ndarray', [('Name', '|S200'), ('ra', '<f8'), ('dec', '<f8'), ('SumI', '<f8'), ('Cluster', '<i8'), ('l', '<f8'), ('m', '<f8'), ('extra', '|u1')], (1,), True)
#> write5 (None, True, [('Name', '|S200'), ('ra', '<f8'), ('dec', '<f8'), ('SumI', '<f8'), ('Cluster', '<i8'), ('l', '<f8'), ('m', '<f8'), ('extra', '|u1')])
#> read6 ('ndarray', [('ID', '<i4'), ('x', '<f8')], (1,), True)
#> write6 (None, True, [('ID', '<i4'), ('x', '<f8')])
#> read7 ValueError 'Object arrays cannot be loaded when allow_pickle=False'
#> write7 ValueError 'a cluster catalogue is a record array'
#> read8 ValueError 'Object arrays cannot be loaded when allow_pickle=False'
#> write8 ValueError 'Object arrays cannot be saved when allow_pickle=False'
#> read9 ('ndarray', [('Name', '|S30'), ('ra', '<f8'), ('dec', '<f8'), ('SumI', '<f8'), ('Cluster', '<i8')], (1,), True)
#> write9 (None, True, [('Name', '|S30'), ('ra', '<f8'), ('dec', '<f8'), ('SumI', '<f8'), ('Cluster', '<i8')])
#> tuple ValueError 'a cluster catalogue is a record array'
#> tuplesaved array([(b'', 0., 0., 0., 0)],
#>       dtype=[('Name', 'S30'), ('ra', '<f8'), ('dec', '<f8'), ('SumI', '<f8'), ('Cluster', '<i8')])
#> noext None
#> paths ['other', 'test.npy']
#> load0 {'Type': 'HMP', 'Comp': {(1, 2): array([0., 1., 2.])}, 'RefFreq': np.float64(1000000000.0)}
#> load1 {'Type': 'HMP', 'Comp': {(1, 2): array([0., 1., 2.])}, 'RefFreq': np.float64(1000000000.0), 'ModelShape': array([1, 2, 3, 4]), 'Other': 4, 'ListScales': [0, 1], 'DicoSMStacked': {}}
#> load2 {}
#> load3 {'Comp': None}
#> load4 1
#> load5 []
#> load6 {'x': 'foo.npy'}
#> load7 array([1., 1., 1.])
#> load8 OrderedDict({'a': 1})
#> npz ('NpzFile', ['ClusterCat'])
#> other0 {'Comp': {'path': 'anything.npy'}}
#> summary0 {'type': None, 'ref_freq': None, 'model_shape': [], 'components': 1, 'keys': ['Comp']}
#> other1 {'Type': 'SSD', 'DicoSMStacked': {1: {'Comp': [1, 2]}}}
#> summary1 {'type': 'SSD', 'ref_freq': None, 'model_shape': [], 'components': 0, 'keys': ['DicoSMStacked', 'Type']}
#> other2 {'Type': 'SSD', 'ListScales': [1, 2]}
#> summary2 {'type': 'SSD', 'ref_freq': None, 'model_shape': [], 'components': 0, 'keys': ['ListScales', 'Type']}
