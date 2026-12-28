# SPDX-License-Identifier: MIT
"""Public API observations only. Run with the pinned wheel, then the replacement."""
import hashlib
import inspect
import sys
from dataclasses import is_dataclass
from types import SimpleNamespace

import numpy as np
import snel
from snel import _core, cal_bandpass as b

sys.tracebacklimit = 0


def bits(x):
    a = np.ascontiguousarray(x, dtype="<c8").view("<u4").reshape(-1, 2)
    return " ".join(f"{r:08x}/{i:08x}" for r, i in a)


def strip(a):
    return "".join(str(int(x)) for x in a.ravel())


def edge():
    print("E")
    f = np.array([[int(x) for x in s] for s in (
        "101001110011", "011001010110", "111111111111", "111110111111",
        "100110011101", "001111011110",
    )], bool).reshape(2, 3, 12).transpose(0, 2, 1)
    v = np.arange(f.size).reshape(f.shape)
    z = (v + 1 + 1j * (v + 2)).astype("c8")
    for gap in (0, 1, 2, 3, 4, 99):
        x, y = z.copy(), f.astype("u1", order="C") * 7
        ret = _core.cal_bandpass_fill_gaps(2, 12, 3, gap, x.view("f4").ravel(), y.ravel())
        print(gap, ret, *(strip(row) for row in y.transpose(0, 2, 1).reshape(-1, 12)),
              "kept", x[~f | (y != 0)].tobytes() == z[~f | (y != 0)].tobytes())
    for shape in ((0, 3, 1, 1), (1, 0, 1, 2), (1, 2, 0, 2), (1, 3, 1, 0),
                  (1, 1, 1, 1), (1, 2, 3, 4)):
        call(shape, lambda: b.fill_gaps(np.ones(shape), np.ones(shape), 2))
    for k in (0, 1, 2):
        z = np.array([0xffc12567, 0x80000000, 0x40000000, 0, 0x7fc12345, 0,
                      0x80000000, 0x80000000, 0x40800000, 0, 0xffc00003, 1], "<u4")
        m = np.array([2, 0, 3, 4, 0, 9], "u1")
        _core.cal_bandpass_fill_gaps(1, 6, 1, k, z.view("f4"), m)
        print("retained", k, strip(m), bits(z.view("c8")))
    for k in (0, 1):
        a = np.ones((1, 4, 1, 1), "c8")
        m = np.array([0, 256, 0, -2], "i4").reshape(a.shape)
        print("nonbool", k, strip(b.fill_gaps(a, m, k)[1]))
    for n, t in ((11, 6), (12, 5), (12, 6)):
        call(("core", n, t), lambda: _core.cal_bandpass_fill_gaps(
            1, 3, 2, 2, np.zeros(n, "f4"), np.zeros(t, "u1")))


def call(label, func):
    try:
        ans = func()
        if isinstance(ans, tuple):
            print(label, *[(x.shape, str(x.dtype), x.flags.c_contiguous,
                            strip(x) if x.dtype == bool else "") for x in ans])
        else:
            print(label, ans)
    except Exception as exc:
        print(label, type(exc).__name__, str(exc))


def buffers():
    print("U")
    a, m = np.ones(12, "f4"), np.zeros(6, "u1")

    def native(x=a, f=m, k=1):
        return _core.cal_bandpass_fill_gaps(1, 3, 2, k, x, f)

    call("rank", lambda: native(a.reshape(3, 4), m.reshape(2, 3)))
    call("sol stride", lambda: native(np.ones(24, "f4")[::2]))
    call("flag stride", lambda: native(f=np.zeros(12, "u1")[::2]))
    call("double", lambda: native(a.astype("f8")))
    call("bool flags", lambda: native(f=m.astype(bool)))
    for limit in (-1, True, 1.0):
        call(("native", limit), lambda: native(k=limit))
    for dim in ((0, 2, 1), (1, 0, 1), (1, 3, 0)):
        call(dim, lambda: _core.cal_bandpass_fill_gaps(*dim, 3, a[:0], m[:0]))
    for arg in (a, m):
        arg.flags.writeable = False
        call(("readonly", arg.dtype), lambda: native(k=0))
        arg.flags.writeable = True
    for packed in (False, True):
        z = np.ones((2, 6, 2, 2), "c8")
        if packed:
            z = z.swapaxes(1, 2).copy().swapaxes(1, 2)
        z.flags.writeable = False
        for k in (0, 1):
            call(("readonly packed", packed, k), lambda: b.fill_gaps(z, np.zeros(z.shape), k))
    f = np.array([[[0, 1], [1, 1], [0, 1], [0, 1]]], bool)
    for extra in (None, [0, 0, 2, 0], True, [0, 1]):
        call(("union", extra), lambda: b.filled_channels(SimpleNamespace(flags=f), extra))


def api():
    print("I", snel.__version__, np.__version__)
    for func in (_core.cal_bandpass_fill_gaps, b.BandpassSolution, b.fill_gaps,
                 b.filled_channels, b.solve, b.bandpass, b.to_caltable, b.table_solutions):
        print(func.__name__, inspect.signature(func))
    gains = np.ones((1, 3, 1, 2), "c8")
    flags = np.zeros(gains.shape, bool)
    zeros = np.zeros(gains.shape, "f4")
    args = (gains, flags, zeros, zeros, flags, 1, .5, np.zeros(1, "i4"), False, flags[..., 0])
    first, second = b.BandpassSolution(*args), b.BandpassSolution(*args)
    first.iterations = 2
    print("I dataclass", is_dataclass(first), first.iterations, first.settings, second.settings,
          first.settings is second.settings)
    g = np.full((2, 5, 2, 2), 1 + 3j, "c16")
    f = np.zeros_like(g, "i4")
    f[:, 2] = -3
    for k in (-1, 0, 1, 1.0, 1.5, True, False, np.bool_(False), np.int64(2), "2",
              None, np.nan, np.inf, "abc", 2**64):
        call(repr(k), lambda: b.fill_gaps(g, f, k))
    call("rank", lambda: b.fill_gaps(g[0], f[0], 2))
    call("flags", lambda: b.fill_gaps(g, f[:1], 0))
    call("lists", lambda: b.fill_gaps(g.tolist(), f.tolist(), 1))
    print("strides", [x.strides for x in b.fill_gaps(
        np.ones((2, 5, 3, 2), "c8"), np.zeros((2, 5, 3, 2), bool), 1)])
    for shape in ((1, 6, 1, 2), (2, 6, 2, 2), (2, 6, 1, 1)):
        a = np.ones(shape, "c8")
        m = np.zeros(shape, bool)
        m[:, 1:3] = True
        a[m] = 9j
        for k in (0, 2):
            x, y = b.fill_gaps(a, m, k)
            print("sharing", shape, k, np.shares_memory(x, a), np.shares_memory(y, m),
                  "input", a[0, 1, 0, 0], m.sum(), "out", x[0, 1, 0, 0], y.sum())
    for layout in ("C", "AC", "readonly"):
        a = np.ones((2, 5, 2, 2), "c8")
        m = np.zeros_like(a, bool)
        m[:, 2] = True
        a[m] = 9j
        if layout == "AC":
            a = a.transpose(0, 2, 1, 3).copy().transpose(0, 2, 1, 3)
        if layout == "readonly":
            a = a[:, :, :1, :].copy()
            a.flags.writeable = False
            m = m[:, :, :1, :]
        call(layout, lambda: b.fill_gaps(a, m, 2))
        print("mutated", a[m][0])
    for rows in (["10101", "11111"], ["11111", "11111"], ["11011", "00000"]):
        flags = np.array([[int(x) for x in s] for s in rows], bool)[:, :, None]
        table = SimpleNamespace(flags=flags)
        for extra in (None, np.arange(5) == 1):
            call(("channels", rows, extra is not None), lambda: b.filled_channels(table, extra))


def special():
    print("S")
    neg = complex(-1, -0.0)
    for a, c, n in (
        (1, 4j, 2), (1, -1, 1), (-1, 1, 1), (1, neg, 1), (neg, 1, 1),
        (1j, -1j, 1), (-1j, 1j, 1), (-1, neg, 1),
        (-1+1j, -2-2j, 3), (-1-1j, -2+2j, 3), (1-2j, -1+2j, 2),
        (0, 2j, 1), (2j, 0, 1), (0, 0, 1), (complex(-0., -0.), 2, 1),
        (np.nan, 2, 1), (-np.nan, 2, 1), (2, complex(0, np.nan), 1),
        (np.inf, 2, 1), (2, np.inf, 1),
        (3e20+4e20j, 5e20, 1), (3e-30+4e-30j, 5e-30, 1),
        (1.234567+2.345678j, 3.456789-4.567891j, 4),
        (1, 1.0000001192092896, 1), (1.0000001192092896, 1.000000238418579, 1),
    ):
        g = np.array([a] + [complex(np.nan, -77)] * n + [c], "c8")[None, :, None, None]
        f = np.ones_like(g, bool)
        f[:, [0, -1]] = False
        x, y = b.fill_gaps(g.copy(), f.copy(), n)
        print(repr(a), repr(c), strip(y), bits(x[0, 1:-1]), x[0, 1:-1].ravel())


def exceptional_words():
    # Cross signed zero, ordinary numbers, tiny values, infinities and distinct
    # quiet NaN payloads. Every spectrum has one bounded hole and a bad edge.
    words = np.array([
        [0, 0], [0x80000000, 0], [0, 0x80000000], [0x80000000, 0x80000000],
        [0x3f800000, 0], [0xbf800000, 0], [1, 2], [0x7f7fffff, 0x7f7fffff],
        [0x7f800000, 0], [0xff800000, 0], [0x7fc12345, 0x80000000],
        [0x3f800000, 0xffc12567],
    ], "<u4")
    endpoints = words.view("<c8").ravel()
    z = np.full((len(words)**2, 4, 1, 1), endpoints[-1], "<c8")
    z[:, 0, 0, 0] = np.repeat(endpoints, len(words))
    z[:, 2, 0, 0] = np.tile(endpoints, len(words))
    f = np.broadcast_to(np.array([0, 1, 0, 1], bool)[None, :, None, None], z.shape)
    for k in (0, 1):
        x, y = b.fill_gaps(z.copy(), f.copy(), k)
        c, m = z.copy(), f.astype("u1", order="C")
        _core.cal_bandpass_fill_gaps(len(c), 4, 1, k, c.view("f4").ravel(), m.ravel())
        assert x.tobytes() == c.tobytes() and y.tobytes() == m.tobytes()
        assert x[~f | y].tobytes() == z[~f | y].tobytes()
        assert np.all(y[:, 3]) and not y[:, (0, 2)].any()
        assert np.all(y[:, 1] == (k == 0))
        u = x.copy().view("<u4")
        mask = (f & ~y) & np.isnan(u.view("<f4"))
        u[mask] &= 0x7fffffff
        print("N", k, "computed NaNs", int(mask.sum()), "digest",
              hashlib.sha256(y.tobytes() + u.tobytes()).hexdigest())
        print("N", k, "last four midpoints", bits(x[-4:, 1]))


def random():
    print("R")
    for shape in ((1, 2, 1, 1), (1, 13, 4, 2), (3, 65, 5, 3), (2, 257, 7, 2)):
        rng = np.random.default_rng(27713)
        h = hashlib.sha256()
        count = 0
        for k in (0, 1, 2, 3, 7, 70, 300):
            for p in (0.12, 0.5, 0.93):
                z = (rng.normal(size=shape) + 1j * rng.normal(size=shape)).astype("<c8")
                f = rng.random(shape) < p
                x, y = b.fill_gaps(z.copy(), f.copy(), k)
                c = z.transpose(0, 2, 1, 3).copy()
                m = f.transpose(0, 2, 1, 3).astype("u1", order="C")
                t, n, a, r = shape
                _core.cal_bandpass_fill_gaps(t*a, n, r, k, c.view("f4").ravel(), m.ravel())
                assert x.tobytes() == c.transpose(0, 2, 1, 3).tobytes()
                assert y.tobytes() == m.transpose(0, 2, 1, 3).tobytes()
                kept = ~f | y
                assert x[kept].tobytes() == z[kept].tobytes()
                assert np.isfinite(x).all()
                count += int((f & ~y).sum())
                h.update(y.tobytes())
                h.update(x.tobytes())
        print(shape, count, h.hexdigest())


if __name__ == "__main__":
    api()
    buffers()
    edge()
    special()
    exceptional_words()
    random()
