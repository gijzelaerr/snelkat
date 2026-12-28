# SPDX-License-Identifier: MIT
"""Public input/output probes for M6. Run with the specified wheel and -I -B."""
import inspect
import math
import warnings
from pathlib import Path

import numpy as np
import snel
from snel import core_weights as w

warnings.filterwarnings("ignore")
np.seterr(all="ignore")


def short(a):
    return np.asarray(a).ravel().tolist()


def attempt(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except Exception as exc:
        return type(exc).__name__, str(exc)


def sample(xy, values, mode="uniform", rank=None, side=32, sel=None, **opts):
    return w.imaging_weights(
        [[u, v, 17] for u, v in xy], [1], np.asarray(values)[:, None],
        [1] * len(xy) if sel is None else sel, mode, width=side, height=side,
        pixel_scale=1 / side, rank_filter=rank, **opts
    )


def api():
    print("A", snel.__version__, np.__version__, np.finfo(np.longdouble).nmant)
    print(w.CLASSES, w.SPEED_OF_LIGHT, w.DEFAULT_PADDING, w.DEFAULT_RANK_FILTER)
    for f in [w.padded_size, w.grid_shape, w.pixel_scale_radians, w.wsclean_wavelengths,
              w.stokes_i, w.imaging_weights, w.weight_sums]:
        print(f.__name__, inspect.signature(f))
    for pad in [0, 0.9, 1, 1.01, 1.2, 1.5]:
        print("pad", pad, [w.padded_size(n, pad) for n in (0, 1, 4, 5, 8, 10, 512, 1024)])
    for s in (0.75, 1, 1.2, 2, 3, 4):
        print("shape", s, [w.grid_shape(n, n, s)[0] for n in range(12)], w.grid_shape(616, 11, s))
    print("scale", [float(w.pixel_scale_radians(a)).hex() for a in (8, 17.5, 24)])
    freq = np.array([856e6, 1711791015.625, -1, 0, np.inf, np.nan])
    print("lambda", [float(v).hex() for v in w.wsclean_wavelengths(freq)])
    print("shape zero", attempt(w.grid_shape, 8, 8, 0))
    print("shape NaN", attempt(w.grid_shape, 8, 8, np.nan))
    u = [[1000, 1000, 0]]
    a = (u, [1], [[2]], [1])
    default = w.imaging_weights(*a)
    print("default", default["grid"].shape, np.argwhere(default["grid"]), default["sums"])
    for kw in [dict(width=10), dict(height=10), dict(width=0), dict(pixel_scale=0),
               dict(super_weight=0), dict(rank_filter=3), dict(mode="Briggs"),
               dict(width=-1), dict(pixel_scale=(1, 2)), dict(return_grid=False)]:
        r = attempt(w.imaging_weights, *a, **kw)
        print(kw, (list(r), np.shape(r.get("grid"))) if isinstance(r, dict) else r)
    for args in [([[0, 0]], [1], [[1]], [1]), (u, [1], [[1]], [[1]]),
                 (u, [[1]], [[1]], [1]), (u, [1], [1], [1]),
                 (np.zeros((0, 3)), [1], np.zeros((0, 1)), []),
                 (u, [], np.zeros((1, 0)), [1])]:
        r = attempt(w.imaging_weights, *args)
        print("shapes", list(map(np.shape, args)), r["weights"].shape if isinstance(r, dict) else r)


def stokes():
    for x, y, p, q, a, b in [
        (2+3j, 4-2j, 2, 0.5, 0, 0), (2, 4, 2, 1, 1, 0), (2, 4, 2, 1, 0, 2),
        (2, 4, 0, 1, 0, 0), (np.nan, 4, 1, 2, 0, 0), (2, complex(0, np.inf), 1, 2, 0, 0),
        (2, 4, np.nan, 1, 0, 0), (2, 4, 1, np.nan, 0, 0), (2, 4, 3, -1, 1, 0),
        (3.3e38, 3.3e38, 2, 2, 0, 0), (np.nan, 4, 2, -1, 0, 0)
    ]:
        z, v = w.stokes_i([[x, np.nan, 90, y]], [[p, 0, 0, q]], [[a, 1, 1, b]])
        print("I", x, y, p, q, a, b, "=>", z.item(), v.item(), z.dtype, v.dtype)
    for shape in [(4,), (2, 2), (2, 3, 4), (1, 1, 1, 4)]:
        r = attempt(w.stokes_i, np.ones(shape), np.ones(shape), np.zeros(shape))
        print("I shape", shape, r if isinstance(r[0], str) else list(map(np.shape, r)))


def cells():
    for axis in (0, 1):
        row = []
        for n in [-4.1, -4, -3.9, -1.5, -0.1, -1e-16, -0., 0.1, 0.9, 1, 1.9, 3.99, 4, np.nan]:
            p = (n, 0) if axis == 0 else (1.2, n)
            r = sample([p], [1], side=8)
            row.append((n, np.argwhere(r["grid"]).tolist()))
        print("C", axis, row)
    for s in [0.5, 1, 2, 3]:
        r = w.imaging_weights([[3, 2, 99], [-3, -2, 0], [3, 2, 0]], [1, 2],
                              [[1, 3], [1, 1], [7, 7]], [2, 1, 0], "uniform",
                              width=16, height=8, pixel_scale=1/8, super_weight=s)
        print("rect", s, r["grid"].shape, np.argwhere(r["grid"]).tolist(), short(r["weights"]))
    for mode in w.CLASSES:
        for vals in [(0, 2), (0, 0), (2, 3), (-1, 2), (1, -1), (np.nan, 2)]:
            r = sample([(0, 0)] * 2, vals, mode)
            print("C", mode, vals, r["grid"][0, 16], short(r["weights"]), list(r["sums"].values()))
        for robust in (-1, 0, 0.5, 2):
            if mode != "briggs" and robust != 0:
                continue
            r = sample([(0, 0), (1, 0), (16, 0), (1, 0)], [2, 3, 50, 100], mode,
                       sel=[1, 1, 1, 0], robust=robust)
            print("B", mode, robust, short(r["grid"][0, 16:18]), short(r["weights"]), r["sums"])
    for a, b in [([2, 3], [0.2, 0.2]), ([-2], [1]), ([0, 2, 4], [3, 0, -1]),
                 ([np.nan], [1]), ([], []), ([1], [1, 2]), ([1e-39], [1e-10])]:
        print("S", a, b, attempt(w.weight_sums, a, b))
    for values in [[2**24, 1, 1], [2**54, 2, 2], [2, 2, 2**54]]:
        print("order", values, sample([(0, 0)] * 3, values)["grid"][0, 16].hex())


def rank():
    for size in [0, 1, 2, 3, 4, 5, 6, 7, 16]:
        for axis in (0, 1):
            hits = []
            for d in range(-9, 10):
                if d == 0 or (axis == 1 and not 0 <= 8 + d < 16):
                    continue
                p = (0, 8 + d) if axis else (d, 8)
                r = sample([(0, 8), p], [1, 4], rank=(1, size))
                if r["weights"][0, 0] == 0.625:
                    hits.append(d)
            print("R offsets", size, axis, hits)
    for p in [(-16, 0), (15, 15), (-15, 1), (-15, 0), (-14, 0), (15, 0)]:
        r = sample([(-16, 0), p], [1, 4], rank=(1, 4))
        print("corner", p, short(r["weights"]))
    for level in [0.999, 1, 1.01, 2, 3]:
        r = sample([(i, 0) for i in range(4)], [1, 2, 4, 8], rank=(level, 16))
        print("R", level, short(r["grid"][0, 16:20]))
    for mode in ["uniform", "briggs", "natural"]:
        for filt in [None, (1, 16), (3, 16)]:
            r = sample([(i, 0) for i in range(4)], [1, 10, 20, 10], mode, filt)
            print(mode, filt, short(r["grid"][0, 16:20]))
    print("R signed", short(sample([(i, 0) for i in range(4)], [-1, 2, 3, 4],
                                   rank=(1, 16))["grid"][0, 16:20]))


def rounding():
    # Boundary witnesses that separate different associations of the products.
    for n, lam, arcsec, val in [
        (14, 0.23432, 1.5, "0x1.1fb0b71c52893p+11"),
        (90, 0.23432, 1.5, "0x1.bf84ab0f9cd55p+10"),
        (616, 299792458 / 856e6, 8, "0x1.5fd047903526ap+5"),
    ]:
        v = float.fromhex(val)
        p = w.pixel_scale_radians(arcsec)
        r = w.imaging_weights([[0, v, 0]], [lam], [[1]], [1], width=8, height=n,
                              pixel_scale=p, rank_filter=None)
        y = np.argwhere(r["grid"])[0, 0]
        print("Y", n, int(y), [int(x) for x in (
            v / lam * n * p, v / lam * p * n, v / lam * (n * p), v * (1/lam) * n * p
        )])
    for lam in (0, -1, np.inf, np.nan):
        r = w.imaging_weights([[1, 1, 0]], [lam], [[1]], [1], width=8, height=8,
                              pixel_scale=0.125)
        print("unphysical", lam, np.argwhere(r["grid"]).tolist())
    for robust in [0.5, 0.125, -0.43, -0.9, 1.5, 2.1]:
        grid = sample([(0, 0), (1, 0)], [2, 3], "briggs", robust=robust)["grid"][0, 16:18]
        factors = [5 * math.exp(-math.log(10) * robust), 5 * 10**(-robust), 5 / 10**robust]
        print("B bits", robust, grid[0].hex(), [
            grid.tobytes() == np.array([1 / (1 + d * (f*f / 2.6)) for d in [2, 3]]).tobytes()
            for f in factors
        ])
    for xy in [[(0, 0), (0, 1), (1, 0)], [(0, 0), (1, 0), (0, 1)]]:
        for level in [1, 1.01]:
            r = sample(xy, [2, 3, 12], rank=(level, 16))
            print("R bits", xy, level, r["grid"][0, 16].hex(),
                  [((0.5 + 1/a + 1/b) / 3 * level).hex() for a, b in [(3, 12), (12, 3)]])
    for vals in [[2**27, 1, 1, 1, 1], [1, 1, 1, 1, 2**27]]:
        xy = [(i, 0) for i in range(5)]
        for order in [xy, xy[::-1]]:
            r = sample(order, vals, "briggs", robust=0)
            print("B order", vals[0], order[0], r["grid"][0, 16 + order[vals.index(2**27)][0]].hex())
    for vals in [[2**54, 2, 2, 2], [2, 2, 2, 2**54]]:
        xy = [(i, 0) for i in range(4)]
        for order in [xy, xy[::-1]]:
            r = sample(order, vals, "briggs", robust=0)
            print("B total", vals[0], order[0], r["grid"][0, 16 + order[vals.index(2**54)][0]].hex())
    for values in [[[2**54, 2], [2, 2]], [[2, 2], [2**54, 2]]]:
        r = w.imaging_weights([[0, 0, 0]]*2, [1, 1], values, [1, 1], "uniform", rank_filter=None)
        print("channel order", values, r["grid"][0, 308].hex())


def golden():
    # Reproduce the public input recipe in tests/test_core_backends.py::test_weights.
    rng = np.random.default_rng(7)
    shape = (5, 3, 4)
    data = (rng.standard_normal(shape) + 1j * rng.standard_normal(shape)).astype("c8")
    weights = rng.uniform(0.5, 2., shape).astype("f4")
    flags = rng.integers(0, 2, shape).astype(bool)
    uvw = rng.uniform(-300, 300, (5, 3))
    q = rng.uniform(0, 2, (5, 3)).astype("f4")
    vis, weight = w.stokes_i(data, weights, flags)
    outputs = {0: vis, 1: weight}
    for i, mode in [(4, "briggs"), (7, "uniform"), (10, "natural")]:
        r = w.imaging_weights(uvw, [.2, .22, .25], q, [1, 1, 0, 1, 1], mode=mode)
        outputs[i], outputs[i+1] = r["weights"], r["grid"]
    path = Path(__file__).resolve().parents[3] / "tests/data/core-backends-golden.npz"
    with np.load(path) as arrays:
        for i, got in outputs.items():
            ref = arrays[f"weights.{i}"]
            print("golden", i, got.dtype == ref.dtype and got.shape == ref.shape
                  and got.tobytes() == ref.tobytes())


if __name__ == "__main__":
    api()
    stokes()
    cells()
    rank()
    rounding()
    golden()
