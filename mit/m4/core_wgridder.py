# SPDX-License-Identifier: MIT
"""Raw M4 operators. Kernel indices are local to IMPLEMENTATION."""

import operator

import _core
import numpy as np

ARCSEC = np.pi / 648000
IMPLEMENTATION = "m4-scalar-1"
INFO_NAMES = (
    "kernel_index",
    "supp",
    "nu",
    "nv",
    "nplanes",
    "nvis",
    "wmin_d",
    "wmax_d",
    "nm1min",
    "nm1max",
    "nshift",
    "dw",
    "wmin",
    "ofactor",
)
N_INFO = len(INFO_NAMES)
VIS_KIND = {np.dtype("c8"): 1, np.dtype("c16"): 2}
WGT_KIND = {np.dtype("f4"): 1, np.dtype("f8"): 2}


def extension():
    return _core


def backend():
    return (
        IMPLEMENTATION,
        "m4-planned-control-1",
        "m4-plane-order-1",
        "m4-tiles-1",
        "m4-tiles-1-avx2",
    )[extension().engine()]


def library_path():
    return str(_core.LIBRARY)


def info_dict(info):
    return {
        key: int(v) if i < 6 else float(v)
        for i, (key, v) in enumerate(zip(INFO_NAMES, info, strict=True))
    }


def _check(status):
    if status:
        raise (ValueError if status == 1 else RuntimeError)(
            extension().wgridder_last_error()
        )


def kernel_row(index):
    out = np.empty(7)
    if (
        index < 0
        or index >= 2**63
        or extension().wgridder_kernel_row(operator.index(index), out)
    ):
        return None
    return (int(out[0]), *map(float, out[1:5]), int(out[5]), bool(out[6]))


def kernel_table():
    rows = []
    while (row := kernel_row(len(rows))) is not None:
        rows.append(row)
    return rows


def _options(nx, ny, dx, dy, eps, kw):
    defaults = {
        "center_x": 0.0,
        "center_y": 0.0,
        "sigma_min": 1.1,
        "sigma_max": 2.6,
        "do_wgridding": True,
        "divide_by_n": False,
        "flip_u": False,
        "flip_v": False,
        "flip_w": False,
        "allow_nshift": True,
    }
    kernel = kw.pop("kernel", None)
    if kernel is None:
        kernel = (-1, 0, 0)
    if len(kernel) != 3:
        raise ValueError("expected kernel index, nu, nv")
    if kernel[0] < 0:
        kernel = (-1, 0, 0)
    if extra := kw.keys() - defaults.keys():
        raise TypeError(f"unexpected options {sorted(extra)}")
    defaults.update(kw)
    return list(map(float, (nx, ny, dx, dy, eps, *defaults.values(), *kernel)))


def check_uvw(uvw, *weights):
    bad = ~np.isfinite(uvw).all(axis=1)
    factors = [w != 0 for w in weights if w is not None]
    if factors:
        bad &= np.logical_and.reduce(factors).any(axis=1)
    rows = np.flatnonzero(bad)
    if rows.size:
        raise ValueError(
            f"{rows.size} rows carry weight with a non-finite uvw (first: row {rows[0]})"
            "; flag them (weight 0) before gridding, as gemclean's reader does (issue #507)"
        )


def _array(a, shape, types, default):
    if a is None:
        return None
    a = np.asarray(a)
    if a.shape != shape:
        raise ValueError("visibility arrays must be (nrow, nchan)")
    if a.dtype in types and a.flags.c_contiguous and a.flags.aligned:
        return a
    return np.require(a, dtype=default, requirements=["C", "A"])


def _inputs(uvw, freq, wgt, mask, wgt2=None):
    u = np.require(uvw, dtype="f8", requirements=["C", "A"])
    f = np.require(freq, dtype="f8", requirements=["C", "A"])
    if u.ndim != 2 or u.shape[1] != 3 or f.ndim != 1 or not f.size:
        raise ValueError("uvw must have three values per row")
    shape = (len(u), len(f))
    m = _array(mask, shape, (), "u1")
    if wgt2 is not None and wgt is None:
        raise ValueError("wgt2 requires wgt")
    # A strided f32 pair still multiplies in f32 (O54).
    pair32 = wgt2 is not None and all(
        np.asarray(w).dtype == np.float32 for w in (wgt, wgt2)
    )
    cast = "f4" if pair32 else "f8"
    w = _array(wgt, shape, WGT_KIND, cast)
    b = _array(wgt2, shape, WGT_KIND, cast)
    check_uvw(u, w, b, m)
    if b is not None and (w.dtype != np.float32 or b.dtype != np.float32):
        live = (w != 0) & (b != 0)
        if m is not None:
            live &= m != 0
        w = np.multiply(w, b, out=np.zeros(shape, "f8"), where=live)
        b = None
    return u, f, shape, w, b, m


def _invert(
    uvw,
    freq,
    vis,
    nx,
    ny,
    dx,
    dy,
    eps,
    wgt,
    mask,
    return_info,
    kw,
    single=None,
    wgt2=None,
):
    u, f, shape, w, b, m = _inputs(uvw, freq, wgt, mask, wgt2)
    z = _array(vis, shape, VIS_KIND, "c16")
    nx, ny = operator.index(nx), operator.index(ny)
    if nx <= 0 or ny <= 0 or (nx | ny) & 1:
        raise ValueError("image and grid sizes must be even")
    opts = _options(nx, ny, dx, dy, eps, kw)
    small = (z is not None and z.dtype == np.complex64) if single is None else single
    d = np.empty((nx, ny), "f4" if small else "f8")
    p = None if single is None else np.empty_like(d)
    info = np.empty(14)
    fn = (
        extension().wgridder_vis2dirty_f32
        if small
        else extension().wgridder_vis2dirty_f64
    )
    _check(fn(opts, u, f, z, w, b, m, d, p, info))
    outputs = (d,) if p is None else (d, p)
    if return_info:
        return (*outputs, info_dict(info))
    return d if p is None else outputs


def vis2dirty(
    *,
    uvw,
    freq,
    vis,
    npix_x,
    npix_y,
    pixsize_x,
    pixsize_y,
    epsilon,
    wgt=None,
    mask=None,
    return_info=False,
    **kw,
):
    return _invert(
        uvw,
        freq,
        vis,
        npix_x,
        npix_y,
        pixsize_x,
        pixsize_y,
        epsilon,
        wgt,
        mask,
        return_info,
        kw,
    )


def dirty_psf(
    *,
    uvw,
    freq,
    vis,
    npix_x,
    npix_y,
    pixsize_x,
    pixsize_y,
    epsilon,
    wgt=None,
    mask=None,
    return_info=False,
    single=False,
    wgt2=None,
    **kw,
):
    return _invert(
        uvw,
        freq,
        vis,
        npix_x,
        npix_y,
        pixsize_x,
        pixsize_y,
        epsilon,
        wgt,
        mask,
        return_info,
        kw,
        bool(single),
        wgt2,
    )


def dirty2vis(
    *,
    uvw,
    freq,
    dirty,
    pixsize_x,
    pixsize_y,
    epsilon,
    wgt=None,
    mask=None,
    return_info=False,
    **kw,
):
    u, f, shape, w, _, m = _inputs(uvw, freq, wgt, mask)
    x = np.asarray(dirty)
    if x.ndim != 2 or np.iscomplexobj(x):
        raise ValueError("dirty must be a real matrix")
    small = x.dtype == np.float32
    x = np.require(x, dtype="f4" if small else "f8", requirements=["C", "A"])
    opts = _options(*x.shape, pixsize_x, pixsize_y, epsilon, kw)
    z = np.empty(shape, "c8" if small else "c16")
    info = np.empty(14)
    fn = (
        extension().wgridder_dirty2vis_f32
        if small
        else extension().wgridder_dirty2vis_f64
    )
    _check(fn(opts, u, f, x, w, m, z.view(x.dtype), info))
    return (z, info_dict(info)) if return_info else z


def fits_image(
    uvw,
    freq,
    data,
    weights,
    width,
    height,
    scale_arcsec,
    epsilon=1e-6,
    single=False,
    imaging_weights=None,
    **kw,
):
    cell = scale_arcsec * ARCSEC
    d, p, info = dirty_psf(
        uvw=uvw,
        freq=freq,
        vis=data,
        wgt=weights,
        wgt2=imaging_weights,
        npix_x=width,
        npix_y=height,
        pixsize_x=cell,
        pixsize_y=cell,
        epsilon=epsilon,
        flip_v=True,
        flip_w=True,
        return_info=True,
        single=single,
        **kw,
    )
    peak = p[width // 2, height // 2]
    return {
        "dirty": (d.T / peak).astype("f8"),
        "psf": (p.T / peak).astype("f8"),
        "info": info,
        "info_psf": info,
        "psf_centre_raw": float(peak),
    }
