# SPDX-License-Identifier: MIT
"""M24. Exercise public in-memory interfaces. No HDF5 dependency."""
import sys


def test(label, thunk):
    try:
        print(label, thunk())
    except BaseException as e:
        print(label, type(e).__name__, str(e))


def main():
    import numpy as np
    from snel.formats import h5parm as h

    print('D API', h.AXES, h.Solset())
    for fn in [h.Soltab, h.diagonal_solset, h.diagonal_gains, h.summary, h.read, h.write]:
        test('args', fn)
    test('optional dependency', lambda: h.read('absent.h5'))
    test('positional', lambda: h.diagonal_solset(*([None] * 10)))
    a, b = h.Solset(), h.Solset()
    a.antennas.append('a')
    a.sources.append('b')
    a.soltabs['t'] = 42
    print('fresh', b)
    z = np.array([1 + 1j, -2j], np.complex64).reshape(1, 1, 1, 1, 2)

    def diag(g=z, *args, **kw):
        return h.diagonal_solset(g, [1], [2], ['a'], *args, **kw)

    s = diag()
    x, y = s.soltabs.values()
    print('D default', s)
    print('shares axes, weights', x.axis_values is y.axis_values, x.weight is y.weight)
    print('summary', h.summary({'s': s}))
    f = z.astype('c16')
    print('D numeric', [u.tobytes() == v.tobytes() for u, v in [
        (x.val, np.abs(f)), (y.val, np.angle(f)), (h.diagonal_gains(s), np.abs(f) * np.exp(1j * np.angle(f)))]])
    rng = np.random.default_rng(73)
    sh = (2, 3, 4, 3, 2)
    g = (rng.normal(size=sh) + 1j * rng.normal(size=sh)).astype('c8')
    g[0, 0, 0, 0] = [complex(-0., -0.), complex(0., -0.)]
    s = diag(g, weights=np.zeros(sh))
    x, y = s.soltabs.values()
    print('D random', x.axis_values, s.sources,
          x.val.tobytes() == np.abs(g.astype('c16')).tobytes(),
          y.val.tobytes() == np.angle(g.astype('c16')).tobytes(),
          h.diagonal_gains(s).tobytes() == (x.val * np.exp(1j * y.val)).tobytes())
    for t, perm in [(x, [3, 4, 1, 2, 0]), (y, [4, 2, 1, 0, 3])]:
        t.axes = tuple(h.AXES[i] for i in perm)
        t.val = t.val.transpose(perm)
        t.type = 'other'
        t.axis_values = {}
    print('D reorder', h.diagonal_gains(s).tobytes() ==
          (np.abs(g.astype('c16')) * np.exp(1j * np.angle(g.astype('c16')))).tobytes())
    y.axes = ('time',)
    test('missing axis', lambda: h.diagonal_gains(s))
    del s.soltabs['phase000']
    test('missing phase', lambda: h.diagonal_gains(s))
    test('missing both', lambda: h.diagonal_gains(h.Solset()))
    for shape in [(1, 1, 1, 1, 1), (1, 1, 1, 1, 4), (1, 1, 1, 2), (2, 1, 1, 1, 2), (1, 1, 1, 1, 2, 2)]:
        test(str(shape), lambda:diag(np.ones(shape)).soltabs['phase000'].val.shape)
    w = np.array([0., -0.125], dtype='f4')
    amp, ph = z.real * 7, z.imag * 3
    dirs = [('x', (1, 2)), ('y', (4, 5))]
    s = diag(z, [[1, 2, 3]], dirs, w, amp, ph)
    x, y = s.soltabs.values()
    print('D positional', s, x.val is amp, y.val is ph)
    for g, a, p in [(z, amp, None), (z, None, ph), (None, amp, None), (None, None, ph), (None, None, None),
                  (None, amp, ph), (None, amp[..., :1], np.ones((2, 1, 1, 1, 2)))]:
        def custom():
            u, v = diag(g, amplitude=a, phase=p).soltabs.values()
            return u.val, v.val, u.weight.shape
        test('D supplied ' + str((g is not None, a is not None, p is not None)), custom)
    test('short pos', lambda: diag(positions=[]))
    test('short names', lambda:diag(np.ones((1, 1, 2, 2, 2)), directions=[]).sources)
    test('names', lambda:h.diagonal_solset(z, [1], [2], [b'abc']).antennas)
    test('scalar weights', lambda:diag(weights=0).soltabs['phase000'].weight.shape)
    x = h.Soltab('a', h.AXES, {}, amp, None)
    y = h.Soltab('p', h.AXES, {}, ph[..., 0:1], None)
    print('D broadcast', h.diagonal_gains(h.Solset([], [], {'phase000': y, 'amplitude000': x})))
    test('long antenna', lambda: h.diagonal_solset(z, [1], [2], ['a' * 17]).antennas)
    test('long names list', lambda: h.diagonal_solset(z, [1], [2], ['a', 'b']).antennas)
    test('incompatible components', lambda:diag(None, amplitude=np.ones(3), phase=np.ones(2)))
    test('nonfinite', lambda: diag(np.array([np.nan, np.inf]).reshape(z.shape)).soltabs['amplitude000'].val)
    r = np.random.default_rng(4)
    sh = (2, 3, 2, 1, 2)
    amp = 1 + 0.1 * r.random(sh)
    ph = r.uniform(-3, 3, sh)
    s = h.diagonal_solset(None, [1., 2.], [1e9, 2e9, 3e9], ['m000', 'm001'], amplitude=amp, phase=ph)
    x, y = s.soltabs.values()
    print('D seed4', [(u.shape == v.shape, u.dtype == v.dtype, u.tobytes() == v.tobytes())
                     for u, v in [(x.val, amp), (y.val, ph), (x.weight, np.ones(sh)),
                                 (h.diagonal_gains(s), amp * np.exp(1j * ph))]])
    r = np.random.default_rng(594)
    halves = []
    for n in (2, 3):
        shape = (n, 2, 3, 1, 2, 2)
        full = r.standard_normal(shape) + 1j * r.standard_normal(shape)
        halves.append(np.stack([full[..., 0, 0], full[..., 1, 1]], -1))
    joined = np.concatenate(halves)
    weights = np.ones(joined.shape)
    weights[3, 0, 2, 0] = 0
    s = h.diagonal_solset(joined, np.arange(1, 6), [1e9, 2e9], list('abc'), weights=weights)
    x, y = s.soltabs.values()
    print('D seed594', x.weight.sum(), x.weight.size,
          x.weight.tobytes() == weights.tobytes(), y.weight.tobytes() == weights.tobytes(),
          x.val.tobytes() == np.abs(joined).tobytes(), y.val.tobytes() == np.angle(joined).tobytes())


if __name__ == '__main__':
    try:
        main()
    except BaseException as exc:
        print('STOP', type(exc).__name__, str(exc))
        sys.exit(1)
