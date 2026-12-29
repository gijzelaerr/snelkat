# SPDX-License-Identifier: MIT
"""M24. Synthetic NPZ files, public calls only. No input file required."""
from pathlib import Path
from datetime import date
from tempfile import TemporaryDirectory
from zipfile import ZipFile


def one(label, fn, *args, **kw):
    try:
        result = fn(*args, **kw)
        print(label, result)
    except BaseException as e:
        print(label, type(e).__name__, str(e))


def describe(data):
    for key, v in data.items():
        print(key, type(v).__name__, v.shape, v.dtype if not v.dtype.names else v.dtype.names,
              v.tolist() if v.size < 5 and key not in ('Sols', 'Extra') else '-')


def main(d):
    import numpy as np
    import snel
    from snel.formats import killms as k

    print('K API', snel.__version__, np.__version__)
    for fn in [k.make_sols, k.sols_dtype, k.write, k.read, k.merge, k.summary, k.normalise_to_antenna0]:
        one('args', fn)
    one('pos', k.write, *([None] * 6))
    print('catalogue', k.CLUSTERCAT_DTYPE, 'sols', k.sols_dtype(2, 3, 4))
    g = (np.arange(16).reshape(2, 1, 2, 1, 2, 2) + 1j) / 3
    s = k.make_sols([9, 2], 4, g, stats=[1, 2, 3, 4])
    print('K make', type(s).__name__, s.dtype, s.t0.tolist(), s.t1.tolist(),
          s.G.tobytes() == g.astype('c8').tobytes(), s.Stats[0, 0, 0].tolist(),
          k.make_sols(0, 0, g).Stats.sum())
    print('K all stats', s.Stats.tobytes() == np.broadcast_to(
        np.arange(1, 5, dtype='f4'), s.Stats.shape).tobytes(),
        k.make_sols(0, 0, g, None).Stats.tobytes() == np.zeros_like(s.Stats).tobytes())
    print('K kwargs', k.make_sols(t0=1, t1=2, gains=g).t0.tolist(),
          k.sols_dtype(nchan=1, nant=2, ndir=1) == s.dtype)
    one('list', lambda: k.make_sols(1, 2, g.tolist()).G.shape)
    for shape in [(2, 1, 3), (2, 1, 3, 1, 1, 1), (2, 1, 3, 1, 2, 3)]:
        one(str(shape), lambda: k.make_sols(1, 2, np.ones(shape)).G.shape)
    cat = np.zeros(1, k.CLUSTERCAT_DTYPE)
    cat['Name'], cat['ra'], cat['Cluster'] = b'd', 0.125, 9
    p = d / 'm.npz'
    args = (s, ['a', 'ab'], cat, [[10, 12]])
    result = k.write(str(p), *args)
    print('K default', type(result).__name__, result == p)
    print('K mapping', type(k.read(p)).__name__)
    with np.load(p, allow_pickle=False) as z:
        print('K record bytes', s.dtype == z['Sols'].dtype, s.shape == z['Sols'].shape,
              s.tobytes() == z['Sols'].tobytes())
    with ZipFile(p) as z:
        print('zip', [(v.filename, v.compress_type) for v in z.infolist()])
    a = k.read(p)
    describe(a)
    print('summary', k.summary(a))
    one('second write', lambda: k.write(p, *args, ms_name='again').name)
    print('overwrite', str(k.read(p)['MSName']))
    q = d / 'other.npz'
    sub = np.array([(3.5,)], dtype=[('flux', 'f4')])
    k.write(q, s, [b'zz'], cat, np.array([[1, 2]], dtype='f4'),
            beam_times=[1, 2], model_name='model', ms_name='x.ms', ms_time0=7, source_cat_sub=sub)
    print('K options')
    b = k.read(q)
    describe(b)
    print('summary', k.summary(b))
    one('sky_model', k.write, d / 'sky.npz', *args, sky_model=sub)

    def explicit():
        path = d / 'numeric.npz'
        k.write(path, *args, ms_name=42, model_name=b'K', beam_times=None, source_cat_sub=None)
        a = k.read(path)
        return [(key, str(a[key].dtype), a[key].tolist()) for key in ['MSName', 'ModelName', 'BeamTimes', 'SourceCatSub']]
    one('explicit', explicit)
    one('masked_sols', k.write, d / 'mask.npz', *args, masked_sols=0)
    one('no extension', lambda: k.write(d / 'raw', *args).name)
    print('raw files', sorted(f.name for f in d.glob('raw*')))
    one('subdir', lambda: k.write(d / 'sub' / 'v.npz', *args).name)

    def odd():
        k.write(d / 'odd.npz', np.arange(2), [5, 7], sub, [1, 2])
        describe(k.read(d / 'odd.npz'))
    one('odd', odd)
    one('summary missing', k.summary, {'Sols': s})
    one('summary none', k.summary, {})
    one('summary no view', k.summary, dict(Sols=np.asarray(s)))
    one('summary count', k.summary, dict(Sols=s, ClusterCat=np.repeat(cat, 3)))
    one('summary bytes', k.summary, dict(Sols=s, StationNames=np.array([b'x']), ClusterCat=cat, Other=1))
    for name, fields in [('partial', dict(other=np.arange(3), extra=cat)),
                         ('records', dict(Sols=s, Extra=s, StationNames=np.array([b'x']))),
                         ('objects', dict(Sols=s, meta=np.array({'key':[1, 2]}, dtype=object))),
                         ('objArray', dict(names=np.array(['abc', None], dtype=object))),
                         ('object-date', dict(meta=np.array([date(2001, 2, 3)], dtype=object))),
                         ('nested', dict(SkyModel=np.array({'cat': cat}, dtype=object))),
                         ('numbers', dict(Sols=np.arange(2)))]:
        f = d / (name + '.npz')
        np.savez_compressed(f, **fields)
        print('K read', name)
        one('end', lambda: describe(k.read(f)))
    f = d / 'extra.npz'
    np.savez(f, Sols=s)
    with ZipFile(f, 'a') as z:
        z.writestr('info.txt', 'notes')
    one('non-array member', lambda: list(k.read(f)))
    one('plain npy', lambda: (np.save(d / 'one.npy', s), list(k.read(d / 'one.npy'))))
    one('no pickle option', k.read, p, allow_pickle=True)
    one('object writer', lambda: k.write(d / 'obj.npz', s, ['a'], np.array([None], dtype=object), [[2, 3]]).name)
    one('object sub', lambda: k.write(d / 'sub.npz', *args, source_cat_sub=np.array([None], dtype=object)).name)
    one('object sols', lambda: k.write(d / 'sol.npz', np.array([None], dtype=object), *args[1:]).name)
    print('refused files', [f.name for f in [d / 'obj.npz', d / 'sub.npz', d / 'sol.npz'] if f.exists()])
    if (d / 'obj.npz').exists():
        with np.load(d / 'obj.npz', allow_pickle=False) as z:
            one('object member', lambda: z['SkyModel'].dtype)
    f = d / 'nested.npz'
    np.savez(f, **{'dir/z': np.arange(1), 'a.b': np.arange(2)})
    one('paths', lambda:list(k.read(f)))
    with ZipFile(f, 'a') as z:
        z.writestr('bare', z.read('a.b.npy'))
    one('bare', lambda:list(k.read(f)))


if __name__ == '__main__':
    try:
        with TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            main(Path(tmp))
    except BaseException as exc:
        print('STOP', type(exc).__name__, str(exc))
        raise SystemExit(1) from None
