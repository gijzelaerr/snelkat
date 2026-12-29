# SPDX-License-Identifier: MIT
"""Only the wgrid branch of the driver. The wstack neighbour is absent."""

import core_wgridder as grid
import numpy as np

GRIDDERS = ("wstack", "wgrid")
WGRID_EPSILON = 1e-6


def invert(
    uvw,
    freq,
    data,
    weights,
    imaging_weights,
    width=512,
    height=512,
    scale_arcsec=8.0,
    w_layers=None,
    kernel_size=None,
    oversampling=None,
    padding=None,
    gridder="wstack",
    epsilon=WGRID_EPSILON,
):
    if gridder != "wgrid":
        raise NotImplementedError("only wgrid is part of standalone M4")
    a = np.asarray(weights)
    b = np.asarray(imaging_weights)
    p = np.multiply(
        a,
        b,
        out=np.zeros(a.shape, dtype=np.result_type(a, b)),
        where=(a != 0) & (b != 0),
    )
    live = p != 0
    if not live.any():
        raise RuntimeError("core gridder failed: no visibility carries weight")
    result = grid.fits_image(
        uvw,
        freq,
        data,
        a,
        width,
        height,
        scale_arcsec,
        epsilon=epsilon,
        imaging_weights=imaging_weights,
    )
    plan = dict(
        result["info"],
        backend=grid.backend(),
        epsilon=epsilon,
        psf_centre_raw=result["psf_centre_raw"],
    )
    total = p.sum(dtype="f8")
    stats = {
        "gridded_count": plan["nvis"],
        "image_weight": float(total),
        "visibility_weight_sum": float(a[live].sum(dtype="f8")),
        "max_gridded_weight": float(p.max()),
        "min_w": plan["wmin_d"],
        "max_w": plan["wmax_d"],
        "n_w_layers": plan["nplanes"],
        "psf_normalization": float(total / plan["psf_centre_raw"]),
    }
    return {
        "dirty": result["dirty"],
        "psf": result["psf"],
        "gridder": gridder,
        "stats": stats,
        "wgridder": plan,
    }
