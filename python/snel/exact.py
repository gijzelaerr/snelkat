# SPDX-License-Identifier: MIT
"""Products that every machine rounds the same way.

`b @ s` is a BLAS call, and OpenBLAS rounds it by the kernel it picks for the
CPU: with fused multiply-adds or without. NumPy 2.6.0 on Windows gave other last
bits on machines without AVX-512 than on those with it (issue #756)."""


def fma(a, b, c):
    """a * b + c with the product kept in full (Dekker's exact product,
    Knuth's exact sum), as a fused multiply-add keeps it. Only plain IEEE
    additions and multiplications, so every machine gives the same bits."""
    split = 134217729.0  # 2^27 + 1
    p = a * b
    t = split * a
    ah = t - (t - a)
    al = a - ah
    t = split * b
    bh = t - (t - b)
    bl = b - bh
    lost = ((ah * bh - p) + ah * bl + al * bh) + al * bl
    total = p + c
    v = total - p
    return total + (((p - (total - v)) + (c - v)) + lost)


def along(b, s):
    """(n,) lengths of the vectors `b` (n, 3) along the unit vector `s`: `b @ s`.

    The order of the terms and the unrounded products are those of the kernels
    with fused multiply-adds, which made the recorded data."""
    x, y, z = b.T
    return fma(z, s[2], fma(x, s[0], y * s[1]))
