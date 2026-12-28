# SPDX-License-Identifier: MIT
"""M4 accuracy limits, black box: snelkat 0.7.0 and ducc0 0.42.0 against a direct Fourier sum.

Limits proposed 2026-12-28 (eps = accuracy asked for), errors against the direct sum:
  rms error <= 1 eps of the direct rms; largest error <= 3 eps of the direct peak;
  cancelling inputs: largest error <= 3 eps of the summed absolute input;
  against ducc0 (only where a direct sum is too big): <= 2 eps rms, 6 eps largest.
Public APIs only. n-1 in the stable form -r^2/(1+sqrt(1-r^2)).
"""
import json, sys, time
import numpy as np
import ducc0
import snel
from ducc0 import wgridder as ducc
from snel import core_wgridder as wheel

C = 299792458.0


def coords(nx, ny, px, py, cx, cy):
    l = (np.arange(nx) - nx // 2) * px + cx
    m = (np.arange(ny) - ny // 2) * py + cy
    L, M = np.meshgrid(l, m, indexing="ij")
    r2 = L * L + M * M
    nm1 = -r2 / (1 + np.sqrt(1 - r2))
    return L.ravel(), M.ravel(), nm1.ravel()


def direct_dirty(uvw, freq, vis, wgt, mask, nx, ny, px, py, cx, cy, divn):
    L, M, N = coords(nx, ny, px, py, cx, cy)
    ww = (wgt * mask) * vis  # (nrow, nchan)
    out = np.zeros(L.size)
    lmn = np.stack([L, M, N], 1)
    for c, f in enumerate(freq):
        sel = ww[:, c] != 0
        if not sel.any():
            continue
        u = uvw[sel] * (f / C)
        v = ww[sel, c]
        for s in range(0, L.size, 4096):
            ph = 2j * np.pi * (lmn[s:s + 4096] @ u.T)
            out[s:s + 4096] += (np.exp(ph) @ v).real
    if divn:
        out /= N + 1
    return out.reshape(nx, ny)


def direct_vis(uvw, freq, sky, wgt, mask, px, py, cx, cy, divn):
    nx, ny = sky.shape
    L, M, N = coords(nx, ny, px, py, cx, cy)
    s = sky.ravel() / ((N + 1) if divn else 1)
    keep = s != 0
    lmn = np.stack([L, M, N], 1)[keep]
    s = s[keep]
    out = np.zeros((len(uvw), len(freq)), complex)
    for c, f in enumerate(freq):
        u = uvw * (f / C)
        for r in range(0, len(u), 256):
            ph = -2j * np.pi * (u[r:r + 256] @ lmn.T)
            out[r:r + 256, c] = np.exp(ph) @ s
    return out * wgt * mask


def errs(a, ref, scale_peak=None):
    d = (a - ref).ravel()
    ref = ref.ravel()
    rms_ref = np.sqrt(np.mean(np.abs(ref) ** 2))
    return dict(rms_rel=float(np.sqrt(np.mean(np.abs(d) ** 2)) / rms_ref),
                max_rel_peak=float(np.max(np.abs(d)) / np.max(np.abs(ref))),
                max_rel_sumabs=None if scale_peak is None else float(np.max(np.abs(d)) / scale_peak))


def case(name, nrow, nchan, nx, ny, px, py, cx=0.0, cy=0.0, divn=False, wscale=4.0, uvmax=500.0,
         epsilons=((np.float32, 1e-4), (np.float64, 1e-6), (np.float64, 1e-9), (np.float64, 1e-12)),
         cancel=False, seed=259):
    rng = np.random.default_rng(seed)
    uvw = rng.uniform(-uvmax, uvmax, (nrow, 3))
    uvw[:, 2] *= wscale
    freq = np.linspace(0.9e9, 1.2e9, nchan)
    vis = rng.normal(size=(nrow, nchan)) + 1j * rng.normal(size=(nrow, nchan))
    wgt = rng.uniform(0.2, 1.0, (nrow, nchan))
    mask = (rng.random((nrow, nchan)) > 0.2).astype("u1")
    sky = np.zeros((nx, ny))
    if cancel:
        sky[nx // 3, ny // 4] = 1.0
        sky[nx // 3 + 1, ny // 4] = -1.0
    else:
        idx = rng.integers(0, nx * ny, 40)
        sky.ravel()[idx] = rng.normal(size=40)
    t = time.time()
    Dd = direct_dirty(uvw, freq, vis, wgt, mask, nx, ny, px, py, cx, cy, divn)
    Dv = direct_vis(uvw, freq, sky, wgt, mask, px, py, cx, cy, divn)
    tdir = time.time() - t
    L, M, N = coords(nx, ny, px, py, cx, cy)
    maxw_turns = float(np.max(np.abs(uvw[:, 2])) * freq[-1] / C * np.max(np.abs(N)))
    sumabs_vis = float(np.sum(np.abs(wgt * mask * vis)))
    sumabs_sky = float(np.sum(np.abs(sky)))
    rows = []
    for dt, eps in epsilons:
        cdt = np.complex64 if dt == np.float32 else np.complex128
        kw = dict(uvw=uvw, freq=freq, pixsize_x=px, pixsize_y=py, wgt=wgt.astype(dt), mask=mask,
                  epsilon=eps, do_wgridding=True, divide_by_n=divn, center_x=cx, center_y=cy)
        res = {"precision": "f4" if dt == np.float32 else "f8", "eps": eps}
        for tool, api, extra in (("snelkat-0.7.0", wheel, {}), ("ducc0-0.42.0", ducc, {"flip_w": True})):
            try:
                d = api.vis2dirty(vis=vis.astype(cdt), npix_x=nx, npix_y=ny, **kw, **extra)
                v = api.dirty2vis(dirty=sky.astype(dt), **kw, **extra)
            except Exception as e:  # noqa: BLE001
                res[tool] = {"error": str(e)[:200]}
                continue
            ed = errs(d.astype(np.float64), Dd, sumabs_vis)
            ev = errs(v.astype(np.complex128), Dv, sumabs_sky * float(np.max(wgt)))
            lim = lambda e: (e["rms_rel"] <= eps) and (e["max_rel_peak"] <= 3 * eps)
            limc = lambda e: e["max_rel_sumabs"] <= 3 * eps
            res[tool] = {"dirty": ed, "vis": ev,
                         "pass_dirty": bool(limc(ed) if cancel else lim(ed)),
                         "pass_vis": bool(limc(ev) if cancel else lim(ev))}
            res[tool + "_arr"] = (d, v)
        if "snelkat-0.7.0_arr" in res and "ducc0-0.42.0_arr" in res:
            (a1, b1), (a2, b2) = res.pop("snelkat-0.7.0_arr"), res.pop("ducc0-0.42.0_arr")
            x, y = errs(a1.astype(np.float64), a2.astype(np.float64)), errs(b1.astype(np.complex128), b2.astype(np.complex128))
            res["snelkat_vs_ducc0"] = {"dirty": x, "vis": y,
                                       "pass": bool(x["rms_rel"] <= 2 * eps and x["max_rel_peak"] <= 6 * eps and y["rms_rel"] <= 2 * eps and y["max_rel_peak"] <= 6 * eps)}
        else:
            res.pop("snelkat-0.7.0_arr", None); res.pop("ducc0-0.42.0_arr", None)
        rows.append(res)
    out = dict(case=name, nrow=nrow, nchan=nchan, nx=nx, ny=ny, px=px, py=py, center=[cx, cy], divide_by_n=divn,
               cancelling=cancel, max_w_turns=maxw_turns, max_r=float(np.sqrt(np.max(L * L + M * M))),
               direct_seconds=round(tdir, 1), results=rows)
    print(json.dumps(out), flush=True)
    return out


if __name__ == "__main__":
    print(json.dumps({"versions": [snel.__version__, ducc0.__version__, np.__version__]}), flush=True)
    which = sys.argv[1:] or ["base", "shift", "unequal", "divn", "widew", "cancel", "large"]
    if "base" in which: case("base-128", 512, 4, 128, 128, 2e-4, 2e-4)
    if "shift" in which: case("shift-256", 512, 4, 256, 256, 2e-4, 2e-4, cx=0.012, cy=-0.007)
    if "unequal" in which: case("unequal-384x160", 512, 4, 384, 160, 1.5e-4, 3.1e-4, cx=-0.004, cy=0.009)
    if "divn" in which: case("divn-wide-256", 512, 4, 256, 256, 1.2e-3, 1.2e-3, divn=True)
    if "widew" in which: case("wide-w-256", 512, 4, 256, 256, 1.2e-3, 1.2e-3, wscale=40.0, uvmax=2000.0, divn=True)
    if "cancel" in which: case("cancel-128", 512, 4, 128, 128, 2e-4, 2e-4, cancel=True)
    if "large" in which: case("large-1024x768", 1024, 4, 1024, 768, 1e-4, 1e-4, cx=0.003, cy=0.002,
                              epsilons=((np.float32, 1e-4), (np.float64, 1e-6), (np.float64, 1e-9)))
