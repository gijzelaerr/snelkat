# SPDX-License-Identifier: MIT
# ruff: noqa: B023, C408
"""Facets on today's gridder, public interface only (synthetic)."""

import json
import sys
import time

import numpy as np
from snel import core_wgridder as W

rng = np.random.default_rng(767)
n = int(sys.argv[1])
nt = int(sys.argv[2])
nch = int(sys.argv[3])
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
out["boxes"] = [b[1] for b in boxes]
kw = dict(uvw=uvw, freq=freq, pixsize_x=cell, pixsize_y=cell, flip_v=True, flip_w=True)


def sub(img, b):
    (lo, sz, _c) = b
    o = np.zeros(sz, img.dtype)
    v = img[lo[0] : lo[0] + sz[0], lo[1] : lo[1] + sz[1]]
    o[: v.shape[0], : v.shape[1]] = v
    return o


w = np.ones((len(uvw), nch), np.float32) / (len(uvw) * nch)
for eps, single in ((1e-4, True), (1e-7, False)):
    T = np.float32 if single else np.float64
    CT = np.complex64 if single else np.complex128
    k2 = dict(kw, epsilon=eps)
    ref = W.dirty2vis(dirty=model.astype(np.float64), **dict(kw, epsilon=1e-11))

    def tm(fn):
        best = 1e9
        for _ in range(2):
            t = time.perf_counter()
            x = fn()
            best = min(best, time.perf_counter() - t)
        return x, best

    full, tf = tm(lambda: W.dirty2vis(dirty=model.astype(T), **k2))
    tot = np.zeros(full.shape, CT)
    tp = []
    whole = 0
    for f, b in enumerate(boxes):
        mf = sub(np.where(idx == f, model, 0), b).astype(T)
        v, t = tm(
            lambda: W.dirty2vis(
                dirty=mf,
                center_x=(b[2][0] - n // 2) * cell,
                center_y=-(b[2][1] - n // 2) * cell,
                **k2,
            )
        )
        tot += v
        tp.append(t)
    rms = np.sqrt(np.mean(abs(ref) ** 2))
    g = dict(
        wgt=w,
        pixsize_x=cell,
        pixsize_y=cell,
        epsilon=eps,
        uvw=uvw,
        freq=freq,
        flip_v=True,
        flip_w=True,
    )
    vis = ref.astype(CT)

    def gr(nx, ny, cx, cy):
        r = W.vis2dirty(vis=vis, npix_x=nx, npix_y=ny, center_x=cx, center_y=cy, **g)
        return r[0] if isinstance(r, tuple) else r

    D, tg = tm(lambda: gr(n, n, 0.0, 0.0))
    S = np.zeros_like(D)
    tgf = []
    for f, b in enumerate(boxes):
        d, t = tm(
            lambda: gr(*b[1], (b[2][0] - n // 2) * cell, -(b[2][1] - n // 2) * cell)
        )
        tgf.append(t)
        full_ = np.zeros((n + 4, n + 4), D.dtype)
        lo, sz = b[0], b[1]
        full_[lo[0] : lo[0] + sz[0], lo[1] : lo[1] + sz[1]] = d
        full_ = full_[:n, :n]
        S[idx == f] = full_[idx == f]
    out[f"eps{eps:g}"] = {
        "single": single,
        "predict_full_err": float(np.sqrt(np.mean(abs(full - ref) ** 2)) / rms),
        "predict_facets_err": float(np.sqrt(np.mean(abs(tot - ref) ** 2)) / rms),
        "image_facets_vs_full_max_over_peak": float(abs(S - D).max() / abs(D).max()),
        "predict_s": [round(tf, 3), [round(x, 3) for x in tp]],
        "grid_s": [round(tg, 3), [round(x, 3) for x in tgf]],
        "ratio_predict": sum(tp) / tf,
        "ratio_grid": sum(tgf) / tg,
    }
print(json.dumps(out, indent=1))
