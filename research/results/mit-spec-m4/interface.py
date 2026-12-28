# SPDX-License-Identifier: MIT
"""M4 public wheel probes on synthetic inputs. Write results only to stdout."""

import hashlib
import itertools
import math
import os
from decimal import Decimal, localcontext

import ducc0
import numpy as np
from ducc0 import wgridder as comparison

import snel
from snel import core_grid as driver
from snel import core_wgridder as grid

NX, NY = 32, 24
DX, DY = 0.003, 0.002
CX, CY = 0.018, -0.021
EPS = 1e-9
rng = np.random.default_rng(259)
uvw = rng.uniform(-20, 20, (13, 3))
uvw[:, 2] *= 12
freq = np.array([0.9e9, 1.1e9, 1.2e9])
shape = (len(uvw), len(freq))
data = rng.normal(size=shape) + 1j * rng.normal(size=shape)
sky = rng.normal(size=(NX, NY))
weights = rng.uniform(0.1, 1, shape)
weights[1, 1] = 0
weights[3, 1] *= -1
mask = np.ones(shape, np.uint8)
mask[0] = 0
mask[2, 2] = 2
base = dict(uvw=uvw, freq=freq, pixsize_x=DX, pixsize_y=DY, epsilon=EPS)
dims = dict(npix_x=NX, npix_y=NY)
args = dict(base, **dims, vis=data, wgt=weights, mask=mask, return_info=True)


def same(a, b):
    return a.dtype == b.dtype and a.shape == b.shape and a.tobytes() == b.tobytes()


def norm(x):
    return math.sqrt(math.fsum(abs(z) ** 2 for z in x.flat))


def errors(y, x):
    return norm(y - x) / norm(x), np.max(abs(y - x)) / np.max(abs(x))


def dot(x, y):
    pairs = zip(x.flat, y.flat, strict=True)
    return sum(Decimal(float(a)) * Decimal(float(b)) for a, b in pairs)


def adjoint(d, v):
    with localcontext() as ctx:
        ctx.prec = 60
        s = dot(d, sky)
        t = dot(v.real, data.real) + dot(v.imag, data.imag)
        return float(s), float(t), float(abs(s - t) / max(abs(s), abs(t)))


def geometry():
    # Test the physical signs including the phase at the shifted centre.
    l, m = np.meshgrid(
        (np.arange(NX) - NX // 2) * DX + CX,
        (np.arange(NY) - NY // 2) * DY + CY,
        indexing="ij",
    )
    a = weights * (mask != 0)
    for wide, divn in itertools.product((False, True), repeat=2):
        rows = []
        for fu, fv, fw in itertools.product((False, True), repeat=3):
            kw = dict(
                base,
                center_x=CX,
                center_y=CY,
                flip_u=fu,
                flip_v=fv,
                flip_w=fw,
                do_wgridding=wide,
                divide_by_n=divn,
                wgt=weights,
                mask=mask,
            )
            d, p, info = grid.dirty_psf(**kw, **dims, vis=data, return_info=True)
            v = grid.dirty2vis(**kw, dirty=sky)
            s, t, gap = adjoint(d, v)
            xyz = uvw * [1, 1, (-1) ** fw * int(wide)]
            x = 2 * CX - l if fu else l
            y = 2 * CY - m if fv else m
            r2 = x**2 + y**2
            n = np.sqrt(1 - r2)
            coord = np.stack([x.ravel(), y.ravel(), (-r2 / (1 + n)).ravel()])
            cycles = (xyz @ coord)[:, None, :] * freq[None, :, None] / 299792458
            phase = np.exp(2j * np.pi * cycles)
            b = 1 / n if divn and wide else np.ones_like(n)
            operator = (phase * a[:, :, None] * b.ravel()).reshape(data.size, -1)
            rd = (data.ravel() @ operator).real.reshape(d.shape)
            rp = operator.sum(axis=0).real.reshape(p.shape)
            rv = (operator.conj() @ sky.ravel()).reshape(v.shape)
            off = grid.dirty2vis(**kw, dirty=sky, allow_nshift=False)
            aligned = dict(kw, flip_w=not fw, nthreads=1)
            vd = comparison.dirty2vis(**aligned, dirty=sky)
            dd = comparison.vis2dirty(**aligned, **dims, vis=data)
            alt = dict(
                kw, flip_u=False, flip_v=False, uvw=uvw * [(-1) ** fu, (-1) ** fv, 1]
            )
            # Deliberately wrong for shifts.
            mutant = grid.dirty2vis(**alt, dirty=sky)
            rows.append(
                [
                    *errors(d, rd),
                    *errors(p, rp),
                    *errors(v, rv),
                    *errors(off, rv),
                    gap,
                    *errors(dd, rd),
                    *errors(vd, rv),
                    errors(mutant, rv)[0],
                ]
            )
            if gap > 1e-12:
                print("dot miss", wide, divn, fu, fv, fw, s, t, gap)
        print("signs", wide, divn, info["nvis"], *(f"{x:.5g}" for x in np.max(rows, 0)))


def selection():
    d, p, info = grid.dirty_psf(**args)
    v, iv = grid.dirty2vis(**base, wgt=weights, mask=mask, dirty=sky, return_info=True)
    print("fields", *info)
    print("active", info["nvis"], iv["nvis"], np.count_nonzero(v))
    zero = grid.dirty2vis(**base, wgt=weights, mask=mask, dirty=sky * 0)
    print("zero sky", np.count_nonzero(zero))
    digest = hashlib.sha256(d.tobytes() + p.tobytes() + v.tobytes())
    print("sha256 D P V", digest.hexdigest())
    wl = abs(uvw[:, 2, None]) * freq / 299792458
    live = wl[(weights != 0) & (mask != 0)]
    print(
        "w bounds",
        math.isclose(live.min(), info["wmin_d"]),
        math.isclose(live.max(), info["wmax_d"]),
    )
    zeros = data.copy()
    zeros[4, 2] = 0
    args0 = dict(args, vis=zeros)
    _, i = grid.vis2dirty(**args0)
    _, p0, ip = grid.dirty_psf(**args0)
    print("live zero", i["nvis"], ip["nvis"], same(p, p0))
    print("binary mask", same(d, grid.vis2dirty(**dict(args, mask=mask != 0))[0]))
    for key, changes in [
        ("no rows", dict(uvw=uvw[:0], wgt=weights[:0], vis=data[:0], mask=mask[:0])),
        (
            "no channels",
            dict(freq=freq[:0], wgt=weights[:, :0], vis=data[:, :0], mask=mask[:, :0]),
        ),
        ("no weight", dict(wgt=weights * 0)),
        ("no data", dict(vis=data * 0)),
        ("no selection", dict(mask=mask * 0)),
    ]:
        kw = args | changes
        try:
            x, ix = grid.vis2dirty(**kw)
            y, z, iy = grid.dirty_psf(**kw)
            vk = {k: val for k, val in kw.items() if k not in (*dims, "vis")}
            vv = grid.dirty2vis(**vk, dirty=sky)[0]
            print(key, ix["nvis"], iy["nvis"], *map(np.count_nonzero, (x, y, z, vv)))
        except ValueError as exc:
            print(key, str(exc))
    for bad in (np.nan, np.inf):
        for index in ((0, 0), (1, 1), (3, 2)):
            x = data.copy()
            x[index] = bad
            kw = dict(args, vis=x)
            a = grid.vis2dirty(**kw)[0]
            b, c, _ = grid.dirty_psf(**kw)
            print(
                "nonfinite",
                bad,
                index,
                same(a, d),
                same(b, d),
                same(c, p),
                np.isfinite(a).sum(),
                np.isfinite(b).sum(),
            )
    bad = uvw.copy()
    bad[0, 0] = np.nan
    print("inactive uvw", same(grid.vis2dirty(**dict(args, uvw=bad))[0], d))


def mixed():
    f = weights.astype("f4")
    g = rng.uniform(0, 1, shape).astype("f4")
    c = data.astype("c8")
    for single, dt, ct in ((True, "f4", "c8"), (False, "f8", "c16")):
        kw = dict(args, epsilon=1e-4 if single else EPS, wgt=f, vis=c)
        a, b, _ = grid.dirty_psf(**kw, single=single, wgt2=g)
        x, y, _ = grid.dirty_psf(**dict(kw, wgt=f * g), single=single)
        separate = dict(kw, wgt=(f * g).astype(dt), vis=c.astype(ct))
        d = grid.vis2dirty(**separate)[0]
        p = grid.vis2dirty(**dict(separate, vis=np.ones(shape, ct)))[0]
        vkw = {k: val for k, val in kw.items() if k not in (*dims, "vis")}
        v = grid.dirty2vis(**vkw, dirty=sky.astype(dt))[0]
        print("mixed", a.dtype, v.dtype, same(a, x), same(b, y), same(a, d), same(b, p))
    scale = 300.0
    fit = grid.fits_image(uvw, freq, c, f, NX, NY, scale, imaging_weights=g)
    im = driver.invert(
        uvw,
        freq,
        c,
        f,
        g,
        width=NX,
        height=NY,
        scale_arcsec=scale,
        w_layers=8,
        kernel_size=7,
        oversampling=1023,
        padding=1.2,
        gridder="wgrid",
    )
    cell = scale * grid.ARCSEC
    d, p = grid.dirty_psf(
        **dims,
        uvw=uvw,
        freq=freq,
        vis=c,
        wgt=f * g,
        flip_v=True,
        flip_w=True,
        epsilon=1e-6,
        pixsize_x=cell,
        pixsize_y=cell,
    )
    scale = p[NX // 2, NY // 2]
    print("driver", driver.GRIDDERS, driver.WGRID_EPSILON, sorted(im))
    print("stats keys", sorted(im["stats"]), sorted(im["wgridder"]))
    stats, plan = im["stats"], im["wgridder"]
    prod = f * g
    live = prod != 0
    checks = [
        stats["gridded_count"] == live.sum() == plan["nvis"],
        stats["n_w_layers"] == plan["nplanes"],
        stats["min_w"] == plan["wmin_d"],
        stats["max_w"] == plan["wmax_d"],
        math.isclose(stats["image_weight"], prod.sum(dtype="f8"), rel_tol=1e-14),
        math.isclose(
            stats["visibility_weight_sum"], f[live].sum(dtype="f8"), rel_tol=1e-14
        ),
        stats["max_gridded_weight"] == prod.max(),
        math.isclose(stats["psf_normalization"], stats["image_weight"] / scale),
    ]
    print("stats", *map(bool, checks))
    print(
        "fits",
        fit["dirty"].shape,
        fit["psf_centre_raw"] == scale,
        same(fit["dirty"], d.T / scale),
        same(fit["psf"], p.T / scale),
        same(fit["psf"], im["psf"]),
        same(fit["dirty"], im["dirty"]),
    )
    with np.errstate(invalid="ignore", divide="ignore"):
        blank = grid.fits_image(uvw, freq, c, f * 0, NX, NY, 300.0)
    print("blank fits", blank["psf_centre_raw"], np.isfinite(blank["dirty"]).sum())


def validation():
    print(
        "row present/absent",
        grid.kernel_row(0) is not None,
        grid.kernel_row(10**8) is None,
    )
    bad = uvw.copy()
    bad[4, 0] = np.nan
    for key, changes in [
        ("wrong shape", dict(vis=data.T)),
        ("active uvw", dict(uvw=bad)),
        ("descending", dict(freq=freq[::-1])),
        ("equal", dict(freq=np.ones(3) * freq[0])),
        ("zero frequency", dict(freq=np.array([0, *freq[1:]]))),
        ("negative frequency", dict(freq=np.array([-1e7, *freq[1:]]))),
        ("odd", dict(npix_y=25)),
        ("tiny", dict(npix_x=2)),
        ("zero cell", dict(pixsize_x=0)),
        ("negative cell", dict(pixsize_x=-DX)),
        ("zero epsilon", dict(epsilon=0)),
        ("f64 tight", dict(epsilon=1e-14)),
        ("f32 tight", dict(epsilon=1e-9, vis=data.astype("c8"))),
        ("sigma", dict(sigma_min=2.0, sigma_max=1.2)),
        ("index", dict(kernel=(100000000, 64, 64))),
        ("override", dict(kernel=(0, 64, 64), epsilon=1e-4)),
        ("odd grid", dict(kernel=(0, 63, 64))),
        ("small grid", dict(kernel=(0, 2, 2))),
        ("empty small grid", dict(kernel=(0, 2, 2), wgt=weights * 0)),
        ("unknown", dict(another_option=True)),
    ]:
        try:
            a, _ = grid.vis2dirty(**(args | changes))
            print(key, "accepted", a.shape, np.isfinite(a).all())
        except (ValueError, TypeError, RuntimeError) as exc:
            print(key, type(exc).__name__, str(exc))


def cancellation():
    # Closely cancelling rows and a sky dipole with almost equal phases.
    k = dict(base, uvw=np.array([[1e-7, 0, 1e-7]] * 2), freq=freq[:1])
    v = np.array([[1 + 2j], [-1 - 2j + 1e-11]])
    x = np.zeros((NX, NY))
    x[NX // 2, NY // 2] = 1
    x[NX // 2 + 1, NY // 2] = -1
    l, m = np.meshgrid(
        (np.arange(NX) - NX // 2) * DX,
        (np.arange(NY) - NY // 2) * DY,
        indexing="ij",
    )
    r2 = l**2 + m**2
    ph = 2 * np.pi * 1e-7 * freq[0] / 299792458 * (l - r2 / (1 + np.sqrt(1 - r2)))
    rd = (v.sum() * np.exp(1j * ph)).real
    rv = np.full(v.shape, -np.expm1(-1j * ph[NX // 2 + 1, NY // 2]))
    d = grid.vis2dirty(**k, **dims, vis=v)
    pred = grid.dirty2vis(**k, dirty=x)
    for y, ref, scale in [(d, rd, abs(v).sum()), (pred, rv, abs(x).sum())]:
        print("cancel", norm(y - ref) / math.sqrt(ref.size), abs(y - ref).max() / scale)


def boundary():
    # At zero baseline the unit response inside the disc is 1 or 1/n.
    # With this step the leftmost point on the middle line is on the horizon.
    coords = dict(
        uvw=np.zeros((1, 3)),
        freq=freq[:1],
        pixsize_x=1 / 16,
        pixsize_y=1 / 16,
        epsilon=EPS,
    )
    one = np.ones((1, 1), complex)
    for wide, divn in itertools.product((False, True), repeat=2):
        k = dict(coords, do_wgridding=wide, divide_by_n=divn)
        try:
            d = grid.vis2dirty(**k, **dims, vis=one)
            for p in [(1, 12), (0, 12), (0, 0)]:
                x = np.zeros_like(d)
                x[p] = 1.0
                v = grid.dirty2vis(**k, dirty=x)[0, 0]
                print("edge", wide, divn, p, d[p], v)
        except (ValueError, RuntimeError) as exc:
            print("edge", wide, divn, type(exc).__name__, str(exc))
    for index in [(0, 0), (3, 2)]:
        w = weights.copy()
        w[index] = np.nan
        try:
            d = grid.vis2dirty(**dict(args, wgt=w))[0]
            print("NaN weight", index, np.isfinite(d).sum())
        except (ValueError, RuntimeError) as exc:
            print("NaN weight", index, type(exc).__name__, str(exc))
    try:
        with np.errstate(invalid="ignore", divide="ignore"):
            out = driver.invert(
                uvw,
                freq,
                data.astype("c8"),
                np.zeros(shape, "f4"),
                np.ones(shape, "f4"),
                width=NX,
                height=NY,
                scale_arcsec=300.0,
                w_layers=8,
                kernel_size=7,
                oversampling=1023,
                padding=1.2,
                gridder="wgrid",
            )
        print("empty driver", np.isfinite(out["dirty"]).sum())
    except (ValueError, RuntimeError, ZeroDivisionError) as exc:
        print("empty driver", type(exc).__name__, str(exc))


if __name__ == "__main__":
    print(
        snel.__version__,
        ducc0.__version__,
        np.__version__,
        grid.backend(),
        os.environ.get("RAYON_NUM_THREADS"),
    )
    geometry()
    selection()
    mixed()
    validation()
    cancellation()
    boundary()
