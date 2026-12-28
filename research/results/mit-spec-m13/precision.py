# SPDX-License-Identifier: MIT
"""Distinguish arithmetic hypotheses on fixed positions of single holes."""
import math
import sys

import numpy as np
from snel import _core

sys.tracebacklimit = 0
F = np.float32


def observe(a, b, span, offset):
    z = np.zeros((len(a), span + 1), "c8")
    z[:, 0], z[:, -1] = a, b
    m = np.ones(z.shape, "u1")
    m[:, (0, -1)] = 0
    _core.cal_bandpass_fill_gaps(len(a), span + 1, 1, span, z.view("f4").ravel(), m.ravel())
    assert not m.any()
    return z[:, offset].copy()


def compare(name, actual, hypotheses):
    print(name, len(actual), "unequal words",
          *(np.count_nonzero(actual.view("u4") != h.view("u4")) for h in hypotheses))


def scalar(func, *args):
    return np.array([func(*v) for v in zip(*args)], "f4")


def order():
    rng = np.random.default_rng(1301)
    a, b = rng.uniform(0, 10, (2, 4096)).astype("f4")
    for s, k in ((7, 3), (11, 7), (73, 70)):
        x = observe(a, b, s, k).real
        d = b - a
        compare(("A", s, k), x, (
            a + d / s * k, a + d * F(k/s), a + d*k / s,
            a * F(1-k/s) + b * F(k/s), (a.astype(float) + d.astype(float)*k/s).astype("f4"),
            np.cumsum(np.column_stack((a, np.tile(d[:, None] / s, (1, k)))), axis=1)[:, -1],
        ))
    z = (a + 1j * b).astype("c8")
    x = observe(z, z.conj(), 2, 1)
    compare("H", x.real, (scalar(math.hypot, a, b), np.hypot(a, b),
                           np.sqrt(a*a + b*b), np.abs(z)))
    print("H nonzero imag", np.count_nonzero(x.imag))


def angles():
    rng = np.random.default_rng(1302)
    # ±45 to ±135 degrees, equal radii. Test a single non-midpoint.
    s, k = 11, 7
    z = np.exp(1j * rng.uniform(-np.pi, np.pi, 4096)).astype("c8")
    z = z[np.abs(z.real) < 0.7071]
    x = observe(z, z.conj(), s, k)
    h = scalar(math.hypot, z.real, z.imag)
    for label, p in (("scalar", scalar(math.atan2, z.imag, z.real)), ("numpy", np.angle(z))):
        d = -2*p
        shortened = (d.astype(float) - np.sign(d).astype(float)*math.tau).astype("f4")
        alt = d - np.sign(d)*F(math.tau)
        for side, mask, u in (("near", z.real > 0, d), ("far", z.real < 0, shortened),
                              ("far-f32", z.real < 0, alt)):
            for fn in ("cos", "sin"):
                y = x.real if fn == "cos" else x.imag
                probes = (p + u/s*k, p + u*F(k/s), p + u*k/s, p + u/s*k)
                compare((label, side, fn), y[mask], [
                    (h * (scalar(getattr(math, fn), q) if j < 3 else getattr(np, fn)(q)))[mask]
                    for j, q in enumerate(probes)
                ])


def asymmetric():
    # Only the position 5/9. Is the angle subtraction rounded before wrapping?
    rng = np.random.default_rng(1303)
    z, w = rng.standard_normal((2, 8192, 2)).astype("f4").view("c8").reshape(2, -1)
    got = observe(z, w, 9, 5)
    a, b = [scalar(math.hypot, v.real, v.imag) for v in (z, w)]
    p, q = [scalar(math.atan2, v.imag, v.real) for v in (z, w)]
    t = F(5/9)
    h = a + (b - a)*t
    raw = q.astype(float) - p.astype(float)
    for name, delta in (("D32", (q - p).astype(float)), ("D64", raw)):
        r = (delta - np.rint(delta / math.tau)*math.tau).astype("f4")
        angle = p + r*t
        unit = np.exp(1j*angle)
        for fn, x, v in ((math.cos, got.real, unit.real), (math.sin, got.imag, unit.imag)):
            y = scalar(fn, angle)
            compare((name, fn.__name__), x, (h*v, h*y, h*getattr(np, fn.__name__)(angle),
                    (h * np.array([fn(v) for v in angle])).astype("f4")))
    for sign in (1, -1):
        eps = np.array([0, 1e-8, 2e-8, 4e-8, 8e-8, 1.6e-7, 3.2e-7], "f4")
        a = np.ones_like(eps, "c8")
        a.imag = eps*sign
        b = np.full_like(a, -1)
        b.imag = F(0)*sign
        print("tie", sign, observe(a, b, 2, 1).imag)


if __name__ == "__main__":
    order()
    angles()
    asymmetric()
