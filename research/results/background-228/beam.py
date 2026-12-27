"""Analytic: what a reference from n controls on a ring does, from uv coverage alone."""

import math

import numpy as np
from snel import simtruth

C = 299792458.0
xyz, _, _ = simtruth.antenna_table()
x = xyz[:64] if len(xyz) >= 64 else xyz
lon = math.atan2(x[:, 1].mean(), x[:, 0].mean())
i, j = np.triu_indices(len(x), 1)
L = x[j] - x[i]


def uv(H, dec):
    # ITRF -> uvw at Greenwich hour angle
    h = H - lon
    s, c = np.sin(h), np.cos(h)
    sd, cd = math.sin(dec), math.cos(dec)
    return np.stack(
        [
            s * L[:, 0] + c * L[:, 1],
            -sd * c * L[:, 0] + sd * s * L[:, 1] + cd * L[:, 2],
        ],
        1,
    )


dec = math.radians(-60.9)
A = math.pi / 180 / 3600
f = np.linspace(856e6, 1712e6, 32)


def ring(n, r, ph=0.2):
    a = ph + 2 * np.pi * np.arange(n) / n
    return r * A * np.stack([np.cos(a), np.sin(a)], 1)


def beam(U, w, d):  # d (k,2) rad ; U metres
    out = []
    for q in d:
        p = 2 * np.pi * (U @ q)[:, None] * (f / C)
        out.append((w * np.cos(p)).sum() / (w.sum() * len(f)))
    return np.array(out)


H0 = 0.3
snap = uv(H0, dec)
one = np.ones((len(snap), 1))
track = np.concatenate([uv(H0 + h * np.pi / 12, dec) for h in np.linspace(0, 1, 13)])


def tables(U, w, n, r):
    c = ring(n, r)
    b = beam(U, w, c)
    dd = (c[:, None] - c[None]).reshape(-1, 2)
    m = beam(U, w, dd).mean()
    return b.mean(), m


print(
    "ring: leak = share of the source's own flux in its reference (one 8 s snapshot);"
)
print(
    "sig = noise of (f-ref)/(1-leak) over noise of f; k_* = rms offset left / rms offset before, after (f-ref)/(1-leak),"
)
print(
    "for a residual with visibility power: white (sidelobes of many errors) and u^-2, u^-3 (extended flux), coherent sky"
)
# grid track for coherent weighting
cell = 40.0  # wavelengths
UL = (track[:, None, :] * (f / C)[None, :, None]).reshape(-1, 2)
UL[UL[:, 0] < 0] *= -1
g = np.round(UL / cell).astype(int)
key, inv = np.unique(g, axis=0, return_inverse=True)
cnt = np.bincount(inv.ravel())
uc = key * cell
u = np.maximum(np.hypot(*uc.T), cell / 2)


def rho(P, d):
    w = cnt.astype(float) ** 2 * P
    w /= w.sum()
    return np.array([(w * np.cos(2 * np.pi * (uc @ q))).sum() for q in d])


print(
    f"{'r':>5}{'n':>4}{'leak':>8}{'sig':>7}{'white':>8}{'u^-2':>8}{'u^-3':>8}   leak(1h mean)"
)
for r in (15, 30, 60, 120, 300, 600):
    for n in (8, 24):
        b, m = tables(snap, one, n, r)
        bt, _ = tables(track, np.ones((len(track), 1)), n, r) if n == 8 else (np.nan, 0)
        sig = math.sqrt(1 - 2 * b + m) / (1 - b)
        c = ring(n, r)
        dd = (c[:, None] - c[None]).reshape(-1, 2)
        o = []
        for be in (0, 2, 3):
            P = u**-be
            k = 1 - 2 * rho(P, c).mean() + rho(P, dd).mean()
            o.append(math.sqrt(k) / (1 - b))
        print(
            f"{r:5d}{n:4d}{b:8.3f}{sig:7.3f}"
            + "".join(f"{v:8.2f}" for v in o)
            + f"{bt:9.3f}"
        )
