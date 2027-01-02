# SPDX-License-Identifier: MIT
# ruff: noqa: C408
"""How far a facet's own beam (weights x |g|^2|g|^2) is from the gain-free beam, and the adjoint of the facet operator, on today's gridder."""

import json

import numpy as np
from snel import core_wgridder as W

rng = np.random.default_rng(767)
n, nt, nch = 1024, 20, 16
cell = np.radians(3 / 3600) * (2880 / n)
na = 64
r = np.where(np.arange(na) < 44, rng.rayleigh(300, na), rng.uniform(500, 3900, na))
th = rng.uniform(0, 2 * np.pi, na)
e, nn = r * np.cos(th), r * np.sin(th)
lat = np.radians(-30.7)
dec = np.radians(-45.0)
X = np.stack([-np.sin(lat) * nn, e, np.cos(lat) * nn], 1)
p, q = np.triu_indices(na, 1)
B = X[q] - X[p]
uvw = []
for H in np.linspace(-0.4, 0.4, nt):
    s, c = np.sin(H), np.cos(H)
    R = np.array(
        [
            [s, c, 0],
            [-np.sin(dec) * c, np.sin(dec) * s, np.cos(dec)],
            [np.cos(dec) * c, -np.cos(dec) * s, np.sin(dec)],
        ]
    )
    uvw.append(B @ R.T)
uvw = np.concatenate(uvw)
freq = np.linspace(1.03e9, 1.056e9, nch)
umax = np.abs(uvw).max() * freq[-1] / 299792458
ctr = (
    np.array([(0, 0), (-0.28, 0.22), (0.25, 0.27), (0.1, -0.3)]) * n
)  # facet centres, pixels
i, j = np.mgrid[:n, :n]
idx = np.argmin([(i - n / 2 - a) ** 2 + (j - n / 2 - b) ** 2 for a, b in ctr], 0)
model = np.zeros((n, n))
k = 300
model[rng.integers(20, n - 20, k), rng.integers(20, n - 20, k)] = rng.exponential(
    0.02, k
)
out = {
    "n": n,
    "rows": len(uvw),
    "nchan": nch,
    "cells": len(uvw) * nch,
    "umax_cell": umax * cell,
}
boxes = []
for f in range(4):
    a = np.argwhere(idx == f)
    lo, hi = a.min(0), a.max(0) + 1
    sz = [int(np.ceil((h - l) / 2) * 2) for l, h in zip(lo, hi)]
    c = [int(l + s // 2) for l, s in zip(lo, sz)]
    boxes.append((lo, sz, c))
w = np.ones((len(uvw), nch))
w /= w.sum()
a1 = np.tile(p, nt)
a2 = np.tile(q, nt)
tb = np.repeat(np.arange(nt) // 4, len(p))
res = {}
for s in (0.02, 0.05, 0.1, 0.2):
    a = 1 + s * rng.standard_normal((tb.max() + 1, na, 2))
    S = 0.5 * (a[tb, a1] ** 2 * a[tb, a2] ** 2).sum(1)
    c = (S[:, None] * w).sum()
    g = dict(
        uvw=uvw,
        freq=freq,
        vis=np.ones_like(w, complex),
        npix_x=n,
        npix_y=n,
        pixsize_x=cell,
        pixsize_y=cell,
        epsilon=1e-7,
        flip_v=True,
        flip_w=True,
    )
    P0 = W.vis2dirty(wgt=w, **g)
    P = W.vis2dirty(wgt=w * S[:, None] / c, **g)
    d = abs(P - P0)
    res[s] = dict(
        c=round(float(c), 4),
        max=round(float(d.max()), 5),
        rms=float(f"{np.sqrt((d**2).mean()):.2e}"),
        sidelobe_rms=float(f"{np.sqrt((P0**2).mean()):.2e}"),
    )
# adjoint of the stitched, un-normalised facet operator with two-hand gains
G = rng.normal(1, 0.1, (tb.max() + 1, na, 4, 2)) * np.exp(
    1j * rng.normal(0, 0.5, (tb.max() + 1, na, 4, 2))
)
x = rng.normal(size=(n, n))
y = rng.normal(size=(len(uvw), nch, 2)) + 1j * rng.normal(size=(len(uvw), nch, 2))
Ax = np.zeros_like(y)
Ay = np.zeros((n, n))
o = dict(
    uvw=uvw,
    freq=freq,
    pixsize_x=cell,
    pixsize_y=cell,
    epsilon=1e-7,
    flip_v=True,
    flip_w=True,
)
for f, (lo, sz, cc) in enumerate(boxes):
    sh = dict(center_x=(cc[0] - n // 2) * cell, center_y=-(cc[1] - n // 2) * cell)
    sl = (slice(lo[0], lo[0] + sz[0]), slice(lo[1], lo[1] + sz[1]))
    pad = np.zeros((n + 4, n + 4))
    pad[:n, :n] = np.where(idx == f, x, 0)
    M = W.dirty2vis(dirty=pad[sl], **sh, **o)
    J = G[tb, a1, f] * np.conj(G[tb, a2, f])
    Ax += J[:, None, :] * M[..., None]
    D = W.vis2dirty(
        vis=(np.conj(J)[:, None, :] * y).sum(-1), npix_x=sz[0], npix_y=sz[1], **sh, **o
    )
    full = np.zeros((n + 4, n + 4))
    full[sl] = D
    Ay += np.where(idx == f, full[:n, :n], 0)
a = np.vdot(y, Ax).real
b = (Ay * x).sum()
res["adjoint_rel"] = float(abs(a - b) / (np.linalg.norm(y) * np.linalg.norm(Ax)))
print(json.dumps(res, indent=0))
