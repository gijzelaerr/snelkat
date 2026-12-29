"""M26 black-box transcript for the public snel.mask array interface."""
import math
from inspect import signature


def show(name, fn, *args, **kw):
    try:
        value = fn(*args, **kw)
        if isinstance(value, np.ndarray):
            print(name, value.dtype, value.astype(int).tolist())
        else:
            print(name, value)
    except Exception as exc:
        print(name, type(exc).__name__, str(exc).splitlines()[0])


def scales():
    # Test a quantile hypothesis on constant data and a monotone ramp.
    z = np.linspace(-10.0, 10.0, 1000)
    phi = np.array([0.5 + 0.5 * math.erf(t / math.sqrt(2)) for t in z])
    cases = [*range(2, 130), 256, 500]
    miss, reciprocal, ties = [], [], []
    for b in cases:
        q = abs(np.interp(0.5, 1 - (1 - phi) ** (b * b), z))
        x = -np.linspace(0.01, 3, 150, dtype="f4").reshape(10, 15)
        actual, median = m.noise_map(x, b)
        depth = -m.minimum_filter(x, b).astype("f8")
        predicted = depth / q
        if (np.median(predicted).tobytes() != np.float64(median).tobytes()
                or np.maximum(predicted, median).tobytes() != actual.tobytes()):
            miss.append(b)
        if np.maximum(depth * (1 / q), median).tobytes() != actual.tobytes():
            reciprocal.append(b)
        unit = -np.ones((5, 7))
        sigma = m.noise_map(unit, b)[1]
        if b in (2, 3, 5, 8, 13, 50, 64, 128, 500):
            print("A1", b, float(q), sigma, actual.dtype, type(median).__name__)
        for t in (1.0, 6.5, 3.17):
            level = t * sigma
            unit[2, 2:5] = [np.nextafter(level, 0), level, np.nextafter(level, np.inf)]
            if m.make_mask(unit, t, b)[2, 2:5].tolist() != [False, False, True]:
                ties.append((b, t))
    print("A1", len(cases), "division misses", miss, "reciprocal misses", len(reciprocal),
          "ties missed", ties)


def image():
    ramp = np.arange(1, 7, dtype="f4").reshape(1, 6)
    for b in (1, 2, 3, 4, 7, 50):
        f = m.minimum_filter
        print("A2", b, f(ramp, b)[0].tolist(), f(-ramp.T, b)[:, 0].tolist())
    v = np.arange(20, dtype=">f4").reshape(4, 5)
    v[2, 2] = -8
    show("A2", m.minimum_filter, v, 2)
    for b in (-1, 0, 1.5):
        show("A2", m.minimum_filter, ramp, b)
    for dtype in ("i2", "i4", "u1", "?"):
        show("A2 " + dtype, m.minimum_filter, ramp.astype(dtype), 3)
    show("A2 empty", m.minimum_filter, np.empty((0, 3)), 3)
    for x in ([-1, 0, 1, 2, 5, 0], [0, 0, 0, 0], [-1e-13, 1, 1, 1, 0, 1],
              [1, 1, 1, 1], [np.nan, -1, -1, -2, 0, 1, np.inf, -np.inf]):
        for b in (1, 2, 3):
            data = np.array([x], dtype="f8")
            before = data.tobytes()
            n, r = m.noise_map(data, b)
            print("A3", x, b, m.minimum_filter(data, b)[0].tolist(), n[0].tolist(),
                  r, before == data.tobytes())
    for bad in (np.inf, -np.inf, np.nan):
        print("A3", bad, m.noise_map(np.full((4, 6), bad), 3)[1])
    for t in (-1, 0, 6.5):
        data = np.zeros((5, 10))
        data[2, 1:9] = [-np.inf, -2, -1, 0, 1, 2, np.inf, np.nan]
        print("A4", t, np.flatnonzero(m.make_mask(data, t, 3)[2]).tolist())
    data = -np.ones((5, 7))
    data[0, 1] = data[1, 2] = data[-1, -2] = data[2, 3] = 20
    for opts in ({}, dict(dilate_radius=1), dict(merge=[np.ones_like(data)]),
                 dict(number_islands=True, extract_islands=[2])):
        info = {"tag": 1}
        out = m.make_mask(data, **opts, info=info)
        print("A4", list(opts), info, out.dtype, out.sum(), np.argwhere(out)[:8].tolist())
    for shape in ((1, 6), (2, 4), (4, 2), (4, 5)):
        print("A4", shape, m.make_mask(np.ones(shape)).sum())
    for opts in ({}, dict(image=data, mask=data), dict(image=data[None]), dict(mask=data[0])):
        show("A4", m.make_mask, **opts)

    x = np.random.default_rng(426).normal(size=(42, 39)).astype("f4")
    x[::3, :] = 1
    x[:, 2::4] = np.nan
    x[1::6, 5::8] = np.inf
    x[1::10, 7::10] = -np.inf
    y = x.copy()
    y[~np.isfinite(x)] = 0
    inside = np.pad(np.ones((40, 37), bool), 1)
    for b in (1, 2, 3, 4, 8, 13, 50):
        n, r = m.noise_map(x, b)
        clean, _ = m.noise_map(y, b)
        print("A10", b, n.tobytes() == clean.tobytes(), r,
              np.count_nonzero(m.make_mask(x, 6.5, b) != ((x > 6.5 * n) & inside)))
    show("A10 3D", m.minimum_filter, np.arange(1.0, 13).reshape(2, 3, 2), 2)
    show("A10 1D", m.minimum_filter, ramp[0], 2)
    show("A10 3D labels", m.label, np.ones((1, 2, 3)))
    show("A10 signed", m.make_mask, np.ones((3, 4), "i2"))


def edits():
    ids = np.array([[1, 1, 0, -2, 0, 0], [0, 0, 0, 0, 0, 0],
                    [0, 0, 3, 0, 1, 1], [0, 0, 0, 0, 0, 1]], "i4")
    bridge = np.array([[2, 0, 7, 0, 4], [1, 9, 9, 0, 0], [0, 0, 0, 1, 1]])
    for x in [ids, bridge, np.zeros((2, 3)), np.array([[1, np.nan, 0], [0, 0, np.inf]])]:
        a, count = m.label(x)
        print("A5", a.dtype, a.tolist(), type(count).__name__, count)
    for k in (-1, 0, 1, 2, 3, 4):
        kept = m.islands_at_least(ids, k)
        print("A5", k, kept.dtype, kept.sum(), m.islands_at_least(bridge, k).sum())
    for opts in ({}, dict(number_islands=True, remove_islands=[1]),
                 dict(number_islands=True, minimum_size=2), dict(number_islands=True,
                 remove_islands=[1], extract_islands=[1, 3, 4], minimum_size=2),
                 dict(remove_islands=[1]), dict(extract_islands=[1, 1, 55]),
                 dict(remove_islands=["1"]), dict(extract_islands=["1"]),
                 dict(make_binary=True), dict(invert=True), dict(minimum_size=-1),
                 dict(dilate_radius=-1), dict(erode_iterations=-1)):
        before, info = ids.tobytes(), {}
        out = m.make_mask(mask=ids, info=info, **opts)
        print("A6", opts, info, out.dtype, out[ids != 0].astype(int).tolist(),
              np.count_nonzero(out), before == ids.tobytes(), np.shares_memory(out, ids))
    for x in (np.array([[0, -1.9, 0.5, 2, 3.5, 1, np.inf, -np.inf, np.nan]]), ids > 0):
        show("A6 input", m.make_mask, mask=x)
    other = np.array([[0, np.nan, 0.3, -1, 2, 1, 0, np.inf, 0]])
    show("A7 merge", m.make_mask, mask=np.zeros_like(other), merge=[other])
    show("A7 subtract", m.make_mask, mask=np.full_like(other, 2), subtract=[other])
    show("A7 order", m.make_mask, mask=ids, merge=[ids, np.ones((1, 6))],
         subtract=[ids, np.eye(4, 6)], number_islands=True)
    show("A7 bad shape", m.make_mask, mask=ids, merge=[np.ones((4, 2))])
    dot = np.zeros((11, 11), bool)
    dot[5, 5] = True
    yy, xx = np.indices(dot.shape)
    for r in (-1, 0, 1, 2, 3, 4, 10):
        d, e = m.dilate(dot, r), m.erode(~dot, r)
        print("A8", r, d.dtype, d.sum(), np.array_equal(d, (yy-5)**2+(xx-5)**2 <= max(r, 0)**2),
              e.dtype, e.sum())
    for r in (1.9, "2"):
        print("A8 conversion", repr(r), m.dilate(dot, r).sum(), m.erode(~dot, r).sum())
    show("A8 edge", m.dilate, np.eye(4, 6, dtype=bool)[:1], 2)
    show("A8 erosion", m.erode, np.ones((5, 5)), 2)
    show("A8 cross", m.erode, np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]]))
    for gap in ((0, 0), (0, 1)):
        ring = np.ones((3, 3))
        ring[gap] = ring[1, 1] = 0
        show("A8 hole", m.fill_holes, ring)
    # Compare observable orders on one input that separates each adjacent pair.
    rng = np.random.default_rng(30226)
    x = rng.random((16, 17)) < 0.34
    steps = [lambda v: m.islands_at_least(v, 3), np.logical_not,
             lambda v: m.dilate(v, 1), lambda v: m.erode(v, 2), m.fill_holes]
    out = m.make_mask(mask=x, minimum_size=3, invert=True, dilate_radius=1,
                      erode_iterations=2, fill=True)
    for i in range(-1, 4):
        order = steps.copy()
        if i >= 0:
            order[i], order[i+1] = order[i+1], order[i]
        y = x
        for operation in order:
            y = operation(y)
        print("A9 swap", i, np.count_nonzero(out != y))


if __name__ == "__main__":
    try:
        import numpy as np
        import snel.mask as m

        print("A0", m.DEFAULT_THRESHOLD, m.DEFAULT_BOXSIZE)
        for key in dir(m):
            if key[0].islower() and callable(getattr(m, key)):
                print("A0", key, signature(getattr(m, key)))
        scales()
        image()
        edits()
    except BaseException as exc:
        print(type(exc).__name__, str(exc).split("\n")[0])
        raise SystemExit(1) from None
