# SPDX-License-Identifier: MIT
"""Test double for core.extension() using the exported MIT C binding."""

import ctypes as ct
import sys
from pathlib import Path

import numpy as np

N = ct.c_size_t
D = ct.c_double
P = ct.c_void_p
LIB = {"win32": "m6_stub.dll", "darwin": "libm6_stub.dylib"}.get(
    sys.platform, "libm6_stub.so"
)
dll = ct.CDLL(str(Path(__file__).resolve().parents[1] / "target" / "release" / LIB))


class StokesIn(ct.Structure):
    _fields_ = [("ncell", N), ("data", P), ("weights", P), ("flags", P)]


class StokesOut(ct.Structure):
    _fields_ = [("vis", P), ("weight", P)]


class GridIn(ct.Structure):
    _fields_ = [
        ("rows", N),
        ("channels", N),
        ("uvw", P),
        ("wave", P),
        ("weights", P),
        ("selection", P),
        ("mode", ct.c_uint32),
        ("robust", D),
        ("width", N),
        ("height", N),
        ("sx", D),
        ("sy", D),
        ("super_weight", D),
        ("level", D),
        ("window", N),
    ]


class GridOut(ct.Structure):
    _fields_ = [("weights", P), ("grid", P), ("sums", P)]


dll.snelkat_core_padded_size.argtypes = (N, D)
dll.snelkat_core_padded_size.restype = N
dll.snelkat_core_weight_grid_shape.argtypes = (N, N, D, ct.POINTER(N))
dll.snelkat_core_stokes_i.argtypes = (ct.POINTER(StokesIn), ct.POINTER(StokesOut))
dll.snelkat_core_imaging_weights.argtypes = (ct.POINTER(GridIn), ct.POINTER(GridOut))
dll.m6_tapered.argtypes = (*dll.snelkat_core_imaging_weights.argtypes, ct.POINTER(D))


def extension():
    return sys.modules[__name__]


def _unsigned(n):
    if n < 0:
        raise OverflowError("can't convert negative int to unsigned")
    if n > N(-1).value:
        raise OverflowError("dimension overflow")
    return n


def _ptr(a, dtype, size, write=False):
    if a.dtype != np.dtype(dtype) or a.size != size or not a.flags.c_contiguous:
        raise ValueError("wrong buffer shape or type")
    if write and not a.flags.writeable:
        raise ValueError("read-only output")
    return a.ctypes.data


def padded_size(n, pad):
    return dll.snelkat_core_padded_size(_unsigned(n), pad)


def weight_grid_shape(w, h, super_weight):
    shape = (N * 2)()
    status = dll.snelkat_core_weight_grid_shape(
        _unsigned(w), _unsigned(h), super_weight, shape
    )
    return status, *shape


def stokes_i(ncell, data, weights, flags, vis, weight):
    inputs = StokesIn(
        _unsigned(ncell),
        _ptr(data, "f4", 8 * ncell),
        _ptr(weights, "f4", 4 * ncell),
        _ptr(flags, "u1", 4 * ncell),
    )
    outputs = StokesOut(
        _ptr(vis, "f4", 2 * ncell, True), _ptr(weight, "f4", ncell, True)
    )
    return dll.snelkat_core_stokes_i(inputs, outputs)


def imaging_weights(
    rows,
    channels,
    uvw,
    wave,
    weights,
    selected,
    mode,
    robust,
    width,
    height,
    sx,
    sy,
    super_weight,
    level,
    window,
    factors,
    grid,
    sums,
    *,
    tapers=None,
):
    status, w, h = weight_grid_shape(width, height, super_weight)
    if status:
        return status
    n = rows * channels
    inputs = GridIn(
        _unsigned(rows),
        _unsigned(channels),
        _ptr(uvw, "f8", 3 * rows),
        _ptr(wave, "f8", channels),
        _ptr(weights, "f4", n),
        _ptr(selected, "u1", rows),
        mode,
        robust,
        width,
        height,
        sx,
        sy,
        super_weight,
        level,
        _unsigned(window),
    )
    outputs = GridOut(
        _ptr(factors, "f4", n, True),
        None if grid is None else _ptr(grid, "f8", w * h // 2, True),
        None if sums is None else _ptr(sums, "f8", 4, True),
    )
    if tapers is None:
        return dll.snelkat_core_imaging_weights(inputs, outputs)
    if grid is None or len(tapers) != 7:
        raise ValueError("taper bridge requires a grid and seven settings")
    return dll.m6_tapered(inputs, outputs, (D * 7)(*tapers))
