# SPDX-License-Identifier: MIT
"""M24. Seeded array comparisons and frequency placement probes."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib


def check(a, b):
    return a.dtype == b.dtype and a.shape == b.shape and a.tobytes() == b.tobytes()


def main(d):
    import numpy as np
    from snel.formats import killms as k

    rng = np.random.default_rng(3)

    def receipt(label, v):
        for key, x in sorted(v.items()):
            print(label, key, x.shape, x.dtype.str, hashlib.sha256(x.tobytes()).hexdigest())
    files = []
    gains = []
    cat = np.zeros(1, k.CLUSTERCAT_DTYPE)
    for i in range(2):
        g = (np.eye(2) + 0.1 * rng.standard_normal((2, 1, 3, 1, 2, 2))).astype('c8')
        gains.append(g)
        dom = np.array([[1e9 + i * 2**20, 1e9 + (i + 1) * 2**20]])
        p = d / f'h{i}.npz'
        k.write(p, k.make_sols([0., 1.], [1., 2.], g), ['m000', 'm001', 'm002'], cat, dom, beam_times=[0., 2.])
        v = k.read(p)
        with np.load(p, allow_pickle=False) as z:
            print('M fixture', i, all(check(z[key], v[key]) for key in z.files),
                  check(g, v['Sols'].G), len(z.files), hashlib.sha256(z['Sols'].tobytes()).hexdigest())
        files.append(v)
        receipt('file' + str(i), v)
    out = k.merge(files)
    s = out['Sols']
    receipt('merged', out)
    print('M merged', list(out), type(s).__name__, s.dtype, out['FreqDomains'], out['FreqDomains'].dtype,
          out['MaskedSols'].shape, out['MaskedSols'].dtype, out['MaskedSols'].sum(),
          s.Stats.sum(), hashlib.sha256(s.tobytes()).hexdigest())
    print('M joined', check(s.G, k.normalise_to_antenna0(np.concatenate(gains, axis=1))),
          check(files[0]['Sols'].G, gains[0]), check(files[1]['Sols'].G, gains[1]))
    rng = np.random.default_rng(4)
    for dt in ['c8', 'c16']:
        shape = (3, 2, 4, 3, 2, 2)
        g = (rng.normal(size=shape) + 1j * rng.normal(size=shape)).astype(dt)
        for label in ['random', 'singular']:
            if label == 'singular':
                g[0, 0, 0, 0] = 0
                g[1, 1, 0, 1] = [[1, 2], [0, 0]]
            a = g.copy()
            y = k.normalise_to_antenna0(a)
            u, _, vh = np.linalg.svd(g[:, :, :1])
            rotation = (u @ vh).conj().swapaxes(-1, -2)
            print('M SVD', dt, label, 'input,left,right,split', check(g, a),
                  check(y, rotation @ g), check(y, g @ rotation),
                  check(y, (vh.conj().swapaxes(-1, -2) @ u.conj().swapaxes(-1, -2)) @ g))
        if dt == 'c8':
            t = np.arange(3)
            v = dict(Sols=k.make_sols(t, t + 1, g), FreqDomains=np.array([[10, 12], [12, 14]]))
            print('M SVD merge', check(y, k.merge([v])['Sols'].G))

    def block(edges, tag=1, n=1, start=0):
        t = np.arange(n) + start
        g = (tag + np.arange(len(edges))[None, :, None, None, None, None]) * np.eye(2) * np.ones((n, 1, 1, 1, 1, 1))
        s = k.make_sols(t, t + 1, g, stats=9)
        return dict(Sols=s, FreqDomains=np.array(edges, float), MaskedSols=np.ones(s.G.shape))

    def show(label, *parts):
        try:
            v = k.merge(list(parts))
            s = v['Sols']
            print('M', label, v['FreqDomains'].tolist(), s.t0.tolist(), s.t1.tolist(),
                  s.G[:, :, 0, 0, 0, 0].real.tolist(), v['MaskedSols'][:, :, 0, 0, 0, 0].tolist(),
                  int(s.Stats.sum()), int(v['MaskedSols'].sum()))
        except BaseException as e:
            print('M', label, type(e).__name__, str(e))
    a = block([[10, 12]])
    b = block([[12, 14]], 4, start=7)
    show('empty')
    show('no-keys', {})
    show('reverse', b, a)
    seq = [b, a]
    k.merge(seq)
    print('M list unchanged', seq[0] is b)
    show('path', d / 'h0.npz')
    show('triple', block([[16, 18]], 8, start=10), block([[10, 12]], 2, start=12), b)
    show('different span', block([[10, 12], [12, 14]]), block([[14, 16]], 5))
    show('gap', a, block([[14, 16]], 4))
    show('inside', block([[10, 12], [14, 16]]))
    show('overlap', a, block([[10, 12]], 4, start=8))
    show('sort', block([[10, 12], [12, 14], [14, 16], [16, 18]]), b)
    for centre in [4, 7, 8]:
        wide = block([[0, 1], [1, 2], [20, 21]], start=1)
        mid = block([[centre, centre + 1]], start=2)
        print('M mean', centre, k.merge([wide, mid])['Sols'].t0.tolist())
    show('first width', block([[10, 12], [12, 16]]))
    show('width after sort', block([[12, 16]], 4), a)
    show('two widths', block([[10, 14]], 3), block([[14, 16]], 4))
    show('decimal exact', block([[0, 0.1], [0.1, 1]]))
    show('descending', block([[12, 10]]))
    show('fewer gains', dict(Sols=a['Sols'], FreqDomains=np.array([[10, 12], [12, 14]])))
    show('no view', dict(Sols=np.asarray(a['Sols']), FreqDomains=a['FreqDomains']))
    show('low later', block([[12, 14]], 2), block([[10, 12], [16, 18]], 3))
    show('wide', a, block([[12, 18]], 4))
    show('boundary', a, block([[12, 16]], 4))
    show('decimal', block([[0.1, 0.2], [0.2, 0.3]]))
    show('epsilon', a, block([[12, 14 + 1e-12]]))
    show('inside-epsilon', a, block([[12.9, 14]], 4))
    show('zero-width', block([[1, 1]]))
    show('zero-gain', block([[10, 12]], 0))
    show('reversed-bins', block([[12, 14], [10, 12]]))
    show('broadcast', block([[10, 12]], n=2), b)
    show('longer', a, block([[12, 14]], n=2))
    show('empty-band', dict(Sols=a['Sols'], FreqDomains=np.empty((0, 2))))
    show('no G', dict(FreqDomains=np.array([[1, 2]])))
    b['Sols'].G *= 1j
    show('imaginary', b)
    print('M full imaginary', k.merge([b])['Sols'].G.flatten().tolist())
    print('M after', b['Sols'].G.flatten().tolist())
    cancelled = block([[10, 12]], 4)
    cancelled['Sols'].G[:] = np.nan
    show('hidden NaN', cancelled, a)
    changed = block([[10, 12]], 4)
    changed['Sols'].G *= 1j
    show('complex overlap', changed, a)
    raw = k.make_sols([0], [1], np.eye(2)[None, None, None, None])
    raw = raw.astype([('t0', 'f8'), ('t1', 'f8'), ('G', 'c16', (1, 1, 1, 2, 2)), ('Stats', 'f4', (1, 1, 4))])
    raw.G[:] = rng.normal(size=raw.G.shape) + 1j * rng.normal(size=raw.G.shape)
    result = k.merge([dict(Sols=raw, FreqDomains=np.array([[10., 12.]]))])['Sols'].G
    print('M precision', result.dtype, check(result, k.normalise_to_antenna0(raw.G.astype('c8'))),
          check(result, k.normalise_to_antenna0(raw.G).astype('c8')))
    show('order tie', block([[10, 12]], 4, start=8), a)
    for shape in [(2, 2), (1, 2, 3, 2, 2), (1, 1, 0, 1, 2, 2), (1, 1, 1, 1, 3, 3)]:
        try:
            print('M rank', shape, k.normalise_to_antenna0(np.ones(shape, 'c8')).shape)
        except BaseException as e:
            print('M rank', shape, type(e).__name__, str(e))
    g = np.eye(2, dtype='c8')[None, None, None, None].repeat(2, axis=2)
    g[:, :, 1, 0, 0, 1] = np.nan
    print('M nonref', k.normalise_to_antenna0(g).ravel().tolist())
    print('M decimal bytes', check(k.merge([block([[0, 0.1], [0.1, 1]])])['FreqDomains'],
                                   np.column_stack((np.arange(10) * 0.1, np.arange(10) * 0.1 + 0.1))))
    for i in (1, 2):
        part = block([[10, 12]], 5)
        part['Sols'] = k.make_sols(3, 5, np.ones((1, 1, i, 2, 2, 2)) * np.eye(2))
        part['FreqDomains'] = part['FreqDomains'].astype('f4')
        other = block([[12, 14]], 4)
        res = k.merge([part, other])
        print('M dimensions', res['Sols'].G.shape, res['Sols'].t0.tolist(), res['Sols'].t1.tolist(),
              res['FreqDomains'].dtype, res['Sols'].G[:, 1, :, :, 0, 0].ravel().tolist())
    b['Sols'].G[0, 0, 0, 0, 0, 0] = np.nan
    show('NaN', b)


if __name__ == '__main__':
    try:
        with TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            main(Path(tmp))
    except BaseException as exc:
        print('STOP', type(exc).__name__, str(exc))
        raise SystemExit(1) from None
