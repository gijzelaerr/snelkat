# SPDX-License-Identifier: MIT
"""Standalone adapter for the retained NumPy binding in core/py."""

import ctypes as ct
import operator
import sys
from pathlib import Path

import numpy as np

_LIB = Path(__file__).resolve().parents[1] / "target" / "release"
_NAME = {"win32": "snelkat_core.dll", "darwin": "libsnelkat_core.dylib"}
_fill = ct.CDLL(str(_LIB / _NAME.get(sys.platform, "libsnelkat_core.so"))).m13_fill
_fill.argtypes = [ct.c_size_t] * 4 + [ct.c_void_p] * 2
_fill.restype = ct.c_bool
_MAX = ct.c_size_t(-1).value


def _size(value):
    n = operator.index(value)
    if n < 0:
        raise OverflowError("can't convert negative int to unsigned")
    if n > _MAX:
        raise OverflowError("int too big to convert")
    return n


def _array(name, values, dtype, size):
    if not isinstance(values, np.ndarray):
        raise TypeError("expected numpy array")
    if values.dtype != dtype:
        raise TypeError(f"type mismatch:\n from={values.dtype}, to={np.dtype(dtype)}")
    if not values.flags.writeable:
        raise TypeError("The given array is not writeable")
    if not values.flags.c_contiguous:
        raise ValueError(f"{name} must be C-contiguous")
    if not values.flags.aligned:
        raise ValueError(f"{name} must be aligned")
    if values.size != size:
        raise ValueError(f"{name} must hold {size} elements, not {values.size}")


def cal_bandpass_fill_gaps(nrow, nchan, npar, maxgap, sol, flag):
    r, c, h, gap = map(_size, (nrow, nchan, npar, maxgap))
    if r * c > _MAX or r * c * h > _MAX:
        raise ValueError("nrow * nchan * npar overflows")
    _array("sol", sol, np.float32, 2 * r * c * h)
    _array("flag", flag, np.uint8, r * c * h)
    if np.shares_memory(sol, flag):
        raise ValueError("overlapping buffers")
    if not _fill(r, c, h, gap, sol.ctypes.data, flag.ctypes.data):
        raise ValueError("invalid bandpass buffers")
