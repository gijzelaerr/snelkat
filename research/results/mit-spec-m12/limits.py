# SPDX-License-Identifier: MIT
"""M12. Record antenna acceptance masks from the wheel's public binding."""

import numpy as np
from snel import _core


def mask(pairs, cut, *, times=None, freq=(0,), n=6, row=None, edit=None):
    p, q = np.array(pairs, np.uint32).T
    r = len(p)
    t = np.zeros(r, np.uint32) if times is None else np.array(times, np.uint32)
    nc, nt, nf = len(freq), int(t.max()) + 1, max(freq) + 1
    d = np.ones((r, nc, 4), np.complex64)
    m = d.copy()
    w = np.ones(d.shape, np.float32)
    f = np.zeros(d.shape, np.uint8)
    fr = np.zeros(r, np.uint8)
    if row is not None:
        fr[row] = 2
    if edit:
        edit(d, m, w, f)
    ok = np.full((nt, nf, n), 9, np.uint8)
    _core.cal_gain_minblperant(
        r, nc, nt, nf, n, d.view(np.float32).ravel(), w.ravel(),
        m.view(np.float32).ravel(), f.ravel(), fr, p.copy(), q.copy(),
        t, np.array(freq, np.uint32), cut, ok.ravel(),
    )
    return "/".join("".join(map(str, b)) for b in ok.reshape(-1, n))


tri = [(0, 1), (1, 2), (0, 2)]
for name, pairs in [
    ("one", [(1, 0)]),
    ("auto", [(0, 0), (1, 1)]),
    ("repeat", [(0, 1), (0, 1), (1, 0)]),
    ("star", [(0, i) for i in range(1, 6)]),
    ("path", [(i, i + 1) for i in range(5)]),
    ("tail", tri + [(2, 3), (3, 4), (4, 5)]),
    ("two", tri + [(3, 5), (4, 5), (4, 3)]),
    ("complete", list(zip(*np.triu_indices(6, 1)))),
]:
    print(name, *(mask(pairs, k) for k in (0, 1, 2, 3, 5, 6)))

print("row", mask(tri, 2, row=0), mask(tri, 1, row=[0, 1, 2]))
for field, label, values in [
    (0, "data", [0, np.nan, np.inf]),
    (1, "model", [0, 1j, np.nan, np.inf]),
    (2, "weight", [0, -1, np.nan, np.inf]),
    (3, "flag", [3]),
]:
    for val in values:
        def change(*args, field=field, val=val):
            args[field][0, :, indices] = val

        result = []
        for indices in [[0], [3], [1, 2], [0, 3], [0, 1, 2, 3]]:
            result.append(mask(tri, 2, edit=change))
        print(label, val, *result)


def sparse(d, m, w, f):
    f[0, 0] = f[1, 1] = f[2, 2] = True


for freq in [(0, 0, 0), (0, 1, 2), (1, 1, 0)]:
    print("freq", freq, *(mask(tri, k, freq=freq, edit=sparse) for k in [1, 2, 3]))
print("times", mask(tri * 2, 2, times=[0, 0, 0, 2, 2, 2], row=4))
for x in [1j, 1e-22j, 1e-40j]:
    print("imag", x, mask(tri, 2, edit=lambda d, m, w, f: d.__setitem__((0, 0, 0), x)))
for j in range(4):
    print("single-flag", j, mask(tri, 2, edit=lambda d, m, w, f: f.__setitem__((0, 0, j), 1)))
for field in [0, 2, 3]:
    def split(*args, field=field):
        args[field][0, 0, 0] = args[field][0, 1, 3] = int(field == 3)

    print("split", field, mask(tri, 2, freq=(0, 0), edit=split),
          mask(tri + [(1, 0)], 2, freq=(0, 0), edit=split))
print("wide", mask([(0, 64), (64, 65), (65, 0)], 2, n=66))
for k in [0, 1, 2]:
    print("missing", k, mask(tri, k, times=[1, 1, 1], freq=(1,), row=0))
    print("rev", k, mask([(1, 0), (2, 1), (2, 0)], k))
    print("self", k, mask([(0, 1), (0, 0), (1, 1)], k))
print("odd", mask(tri, 2, edit=lambda d, m, w, f: f.__setitem__((0, 0, 2), 2)))
print("cancel", mask(tri, 2, freq=(0, 0),
                     edit=lambda d, m, w, f: d.__setitem__((0, 1), -1)))
print("split-time", mask(tri, 2, times=[0, 0, 1]))
