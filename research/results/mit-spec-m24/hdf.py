# SPDX-License-Identifier: MIT
"""M24. Run 'losoto' alone or 'cross' with snelkat and h5py together.

The cross run asks the independent LoSoTo interpreter for a reference
and a readback. Synthetic HDF5 data live only for the duration of the run.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import subprocess
import sys

LOSOTO = r'D:\rang\tmp\bbox2\Scripts\python.exe'


def digest(x):
    return hashlib.sha256(x.tobytes()).hexdigest()


def same(a, b):
    return a.dtype == b.dtype and a.shape == b.shape and a.tobytes() == b.tobytes()


def values(np, extended=False):
    r = np.random.default_rng(4)
    shape = (2, 3, 2, 1, 2)
    amp = 1 + 0.1 * r.random(shape)
    ph = r.uniform(-3, 3, shape)
    w = np.ones(shape)
    pos = np.zeros((2, 3))
    sky = np.zeros(2)
    if extended:
        w.flat[:4] = [0, 0.1, 0.75, 1]
        pos[1] = [0.123456789, -3.25, 1e6 + 0.02]
        sky[:] = [1.23456789, -0.625]
    axes = ['time', 'freq', 'ant', 'dir', 'pol']
    grid = [np.array([1., 2.]), np.array([1e9, 2e9, 3e9]), ['m000', 'm001'], ['pointing'], ['XX', 'YY']]
    return axes, grid, pos, sky, amp, ph, w


def attr(x):
    if isinstance(x, bytes):
        return repr(bytes(x))
    if hasattr(x, 'item'):
        return repr(x.item())
    return str(x)


def layout(p):
    import h5py
    import numpy as np

    def dump(n, x):
        at = ' '.join(k + '=' + attr(v) for k, v in x.attrs.items())
        print(n, at)
        if isinstance(x, h5py.Dataset):
            ty = x.id.get_type()
            print(' ', x.shape, x.maxshape, x.chunks, x.compression, x.dtype,
                  'pad=' + str(ty.get_strpad()) if x.dtype.kind == 'S' else '',
                  x[...].tolist() if x.size < 10 else digest(x[...]))
            if x.dtype.names:
                for key in x.dtype.names:
                    print('  field', key, digest(x[key]))
            elif not x.dtype.hasobject and x.size < 10:
                print('  bytes', digest(x[...]))
    with h5py.File(p, 'r') as f:
        print('H layout', p.name, 'NULLTERM', h5py.h5t.STR_NULLTERM, 'NULLPAD', h5py.h5t.STR_NULLPAD)
        dump('/', f)
        f.visititems(dump)
        print('H compare axes', [same(f['sol000/amplitude000/' + a][...],
                                      f['sol000/phase000/' + a][...]) for a in values(np)[0]])


def reference(p):
    from losoto.h5parm import h5parm
    import numpy as np
    axes, grid, pos, sky, amp, ph, w = values(np, True)
    h = h5parm(str(p), readonly=False)
    try:
        s = h.makeSolset('sol000')
        s.obj.antenna.append(list(zip(grid[2], pos.astype('f4'))))
        s.obj.source.append([('pointing', sky.astype('f4'))])
        for kind, v in [('amplitude', amp), ('phase', ph)]:
            s.makeSoltab(kind, axesNames=axes, axesVals=grid, vals=v, weights=w)
    finally:
        h.close()
    layout(p)


def oracle(p, extended):
    import numpy as np
    from losoto.h5parm import h5parm
    axes, grid, pos, sky, amp, ph, w = values(np, extended)
    h = h5parm(str(p), readonly=True)
    try:
        s = h.getSolset('sol000')
        print('L read', p.name, h.getSolsetNames(), s.getSoltabNames(), s.getAnt(), s.getSou())
        for key, v in [('amplitude000', amp), ('phase000', ph)]:
            t = s.getSoltab(key)
            coords = [np.asarray(t.getAxisValues(a)) for a in t.getAxesNames()]
            got = np.asarray(t.getValues(retAxesVals=False))
            wt = np.asarray(t.getValues(retAxesVals=False, weight=True))
            print('L', key, t.getType(), t.getAxesNames(), [x.tolist() for x in coords],
                  got.dtype, wt.dtype, 'values,weights,weights-as-f4',
                  same(got, v), same(wt, w), same(wt, w.astype('f4')), digest(got), digest(wt))
            print('L metadata', key, t.getType() == key[:-3], list(t.getAxesNames()) == axes,
                  [same(x, np.asarray(y)) if isinstance(y, np.ndarray) else x.tolist() == y
                   for x, y in zip(coords, grid)],
                  list(s.getAnt()) == grid[2], list(s.getSou()) == grid[3],
                  same(np.array([s.getAnt()[k] for k in grid[2]]), pos.astype('f4')),
                  same(s.getSou()['pointing'], sky.astype('f4')))
    finally:
        h.close()


def via_losoto(mode, d):
    subprocess.run([LOSOTO, '-I', '-B', '-W', 'ignore', str(Path(__file__).resolve()), mode, d.name], check=True)


def variants(d):
    """LoSoTo reads of small changes to its own file."""
    from shutil import copyfile
    from losoto.h5parm import h5parm
    import h5py
    import numpy as np
    for label in ['title', 'noTitle', 'noAXES', 'differentAXES', 'noWeight', 'noAntenna',
                  'extra', 'partial', 'noVersion', 'names', 'nan', 'float32', 'mixed']:
        p = d / (label + '.h5')
        copyfile(d / 'reference.h5', p)
        def case():
            with h5py.File(p, 'r+') as f:
                s = f['sol000']
                t = s['phase000']
                if label == 'title':
                    t.attrs['parmdb_type'] = np.bytes_('clock')
                    t.attrs['TITLE'] = np.bytes_('tec')
                if label == 'noTitle':
                    t.attrs['parmdb_type'] = np.bytes_('clock')
                    del t.attrs['TITLE']
                if label == 'noAXES':
                    del t['val'].attrs['AXES']
                if label == 'differentAXES':
                    t['weight'].attrs['AXES'] = np.bytes_('pol,dir,ant,freq,time')
                if label == 'noWeight':
                    del t['weight']
                if label == 'noAntenna':
                    del s['antenna']
                if label == 'extra':
                    s.create_group('notes')
                if label == 'partial':
                    del s['amplitude000']
                if label == 'noVersion':
                    del s.attrs['h5parm_version']
                if label == 'names':
                    s.move('phase000', 'q')
                if label == 'nan':
                    t['val'][0, 0, 0, 0, 0] = np.nan
                if label == 'float32':
                    w = t['weight'][...].astype('f4')
                    del t['weight']
                    t['weight'] = w
                    t['weight'].attrs['AXES'] = np.bytes_('time,freq,ant,dir,pol')
                if label == 'mixed':
                    del t['ant']
                    t['ant'] = np.array([b'x', b'longer'])
            h = h5parm(str(p), readonly=True)
            try:
                ss = h.getSolset('sol000')
                st = ss.getSoltab('q' if label == 'names' else 'phase000')
                v = st.getValues(retAxesVals=False)
                w = st.getValues(retAxesVals=False, weight=True)
                return (ss.getSoltabNames(), st.getType(), st.getAxesNames(),
                        st.getAxisValues('ant').tolist(), str(w.dtype),
                        float(v.flat[0]), float(w.flat[0]), float(w.flat[1]), list(ss.getAnt()))
            finally:
                h.close()
        attempt('L ' + label, case)


def cross(d):
    import numpy as np
    import snel
    from snel.formats import h5parm as h
    print('H snel', snel.__version__, np.__version__, flush=True)
    try:
        import h5py
    except ImportError as exc:
        print('H dependency', type(exc).__name__, str(exc))
        attempt('write', lambda: h.write(d / 'absent.h5', {}))
        attempt('read', lambda: h.read(d / 'absent.h5'))
        return False
    ok = stage('make reference', lambda: via_losoto('ref', d))

    def read(p, extended):
        axes, grid, pos, sky, amp, ph, w = values(np, extended)
        data = h.read(p)
        ss = data['sol000']
        print('H read', p.name, h.summary(data), ss.antennas, ss.sources)
        for name, v in [('amplitude000', amp), ('phase000', ph)]:
            t = ss.soltabs[name]
            print('H', name, t.axes, t.axis_values, t.val.dtype, t.weight.dtype,
                  'values,weight,cast', same(t.val, v), same(t.weight, w),
                  same(t.weight, w.astype('f4').astype(t.weight.dtype)), digest(t.val), digest(t.weight))
            for key, x in t.axis_values.items():
                print('H axis', key, x.dtype, x.shape, x.tolist() if x.dtype.hasobject else digest(x))
        print('H gains', same(h.diagonal_gains(ss), amp * np.exp(1j * ph)))
    ok &= stage('read reference', lambda: read(d / 'reference.h5', True))

    def write(p, ext):
        axes, grid, pos, sky, amp, ph, w = values(np, ext)
        kw = dict(positions=pos, directions=[('pointing', sky)], weights=w) if ext else {}
        s = h.diagonal_solset(None, *grid[:3], amplitude=amp, phase=ph, **kw)
        ret = h.write(str(p), {'sol000': s})
        print('H write', type(ret).__name__, ret == p)

    for stem, ext in [('fixture', False), ('extra', True)]:
        p = d / (stem + '.h5')
        ok &= stage(stem + ' write', lambda: write(p, ext))
        ok &= stage(stem + ' layout', lambda: layout(p))
        ok &= stage(stem + ' read', lambda: read(p, ext))
    sys.stdout.flush()
    ok &= stage('readback', lambda: via_losoto('readback', d))
    ok &= stage('edge cases', lambda: edges(d, h, h5py, np))
    return ok


def stage(name, fn):
    try:
        fn()
    except BaseException as exc:
        print('FAILED', name, type(exc).__name__, str(exc))
        return False
    return True


def attempt(name, fn):
    try:
        print(name, fn())
    except BaseException as exc:
        print(name, type(exc).__name__, str(exc))


def edges(d, h, h5py, np):
    from shutil import copyfile
    g = np.ones((1, 1, 1, 1, 2), complex)

    def case(label, ant='a', src='d', weights=None):
        p = d / (label + '.h5')
        s = h.diagonal_solset(g, [1], [2], [ant], directions=[(src, (1, 2))], weights=weights)
        if label == 'exists':
            p.write_bytes(b'keep')
        attempt('E ' + label, lambda: h.write(p, {'x': s}) == p)
        print('file', p.exists(), p.exists() and p.read_bytes() == b'keep')
        if p.exists() and h5py.is_hdf5(p):
            with h5py.File(p, 'r') as f:
                t = f['x/amplitude000']
                print('saved', t['ant'][...], t['dir'][...], t['weight'].shape, t['weight'][...])
            attempt('back', lambda: h.read(p)['x'].antennas)
    case('limit', 'a' * 16, 'x' * 128)
    case('long', 'a' * 17)
    case('source', 'a', 'x' * 129)
    case('unicode', 'é' * 8, 'β')
    case('unicode_long', 'é' * 9)
    case('scalar', weights=0)
    case('exists')
    case('null', 'ab\x00cd')
    case('special', weights=np.array([[[[[np.nan, -1.]]]]]))

    def invalid():
        p = d / 'bad.h5'
        s = h.diagonal_solset(g, [1], [2], ['a'])
        s.soltabs['phase000'].weight = np.array([object()], dtype=object)
        attempt('E bad weight', lambda: h.write(p, {'sol000': s}) == p)
        print('E bad file', p.exists())
    invalid()

    def multifile():
        p = d / 'many.h5'
        s = h.diagonal_solset(g, [1], [2], ['a'])
        s.soltabs['foo'] = s.soltabs.pop('phase000')
        s.soltabs['foo'].axes = tuple(reversed(h.AXES))
        s.soltabs['foo'].val = s.soltabs['foo'].val.T
        s.soltabs['foo'].weight = s.soltabs['foo'].weight.T
        h.write(p, {'z': s, 'a': s})
        x = h.read(p)
        print('E multi', list(x), h.summary(x))
    attempt('multi', multifile)
    p = d / 'misc.h5'
    t = h.Soltab('tec', ('ant', 'time'), dict(ant=np.array(['longer', 'x']), time=np.array([2, 1])),
               np.arange(4, dtype='f4').reshape(2, 2), np.ones((2, 2), dtype='i2'))

    def misc():
        h.write(p, {'z': h.Solset(), 'a': h.Solset(soltabs={'odd': t})})
        data = h.read(p)
        print('E misc', list(data), data)
        with h5py.File(p, 'r') as f:
            print('misc layout', [(n, x.dtype, x.shape) for n, x in f['a/odd'].items()])
    attempt('misc', misc)
    for label in ['rootdata', 'topgroup', 'noant', 'nosource', 'notab', 'noval', 'noweight',
                  'noaxes', 'noaxis', 'noTitle', 'wrongtitle', 'utfaxes', 'flipweight', 'spaces', 'empty',
                  'extra', 'mismatch', 'badtext', 'vlen', 'float32', 'no_version']:
        p = d / ('edit-' + label + '.h5')
        if not (d / 'fixture.h5').exists():
            print('E missing fixture for edits')
            break
        copyfile(d / 'fixture.h5', p)
        def mutate():
            with h5py.File(p, 'r+') as f:
                s = f['sol000']
                t = s['amplitude000']
                if label == 'rootdata':
                    f['foo'] = np.arange(3)
                if label == 'topgroup':
                    f.create_group('test')
                if label == 'noant':
                    del s['antenna']
                if label == 'nosource':
                    del s['source']
                if label == 'notab':
                    s.create_group('stuff')
                if label == 'noval':
                    del t['val']
                if label == 'noweight':
                    del t['weight']
                if label == 'noaxes':
                    del t['val'].attrs['AXES']
                if label == 'noaxis':
                    del t['pol']
                if label == 'noTitle':
                    del t.attrs['TITLE']
                if label == 'wrongtitle':
                    t.attrs['TITLE'] = 'xyz'
                    t.attrs['parmdb_type'] = np.bytes_('abc')
                if label == 'utfaxes':
                    t['val'].attrs['AXES'] = 'time,freq,ant,dir,pol'
                if label == 'flipweight':
                    t['weight'].attrs['AXES'] = np.bytes_('pol,dir,ant,freq,time')
                if label == 'spaces':
                    t['val'].attrs['AXES'] = np.bytes_('time, freq,ant,dir,pol')
                if label == 'empty':
                    t['val'].attrs['AXES'] = np.bytes_('')
                if label == 'extra':
                    t['junk'] = np.zeros(1)
                if label == 'mismatch':
                    del t['time']
                    t['time'] = np.array([2], dtype='i4')
                if label == 'badtext':
                    t['ant'][0] = b'\xff'
                if label == 'vlen':
                    del t['ant']
                    t['ant'] = ['a', 'b']
                if label == 'float32':
                    del t['val']
                    t['val'] = np.array([1, 2], dtype='f4')
                    t['val'].attrs['AXES'] = np.bytes_('time')
                if label == 'no_version':
                    del s.attrs['h5parm_version']
            data = h.read(p)
            s = data['sol000']
            t = s.soltabs.get('amplitude000')
            return (list(data), len(s.antennas), len(s.sources), list(s.soltabs),
                    (t.type, t.axes, t.val.shape, t.val.dtype, t.weight.shape, t.axis_values) if t else None)
        attempt('E ' + label, mutate)


def main():
    mode = sys.argv[1]
    print('python', sys.version.split()[0], mode)
    if mode in ('ref', 'readback'):
        d = Path(__file__).parent / sys.argv[2]
        if d.parent != Path(__file__).parent or not d.name.startswith('tmp'):
            raise ValueError('expected probe scratch directory')
        if mode == 'ref':
            reference(d / 'reference.h5')
        else:
            ok = stage('fixture oracle', lambda: oracle(d / 'fixture.h5', False))
            ok &= stage('extra oracle', lambda: oracle(d / 'extra.h5', True))
            return ok
        return True
    with TemporaryDirectory(dir=Path(__file__).parent) as tmp:
        d = Path(tmp)
        if mode == 'losoto':
            import h5py
            import numpy as np
            print('libraries', np.__version__, h5py.__version__)
            try:
                import snel
                print('snel', snel.__version__)
            except ImportError as exc:
                print('L dependency', type(exc).__name__, str(exc))
            reference(d / 'reference.h5')
            oracle(d / 'reference.h5', True)
            variants(d)
        elif mode == 'cross':
            return cross(d)
        else:
            raise ValueError('expected losoto or cross')
    return True


if __name__ == '__main__':
    try:
        ok = main()
    except BaseException as exc:
        print('STOP', type(exc).__name__, str(exc))
        ok = False
    sys.exit(0 if ok else 1)
