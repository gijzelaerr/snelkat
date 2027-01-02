# SPDX-License-Identifier: MIT
"""Standalone extension boundary. ctypes.CDLL releases the GIL on native calls."""

import ctypes as c
import sys
from pathlib import Path

import numpy as np

LIBRARY = (
    Path(__file__).resolve().parent
    / "target"
    / "release"
    / {"win32": "m4.dll", "darwin": "libm4.dylib"}.get(sys.platform, "libm4.so")
)
_lib = c.CDLL(str(LIBRARY))
P, N, I = c.c_void_p, c.c_size_t, c.c_int32


class Options(c.Structure):
    _fields_ = list(
        zip(
            [
                "nx",
                "ny",
                "pixsize_x",
                "pixsize_y",
                "epsilon",
                "center_x",
                "center_y",
                "sigma_min",
                "sigma_max",
                "do_wgridding",
                "divide_by_n",
                "flip_u",
                "flip_v",
                "flip_w",
                "allow_nshift",
                "kernel_index",
                "nu",
                "nv",
            ],
            [N, N] + [c.c_double] * 7 + [I] * 6 + [c.c_int64, N, N],
            strict=True,
        )
    )


def _bind(name, args, result=I):
    fn = getattr(_lib, "snelkat_core_wgridder_" + name)
    fn.argtypes = args
    fn.restype = result
    return fn


_last = _bind("last_error", [P, N], N)
_row = _bind("kernel_row", [N, P])

_switch = _lib.m4_experiment
_switch.argtypes = [c.c_uint32, N]
_switch.restype = N
_engine = _lib.m4_engine
_engine.argtypes = []
_engine.restype = c.c_uint32
_diagnostic = _lib.m4_diagnostic
_diagnostic.argtypes = [N]
_diagnostic.restype = c.c_double


_budget = _lib.m4_budget
_budget.argtypes = [N]
_budget.restype = None


def experiment(mode="control", workers=1, *, budget=8 << 30):
    """Set the calling thread's standalone experiment, returning pool size."""
    modes = ("control", "planned", "order", "tiles", "simd")
    if not isinstance(budget, int) or not 0 <= budget <= N(-1).value:
        raise ValueError("invalid memory budget")
    n = _switch(modes.index(mode), workers)
    if not n:
        raise ValueError("invalid worker pool")
    _budget(budget)
    return n


def diagnostics():
    fields = (
        "occupied",
        "updates",
        "bytes",
        "cost",
        "min_product",
        "perimeter_inverse",
        "i",
        "j",
        "field_inverse",
        "max_division",
        "max_relative_change",
        "avx2",
    )
    return {name: _diagnostic(i) for i, name in enumerate(fields)}


def engine():
    return _engine()


def wgridder_last_error():
    b = c.create_string_buffer(_last(None, 0))
    _last(b, len(b))
    return b.raw.decode()


def _ptr(a, n, types, writable=False, optional=False):
    if a is None and optional:
        return None
    if not isinstance(a, np.ndarray) or a.dtype not in types or a.size != n:
        raise ValueError("gridder array types or sizes disagree")
    if (
        not a.flags.c_contiguous
        or not a.flags.aligned
        or (writable and not a.flags.writeable)
    ):
        raise ValueError("expected aligned contiguous arrays and writable outputs")
    return a.ctypes.data


def wgridder_kernel_row(index, out):
    return _row(index, _ptr(out, 7, [np.float64], True))


def _common(opts, uvw, freq):
    if len(opts) != 18:
        raise ValueError("expected 18 options")
    a = list(map(float, opts))
    for i in (0, 1, 15, 16, 17):
        if not a[i].is_integer() or abs(a[i]) >= 2**63 or (i != 15 and a[i] < 0):
            raise ValueError("invalid grid size or index")
        a[i] = int(a[i])
    a[9:15] = [int(x != 0) for x in a[9:15]]
    o = Options(*a)
    rows = uvw.size // 3
    channels = freq.size
    u = _ptr(uvw, rows * 3, [np.float64])
    f = _ptr(freq, channels, [np.float64])
    return (c.byref(o), rows, channels, u, f), rows * channels, o.nx * o.ny


V = {np.dtype("c8"): 1, np.dtype("c16"): 2}
W = {np.dtype("f4"): 1, np.dtype("f8"): 2}


def _functions(suffix, dtype):
    prefix = [P, N, N, P, P]
    d = _bind("vis2dirty_ex2_" + suffix, prefix + [P, I, P, P, I, P, P, P, P])
    v = _bind("dirty2vis_ex_" + suffix, prefix + [P, P, I, P, P, P])

    def invert(opts, uvw, freq, vis, wgt, wgt2, mask, dirty, psf, info):
        common, n, j = _common(opts, uvw, freq)
        z = _ptr(vis, n, V, optional=True)
        w = _ptr(wgt, n, W, optional=True)
        b = _ptr(wgt2, n, [np.float32], optional=True)
        if b is not None and (w is None or wgt.dtype != np.float32):
            raise ValueError("two weights must both be float32")
        kind = 3 if b is not None else (0 if w is None else W[wgt.dtype])
        return d(
            *common,
            z,
            0 if z is None else V[vis.dtype],
            w,
            b,
            kind,
            _ptr(mask, n, [np.uint8], optional=True),
            _ptr(dirty, j, [dtype], True, True),
            _ptr(psf, j, [dtype], True, True),
            _ptr(info, 14, [np.float64], True),
        )

    def predict(opts, uvw, freq, dirty, wgt, mask, vis_real_view, info):
        common, n, j = _common(opts, uvw, freq)
        w = _ptr(wgt, n, W, optional=True)
        return v(
            *common,
            _ptr(dirty, j, [dtype]),
            w,
            0 if w is None else W[wgt.dtype],
            _ptr(mask, n, [np.uint8], optional=True),
            _ptr(vis_real_view, 2 * n, [dtype], True),
            _ptr(info, 14, [np.float64], True),
        )

    return invert, predict


wgridder_vis2dirty_f32, wgridder_dirty2vis_f32 = _functions("f32", np.float32)
wgridder_vis2dirty_f64, wgridder_dirty2vis_f64 = _functions("f64", np.float64)
