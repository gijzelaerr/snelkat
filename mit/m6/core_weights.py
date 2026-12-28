# SPDX-License-Identifier: MIT
"""Imaging factors, statistical weights and Stokes I for linear feeds."""

import math

import numpy as np

from . import core

CLASSES = {"natural": 0, "uniform": 1, "briggs": 2}
SPEED_OF_LIGHT = 299792458
DEFAULT_PADDING = 1.2
DEFAULT_RANK_FILTER = (3.0, 16)


def padded_size(trimmed, padding=DEFAULT_PADDING):
    """Pad one image dimension to a multiple of four."""
    return core.extension().padded_size(int(trimmed), float(padding))


def pixel_scale_radians(arcsec):
    return float(arcsec) * math.pi / 648000.0


def wsclean_wavelengths(frequency_hz):
    """Divide in extended precision where available before storing metres."""
    hz = np.asarray(frequency_hz, dtype=np.longdouble)
    return (np.longdouble(SPEED_OF_LIGHT) / hz).astype(np.float64)


def grid_shape(width, height, super_weight=1.0):
    """Return full grid dimensions. Only the positive half is stored."""
    status, w, h = core.extension().weight_grid_shape(
        int(width), int(height), float(super_weight)
    )
    if status:
        raise ValueError("positive super weight required")
    return w, h


def stokes_i(data, weights, flags):
    """Return complex64 visibilities and float32 weights on the leading axes."""
    z = np.ascontiguousarray(data, dtype=np.complex64)
    q = np.ascontiguousarray(weights, dtype=np.float32)
    mask = np.ascontiguousarray(flags, dtype=np.uint8)
    if z.shape[-1] != 4 or not z.shape == q.shape == mask.shape:
        raise ValueError("data, weights and flags with four correlations required")
    vis = np.empty(z.shape[:-1], dtype=np.complex64)
    weight = np.empty(vis.shape, dtype=np.float32)
    status = core.extension().stokes_i(
        vis.size, z.view(np.float32), q, mask, vis.view(np.float32), weight
    )
    if status:
        raise RuntimeError(f"core stokes I failed with code {status}")
    return vis, weight


def _sums(visibility, total, maximum, count):
    return {
        "visibility_weight_sum": float(visibility),
        "total_weight": float(total),
        "max_gridded_weight": float(maximum),
        "count": int(count),
    }


def imaging_weights(
    uvw,
    wavelength,
    weights,
    row_selected,
    mode="briggs",
    robust=0.5,
    width=None,
    height=None,
    pixel_scale=None,
    super_weight=1.0,
    rank_filter=DEFAULT_RANK_FILTER,
    return_grid=True,
):
    """Compute one density grid and look up factors for all selected samples.

    UVW and wavelength are in metres. Explicit dimensions include padding.
    A zero statistical weight can still receive a nonzero imaging factor.
    """
    if mode not in CLASSES:
        raise ValueError(f"mode must be one of {sorted(CLASSES)}")
    q = np.ascontiguousarray(weights, dtype=np.float32)
    rows, channels = q.shape
    coords = np.ascontiguousarray(uvw, dtype=np.float64)
    wave = np.ascontiguousarray(wavelength, dtype=np.float64)
    selected = np.ascontiguousarray(row_selected, dtype=np.uint8)
    if (
        coords.shape != (rows, 3)
        or wave.shape != (channels,)
        or selected.shape != (rows,)
    ):
        raise ValueError("uvw (nrow, 3), wavelength (nchan,), weights (nrow, nchan)")

    width = padded_size(512) if width is None else int(width)
    height = padded_size(512) if height is None else int(height)
    scale = pixel_scale_radians(8) if pixel_scale is None else float(pixel_scale)
    level, size = (0.0, 0) if rank_filter is None else rank_filter
    w, h = grid_shape(width, height, super_weight)
    grid = np.empty((h // 2, w), dtype=np.float64) if return_grid else None
    factors = np.empty_like(q)
    sums = np.empty(4, dtype=np.float64)
    status = core.extension().imaging_weights(
        rows,
        channels,
        coords,
        wave,
        q,
        selected,
        CLASSES[mode],
        float(robust),
        width,
        height,
        scale,
        scale,
        float(super_weight),
        float(level),
        int(size),
        factors,
        grid,
        sums,
    )
    if status:
        raise RuntimeError(f"core imaging weights failed with code {status}")
    result = {"weights": factors, "sums": _sums(*sums)}
    if return_grid:
        result["grid"] = grid
    return result


def weight_sums(weights, imaging):
    """Summarize f32 products. NumPy's maximum propagates NaNs here."""
    q = np.asarray(weights, dtype=np.float32)
    factors = np.asarray(imaging, dtype=np.float32)
    if q.shape != factors.shape:
        raise ValueError("weights and imaging weights must match")
    product = q * factors
    included = product != 0
    # A21: converting inside sum changes NumPy's reduction blocks on large
    # arrays. Widen after the f32 product and preserve zeros in its sum.
    return _sums(
        q[included].astype(np.float64).sum(),
        product.astype(np.float64).sum(),
        product.max(initial=0.0),
        np.count_nonzero(included),
    )
