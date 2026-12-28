# SPDX-License-Identifier: MIT
"""M12. Synthetic solve interfaces of the 0.7.0 wheel."""

import sys

import numpy as np
from snel import cal_bandpass, cal_gain

sys.tracebacklimit = 0


def solve(kind, *, na=6, nt=1, nc=4, noise=0.2, edit=None, **kw):
    rng = np.random.default_rng(120275)
    a, b = np.triu_indices(na, 1)
    t = np.repeat(np.arange(nt), len(a))
    a, b = np.tile(a, nt), np.tile(b, nt)
    m = np.zeros((len(t), nc, 4), np.complex64)
    m[..., [0, 3]] = 1
    g = (1 + 0.05 * a[:, None]) * (1 + 0.05 * b[:, None])
    phase = (a - b)[:, None] * (0.2 + 0.04 * t[:, None])
    d = m.copy()
    d[..., 0] = g * np.exp(1j * phase)
    d[..., 3] = g * np.exp(1.4j * phase)
    d += noise * (rng.normal(size=d.shape) + 1j * rng.normal(size=d.shape))
    w = np.ones(d.shape, np.float32)
    f = np.zeros(d.shape, bool)
    r = np.zeros(len(t), bool)
    if edit:
        edit(d, m, w, f, r, a, b, t)
    kw.setdefault("positions", np.c_[np.arange(na), np.zeros((na, 2))])
    return kind.solve(d, m, w, f, r, a, b, t, nant=na, **kw)


def mask(x):
    return "/".join("".join(map(str, b.ravel().astype(int))) for b in x)


def display(name, s):
    print(name, mask(s.flags), "bl", mask(s.blperant_ok) if hasattr(s, "blperant_ok") else "-",
          "used", getattr(s, "refant_used", "-"), getattr(s, "used_alternate_refant", "-"))


def lost(d, m, w, f, r, a, b, t):
    r[(a == 0) & (t == 1)] = True


def weak(d, m, w, f, r, a, b, t):
    f[(b == 5) & (a != 0), 0] = True
    d[(a == 0) & (b == 5), 0] = 80 + 30j


def removed(d, m, w, f, r, a, b, t):
    weak(d, m, w, f, r, a, b, t)
    f[b == 5, 0] = True


for kind, tag in [(cal_gain, "G"), (cal_bandpass, "B")]:
    print(tag)
    for opts in [{}, {"positions": None}, {"refant": None}, {"refant": []}, {"refant": [0, 4]},
                 {"refantmode": "strict"}, {"refantmode": "other"},
                 {"refant": 7}, {"minblperant": 7}, {"minsnr": 1e6},
                 {"minsnr": 1e6, "minblperant": 7, "casa_rules": False}]:
        try:
            display(str(opts), solve(kind, nt=4, edit=lost, **opts))
        except (ValueError, TypeError, AttributeError) as exc:
            print(opts, type(exc).__name__, exc)
    for na in [3, 4, 5]:
        display("default" + str(na), solve(kind, na=na))
    for opts in [{"minsnr": 0}, {"minblperant": 0, "minsnr": -1},
                 {"minblperant": 0, "minsnr": 0}, {"minblperant": 0, "minsnr": 3}]:
        display("lost" + str(opts), solve(kind, nt=2, edit=lost, **opts))
    for opts in [{}, {"minsnr": 0}, {"minsnr": 3}]:
        s = solve(kind, noise=1.5 if tag == "G" else .7, **opts)
        display("noisy" + str(opts), s)
    s = solve(kind, edit=weak, nc=1, minsnr=0)
    m = solve(kind, edit=removed, nc=1, minsnr=0)
    display("weak", s)
    print("weak vs removed", np.max(np.abs(s.gains-m.gains)), "snr", s.snr[0, 0, 5])
    display("channel", solve(kind, edit=weak, minsnr=0))
    display("no positions", solve(kind, positions=None, refantmode="strict"))
    display("negative", solve(kind, minsnr=-1, minblperant=7))
    for mbl in [0, 1, 2, 3, 4]:
        try:
            display("pair" + str(mbl), solve(kind, na=2, minblperant=mbl, minsnr=0))
        except (ValueError, TypeError) as exc:
            print("pair", mbl, type(exc).__name__, exc)
    for cut in [-1., 0., 3.]:
        s = solve(kind, minsnr=cut, noise=0.)
        print("clean", cut, s.snr.min(), s.snr.max(), int(s.flags.sum()))
    for arg in [{"refant": -1}, {"refant": [0, 8], "refantmode": "strict"},
                {"refant": [2, 2]}, {"minblperant": -1}]:
        try:
            display("check" + str(arg), solve(kind, **arg))
        except (ValueError, TypeError, OverflowError) as exc:
            print("check", arg, type(exc).__name__, exc)
    uncut = solve(kind, minsnr=0)
    x = uncut.snr
    print("snr", x.dtype, np.round(x.astype(float), 3).tolist())
    level = float(x[0, 0, 3, 0])
    for cut in [float(np.nextafter(np.float32(level), np.float32(0))),
                np.nextafter(level, 0), level, np.nextafter(level, np.inf),
                float(np.nextafter(np.float32(level), np.float32(np.inf))),
                float(np.median(x)), np.inf, np.nan, -1]:
        try:
            s = solve(kind, minsnr=cut)
        except (ValueError, TypeError) as exc:
            print(cut, type(exc).__name__, exc)
            continue
        display(str(cut), s)
        print("  cell", s.flags[0, 0, 3, 0], "gt mismatch", np.count_nonzero(
            s.flags != ~(x > np.float32(cut))), "snr changes",
            np.count_nonzero(s.snr != x), "gain", s.gains[0, 0, 3, 0])
