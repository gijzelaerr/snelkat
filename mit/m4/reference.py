# SPDX-License-Identifier: MIT
"""Direct sums on rounded samples, independent of the scalar spread and correction."""

from decimal import Decimal as D
from decimal import localcontext
from math import fsum, pi

import numpy as np


def coordinates(case):
    k = case.kw
    nx, ny = case.sky.shape

    def axis(n, grid, axis):
        step = k["pixsize_" + grid] * (-1 if k.get("flip_" + axis) else 1)
        return k.get("center_" + grid, 0) + (np.arange(n) - n // 2) * step

    l, m = np.meshgrid(axis(nx, "x", "u"), axis(ny, "y", "v"), indexing="ij")
    r2 = l * l + m * m
    n = np.sqrt(1 - r2)
    wide = k.get("do_wgridding", True)
    q = -r2 / (1 + n) if wide else np.zeros_like(l)
    if k.get("flip_w"):
        q = -q
    b = 1 / n if wide and k.get("divide_by_n") else np.ones_like(l)
    return l, m, q, b


def weights(case):
    k = case.kw
    a = k.get("wgt", np.ones(case.z.shape))
    if k.get("wgt2") is not None:
        other = k["wgt2"]
        prod = np.zeros_like(a, dtype=np.result_type(a, other))
        np.multiply(a, other, out=prod, where=(a != 0) & (other != 0))
        a = prod
    return np.where(k.get("mask", 1) != 0, a, 0).astype(case.sky.dtype).astype("f8")


def add(acc, err, x):
    # Kahan, one independent sum per retained pixel.
    y = x - err
    new = acc + y
    err[:] = (new - acc) - y
    acc[:] = new


def direct(case):
    l, m, q, b = coordinates(case)
    a = weights(case)
    z = case.z.astype("c16")
    x = case.sky.astype("f8") * b
    v = np.zeros_like(z)
    d, p, ed, ep = np.zeros((4, *l.shape))
    turns = 0.0
    keep = x != 0
    for row, chan in np.argwhere(a != 0):
        u0, v0, w0 = case.kw["uvw"][row] * (case.kw["freq"][chan] / 299792458.0)
        left, mid, right = l * u0, m * v0, q * w0
        turns = max(turns, float((abs(left) + abs(mid) + abs(right)).max()))
        angle = (2 * pi) * (left + mid + right)
        c, s = np.cos(angle), np.sin(angle)
        weight = a[row, chan]
        value = z[row, chan]
        add(d, ed, weight * (c * value.real - s * value.imag))
        add(p, ep, weight * c)
        v[row, chan] = weight * complex(
            fsum(x[keep] * c[keep]), -fsum(x[keep] * s[keep])
        )
    bounds = {
        "D": b.max() * fsum(abs(z[a != 0] * a[a != 0])),
        "P": b.max() * fsum(abs(a.ravel())),
        "V": abs(a).max(initial=0) * fsum(abs(x.ravel())),
    }
    return {"D": d * b, "P": p * b, "V": v}, bounds, 16 * 2**-53 * (1 + 2 * pi * turns)


def high(case):
    """H: 50-digit coordinates through reduction, then binary64 trig and sums."""
    assert case.name == "widew" and case.eps == 1e-12
    rng = np.random.default_rng(7)
    i, j = rng.integers(0, 256, 60), rng.integers(0, 256, 60)
    pix = list(zip(i, j, strict=True)) + [(0, 0), (255, 255), (0, 255), (255, 0)]
    rows = rng.integers(0, 512, 60)
    a = weights(case)
    with localcontext() as ctx:
        ctx.prec = 50

        def position(i, j):
            l, m = (
                D(int(i) - 128) * D.from_float(0.0012),
                D(int(j) - 128) * D.from_float(0.0012),
            )
            r = l * l + m * m
            q = -r / (1 + (1 - r).sqrt())
            return l, m, q, float(1 + q)

        def phase(r, c, pos):
            l, m, q, _ = pos
            u, v, w = map(D, case.kw["uvw"][r])
            t = D(case.kw["freq"][c]) / 299792458 * (u * l + v * m + w * q)
            return 2 * pi * float(t - t.to_integral_value())

        live = np.argwhere(a != 0)
        d, p = [], []
        for i, j in pix:
            pos = position(i, j)
            total = unit = 0.0
            for r, c in live:
                angle = phase(r, c, pos)
                z = case.z[r, c]
                total += a[r, c] * (z.real * np.cos(angle) - z.imag * np.sin(angle))
                unit += a[r, c] * np.cos(angle)
            d.append(total / pos[3])
            p.append(unit / pos[3])
        sources = [
            (position(i, j), case.sky[i, j]) for i, j in np.argwhere(case.sky != 0)
        ]
        v = []
        for r in rows:
            for c in range(4):
                value = 0j
                for pos, x in sources:
                    angle = -phase(r, c, pos)
                    value += x / pos[3] * complex(np.cos(angle), np.sin(angle))
                v.append(a[r, c] * value)
        pixels = tuple(np.array(pix).T)
        cells = (np.repeat(rows, 4), np.tile(np.arange(4), 60))
        return {"D": np.array(d), "P": np.array(p), "V": np.array(v)}, {
            "D": pixels,
            "P": pixels,
            "V": cells,
        }


def extended(case):
    """O62 second reading. Explicit boundary with the independent Rust oracle."""
    import subprocess
    import sys
    from pathlib import Path

    k = case.kw
    a = weights(case)
    r, c = np.nonzero(a)
    z = case.z[r, c]
    samples = np.column_stack((k["uvw"][r], k["freq"][c], a[r, c], z.real, z.imag))

    def sign(axis):
        return -1 if k.get("flip_" + axis) else 1

    head = [
        *case.sky.shape,
        len(z),
        k["pixsize_x"] * sign("u"),
        k["pixsize_y"] * sign("v"),
        k.get("center_x", 0.0),
        k.get("center_y", 0.0),
        k.get("do_wgridding", True),
        k.get("divide_by_n", False),
        sign("w"),
    ]
    inputs = b"".join(
        np.asarray(t, dtype="<f8").tobytes() for t in (head, samples, case.sky)
    )
    exe = (
        Path(__file__).resolve().parent
        / "target"
        / "release"
        / ("direct.exe" if sys.platform == "win32" else "direct")
    )
    output = subprocess.run(
        [str(exe)], input=inputs, capture_output=True, check=True
    ).stdout
    pairs = np.frombuffer(output, "<f8").reshape(-1, 2)
    image = pairs[: case.sky.size].reshape(*case.sky.shape, 2)
    v = np.zeros(case.z.shape, "c16")
    v[r, c] = pairs[case.sky.size :].view("<c16").ravel()
    return {"D": image[:, :, 0], "P": image[:, :, 1], "V": v}
