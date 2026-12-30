# SPDX-License-Identifier: MIT
"""Products that every machine rounds the same way.

`b @ s` is a BLAS call, and OpenBLAS rounds it by the kernel it picks for the
CPU: with fused multiply-adds or without. NumPy 2.6.0 on Windows gave other last
bits on machines without AVX-512 than on those with it (issue #756)."""

import numpy as np


def _sum(a, b):
    """(a + b, what the rounding of it lost) (Knuth)."""
    total = a + b
    v = total - a
    return total, (a - (total - v)) + (b - v)


def fma(a, b, c):
    """a * b + c rounded once, as a fused multiply-add rounds it, on every
    machine: only plain IEEE additions and multiplications of doubles.

    The exact product is Dekker's; the last bits are kept by rounding the
    correction to odd (Boldo and Melquiond, 2008, IEEE Trans. Comput. 57, 462).
    Equal to `math.fma` when |a|, |b|, |c| and |a * b| are below 1e300 and
    |a * b| is above 1e-290, or a or b is zero; but a zero result is always +0,
    where `math.fma` gives -0 for a product and a c that are both -0. Outside
    these limits the result may be rounded twice, or be NaN or infinite."""
    split = 134217729.0  # 2^27 + 1
    p = a * b
    t = split * a
    ah = t - (t - a)
    al = a - ah
    t = split * b
    bh = t - (t - b)
    bl = b - bh
    lost = ((ah * bh - p) + ah * bl + al * bh) + al * bl
    low, lower = _sum(c, lost)
    high, rest = _sum(p, low)
    # high + rest + lower is the exact result. Rounding rest + lower to the
    # nearest could end halfway between two doubles and then go the wrong way;
    # an odd last bit says that something was cut off.
    odd, cut = _sum(rest, lower)
    odd, cut = np.array(odd, np.float64), np.asarray(cut, np.float64)
    even = odd.view(np.int64) & 1 == 0
    toward = np.where(cut > 0, np.inf, -np.inf)
    # only where needed: next to a zero it would signal an underflow
    np.nextafter(odd, toward, out=odd, where=(cut != 0) & even)
    return high + odd


def along(b, s):
    """(n,) lengths of the vectors `b` (n, 3) along the unit vector `s`: `b @ s`.

    The order of the terms and the unrounded products are those of the kernels
    with fused multiply-adds, which made the recorded data."""
    x, y, z = b.T
    return fma(z, s[2], fma(x, s[0], y * s[1]))
