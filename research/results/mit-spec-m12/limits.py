# SPDX-License-Identifier: MIT
"""Probe installed snelkat gain entry points on tiny constructed graphs."""

import itertools

import numpy as np
from snel import _core, cal_gain


def mask(edges, n, k, channels=(0,), times=None, nt=1, adjust=None):
    rows, nc = len(edges), len(channels)
    shape = (rows, nc, 4)
    data = np.ones(shape, np.complex64)
    model = data.copy()
    weights = np.ones(shape, np.float32)
    flag = np.zeros(shape, np.uint8)
    off = np.zeros(rows, np.uint8)
    if adjust:
        adjust(data, model, weights, flag, off)
    nf = max(channels) + 1
    ok = np.full((nt, nf, n), 9, np.uint8)
    a, b = np.array(edges, np.uint32).T.copy()
    _core.cal_gain_minblperant(
        rows, nc, nt, nf, n, data.view(np.float32), weights, model.view(np.float32),
        flag, off, a, b, np.array(times or [0] * rows, np.uint32),
        np.array(channels, np.uint32), k, ok,
    )
    return "/".join("".join(map(str, x)) for x in ok.reshape(-1, n))


def graphs():
    cases = dict(
        single=[(0, 1)],
        duplicate=[(0, 1), (0, 1), (1, 0)],
        auto=[(0, 0)],
        path=[(0, 1), (1, 2), (2, 3), (3, 4)],
        tail=[(0, 1), (1, 2), (2, 0), (2, 3), (3, 4)],
        complete=list(itertools.combinations(range(5), 2)),
    )
    for label, edges in cases.items():
        print(label, *(mask(edges, 5, k, channels=(0, 0)) for k in range(6)))
    print("bins", mask([(0, 1), (1, 2), (0, 1), (3, 4)], 5, 1, (1, 0, 1),
                       [0, 0, 0, 2], 3, lambda d, m, w, f, r: f.__setitem__((1, 1), 1)))

    def edge(change, k=1):
        return mask([(0, 1)], 2, k, adjust=change)

    for kind in ["flag", "weight", "model", "data"]:
        def change(d, m, w, f, r, i):
            target = dict(flag=f, weight=w, model=m, data=d)[kind]
            target[:] = [int(bool(i & (1 << j))) for j in range(4)]
        print(kind, *(edge(lambda *args: change(*args, i)) for i in range(16)))
    for val in [-1, float("nan"), float("inf"), 1e-30]:
        print("weight", val, edge(lambda d, m, w, f, r: w.fill(val)))
    for val in [-1, 1j, float("nan"), float("inf"), 1e-30, 1e-20, 1e-10]:
        print("data", val, edge(lambda d, m, w, f, r: d.fill(val)))
    print("negative cross", edge(lambda d, m, w, f, r: w.__setitem__(Ellipsis, [1,-1,-1,1])))
    for kind in ["flag", "weight", "data", "row"]:
        def split(d, m, w, f, r):
            if kind == "row":
                r[0] = 1
                return
            target = dict(flag=f, weight=w, data=d)[kind]
            target[0, 0, 0] = int(kind == "flag")
            target[0, 1, 3] = int(kind == "flag")
        print("split", kind, mask([(0, 1)], 2, 1, (0, 0), adjust=split),
              mask([(0, 1), (0, 1)], 2, 1, (0, 0), adjust=split))
    print("onechannel", mask([(0, 1)], 2, 1, (0, 0),
                             adjust=lambda d, m, w, f, r: f[0, 0].fill(1)))
    print("empty0", mask([(0, 1)], 3, 0, times=[1], nt=2))
    print("islands", mask([(0, 1), (0, 2), (1, 2), (3, 4), (3, 5), (4, 5)], 6, 2))
    print("longpath", mask([(i, i+1) for i in range(31)], 32, 2))
    print("adjacent", mask([(0, 1), (0, 2)], 3, 1,
                           adjust=lambda d, m, w, f, r: f[0].fill(2)))
    for k in (0, 1):
        print("row", k, edge(lambda d, m, w, f, r: r.fill(2), k))
        print("allflag", k, edge(lambda d, m, w, f, r: f.fill(1), k))


def snr():
    a, b = np.triu_indices(6, 1)
    shape = (len(a), 8, 4)
    rng = np.random.default_rng(1207)
    model = np.zeros(shape, np.complex64)
    model[..., [0, 3]] = 1
    data = model + 0.05 * (rng.normal(size=shape) + 1j * rng.normal(size=shape))

    def solve(threshold, **kwargs):
        return cal_gain.solve(
            data.astype(np.complex64), model, np.ones(shape, np.float32),
            np.zeros(shape, bool), np.zeros(len(a), bool), a, b, np.zeros(len(a), int),
            nant=6, refant=0, refantmode="strict", minsnr=threshold, **kwargs,
        )

    v = solve(0.0).snr[0, 0]
    print("snr", v.tolist())
    for x in (v[1, 0], v[0, 0]):
        for cut in [np.nextafter(x, np.float32(0)), float(x) - 1e-12, x,
                    np.nextafter(x, np.float32(np.inf))]:
            result = solve(cut)
            print("cut", float(cut), result.refant_used.tolist(),
                  "".join(map(str, result.flags.flatten().astype(int))))
    for kw in [dict(refantmode="flex"), dict(refantmode="other"),
               dict(refant=[]), dict(refant=6)]:
        try:
            cal_gain.solve(
                data.astype(np.complex64), model, np.ones(shape, np.float32),
                np.zeros(shape, bool), np.zeros(len(a), bool), a, b, np.zeros(len(a), int),
                nant=6, **kw,
            )
        except ValueError as exc:
            print("check", kw, str(exc))
    off = solve(1e9, minblperant=9, casa_rules=False)
    print("off", off.flags.sum(), off.blperant_ok.all(), off.refant_used.tolist(),
          off.used_alternate_refant)


if __name__ == "__main__":
    graphs()
    snr()
