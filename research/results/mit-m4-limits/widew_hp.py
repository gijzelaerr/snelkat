# SPDX-License-Identifier: MIT
"""Wide-w case at eps 1e-12: is the float64 direct sum the cause of the miss? Reference in 50-digit decimal
arithmetic (stdlib decimal; phase reduced mod 1 turn before cos/sin) on a subset of pixels and rows."""
import json, sys
from decimal import Decimal as Dm, getcontext
import numpy as np
sys.path.insert(0, sys.argv[1])
import limits_probe as P
getcontext().prec = 50
C = Dm(299792458)
rng = np.random.default_rng(259)
nrow, nchan, nx, ny, px, py = 512, 4, 256, 256, 1.2e-3, 1.2e-3
uvw = rng.uniform(-2000.0, 2000.0, (nrow, 3)); uvw[:, 2] *= 40.0
freq = np.linspace(0.9e9, 1.2e9, nchan)
vis = rng.normal(size=(nrow, nchan)) + 1j * rng.normal(size=(nrow, nchan))
wgt = rng.uniform(0.2, 1.0, (nrow, nchan)); mask = (rng.random((nrow, nchan)) > 0.2).astype("u1")
sky = np.zeros((nx, ny)); idx = rng.integers(0, nx * ny, 40); sky.ravel()[idx] = rng.normal(size=40)
kw = dict(uvw=uvw, freq=freq, pixsize_x=px, pixsize_y=py, wgt=wgt, mask=mask, epsilon=1e-12, do_wgridding=True,
          divide_by_n=True, center_x=0.0, center_y=0.0)
tools = {"snelkat-0.7.0": (P.wheel, {}), "ducc0-0.42.0": (P.ducc, {"flip_w": True})}
outs = {t: (a.vis2dirty(vis=vis, npix_x=nx, npix_y=ny, **kw, **e), a.dirty2vis(dirty=sky, **kw, **e)) for t, (a, e) in tools.items()}
Dd = P.direct_dirty(uvw, freq, vis, wgt, mask, nx, ny, px, py, 0.0, 0.0, True)
Dv = P.direct_vis(uvw, freq, sky, wgt, mask, px, py, 0.0, 0.0, True)

def lmn(ix, iy):
    l = Dm(int(ix - nx // 2)) * Dm(px); m = Dm(int(iy - ny // 2)) * Dm(py)
    r2 = l * l + m * m; nm1 = -r2 / (1 + (1 - r2).sqrt()); return l, m, nm1, 1 + nm1

def turns(u, v, w, f, l, m, nm1):
    t = Dm(f) / C * (Dm(u) * l + Dm(v) * m + Dm(w) * nm1)
    return float(t - t.to_integral_value())

prs = np.random.default_rng(7)
pix = [(int(a), int(b)) for a, b in zip(prs.integers(0, nx, 60), prs.integers(0, ny, 60))]
# corners too, where n-1 and w terms are largest
pix += [(0, 0), (nx - 1, ny - 1), (0, ny - 1), (nx - 1, 0)]
hp_d = []
for ix, iy in pix:
    l, m, nm1, n = lmn(ix, iy); s = 0.0
    for r in range(nrow):
        for c in range(nchan):
            if not mask[r, c]: continue
            ph = 2 * np.pi * turns(uvw[r, 0], uvw[r, 1], uvw[r, 2], freq[c], l, m, nm1)
            s += wgt[r, c] * (vis[r, c].real * np.cos(ph) - vis[r, c].imag * np.sin(ph))
    hp_d.append(s / float(n))
hp_d = np.array(hp_d)
rows = [int(r) for r in prs.integers(0, nrow, 60)]
src = [(int(i // ny), int(i % ny)) for i in np.flatnonzero(sky.ravel())]
hp_v = []
for r in rows:
    for c in range(nchan):
        acc = 0j
        for ix, iy in src:
            l, m, nm1, n = lmn(ix, iy)
            ph = -2 * np.pi * turns(uvw[r, 0], uvw[r, 1], uvw[r, 2], freq[c], l, m, nm1)
            acc += sky[ix, iy] / float(n) * complex(np.cos(ph), np.sin(ph))
        hp_v.append(acc * wgt[r, c] * mask[r, c])
hp_v = np.array(hp_v)
pd, pv = np.max(np.abs(Dd)), np.max(np.abs(Dv))
sel_d = (np.array([p[0] for p in pix]), np.array([p[1] for p in pix]))
sel_v = (np.repeat(rows, nchan), np.tile(np.arange(nchan), len(rows)))
res = {"pixels": len(pix), "vis": len(hp_v),
       "f64_direct_vs_hp": {"dirty_max_over_peak_eps": float(np.max(np.abs(Dd[sel_d] - hp_d)) / pd / 1e-12),
                            "vis_max_over_peak_eps": float(np.max(np.abs(Dv[sel_v] - hp_v)) / pv / 1e-12)}}
for t, (d, v) in outs.items():
    res[t] = {"vs_f64_direct": {"dirty": float(np.max(np.abs(d[sel_d] - Dd[sel_d])) / pd / 1e-12),
                                "vis": float(np.max(np.abs(v[sel_v] - Dv[sel_v])) / pv / 1e-12)},
              "vs_hp": {"dirty": float(np.max(np.abs(d[sel_d] - hp_d)) / pd / 1e-12),
                        "vis": float(np.max(np.abs(v[sel_v] - hp_v)) / pv / 1e-12)},
              "rms_vs_hp": {"dirty": float(np.sqrt(np.mean((d[sel_d] - hp_d) ** 2)) / np.sqrt(np.mean(Dd ** 2)) / 1e-12),
                            "vis": float(np.sqrt(np.mean(np.abs(v[sel_v] - hp_v) ** 2)) / np.sqrt(np.mean(np.abs(Dv) ** 2)) / 1e-12)}}
print(json.dumps(res, indent=1))
