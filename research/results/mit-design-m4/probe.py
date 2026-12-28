# SPDX-License-Identifier: MIT
"""Synthetic M4 design checks through public APIs only."""

import hashlib

import ducc0
import numpy as np
from ducc0 import wgridder as oracle

import snel
from snel import core_wgridder as wheel


def relative(a, b):
    return np.max(np.abs(a - b)) / np.max(np.abs(b))


def digest(arrays):
    return hashlib.sha256(b"".join(a.tobytes() for a in arrays)).hexdigest()


print(snel.__version__, ducc0.__version__, np.__version__)
rng = np.random.default_rng(259)
uvw = rng.uniform(-500, 500, (512, 3))
uvw[:, 2] *= 4
freq = np.linspace(0.9e9, 1.2e9, 4)
shape = (len(uvw), len(freq))
vis = rng.normal(size=shape) + 1j * rng.normal(size=shape)
weight = rng.uniform(0.2, 1.0, shape)
mask = (rng.random(shape) > 0.2).astype("u1")
n, pixel = 128, 0.0002
dim = dict(npix_x=n, npix_y=n)
sky = np.zeros((n, n))
sky[7, 18] = 1
l, m = (np.array([7, 18]) - n // 2) * pixel
r2 = l * l + m * m
nm1 = -r2 / (1 + np.sqrt(1 - r2))


def probe(dtype, eps, w_scale=1):
    coords = uvw * [1, 1, w_scale]
    direction = np.array([l, m, nm1])
    delay = coords @ direction / 299792458
    point = np.exp(-2j * np.pi * delay[:, None] * freq)
    w_turns = np.abs(coords[:, 2, None] * nm1 * freq / 299792458)
    active_turns = np.max(w_turns[mask != 0])
    # Scale estimate for binary64 phase rounding, not an accuracy allowance.
    turns = np.max(np.abs(coords) @ np.abs(direction)) * freq.max() / 299792458
    floor = 16 * (np.finfo(float).eps / 2) * (1 + 2 * np.pi * turns)
    print("w scale", w_scale, "max active w turns", active_turns, "roundoff est", floor)
    if w_scale > 1:
        assert active_turns >= 20
    data = vis.astype("c8" if dtype == "f4" else "c16")
    w = weight.astype(dtype)
    kw = dict(
        uvw=coords,
        freq=freq,
        pixsize_x=pixel,
        pixsize_y=pixel,
        wgt=w,
        mask=mask,
        epsilon=eps,
        do_wgridding=True,
        divide_by_n=False,
        allow_nshift=True,
    )

    def products(api, flip_w=False):
        return (
            api.vis2dirty(vis=data, flip_w=flip_w, **dim, **kw),
            api.vis2dirty(vis=np.ones_like(data), flip_w=flip_w, **dim, **kw),
            api.dirty2vis(dirty=sky.astype(dtype), flip_w=flip_w, **kw),
        )

    out = products(wheel)
    dirty, psf, pred = out
    ref = products(oracle, flip_w=True)
    exact = point * mask * w
    lhs = dirty[7, 18]
    rhs = np.vdot(pred.astype("c16"), data.astype("c16")).real
    repeat = products(wheel)
    same = all(a.tobytes() == b.tobytes() for a, b in zip(out, repeat, strict=True))
    print(dtype, eps, digest(out), "repeat", same)
    print("unaligned ducc point", relative(products(oracle)[2], exact))
    errors = [float(relative(a, b)) for a, b in zip(out, ref, strict=True)]
    print("wheel/ducc max/peak D P V", *errors)
    print("point max/peak wheel ducc", relative(pred, exact), relative(ref[2], exact))
    for name, result in (("wheel", pred), ("ducc", ref[2])):
        rms_ratio = np.linalg.norm(result - exact) / np.linalg.norm(exact)
        print(name, "point rms/rms", rms_ratio)
    print("adjoint", abs(lhs - rhs) / max(abs(lhs), abs(rhs)))
    print("PSF reversal max/peak", relative(psf[1:, 1:], psf[:0:-1, :0:-1]))
    flat = dict(kw, uvw=coords * [1, 1, 0])
    p0 = wheel.vis2dirty(vis=np.ones_like(data), **dim, **flat)
    print("zero-w reversal max/peak", relative(p0[1:, 1:], p0[:0:-1, :0:-1]))
    changed = mask.copy()
    changed[0, 0] ^= 1
    masked = wheel.vis2dirty(vis=np.ones_like(data), **dim, **dict(kw, mask=changed))
    print("one mask bit changes PSF bytes", masked.tobytes() != psf.tobytes())
    paired = dict(kw, **dim, single=dtype == "f4")
    d1, p1 = wheel.dirty_psf(vis=data, **paired)
    d2, p2 = wheel.dirty_psf(vis=-data, **paired)
    print("data sign changes dirty", d1.tobytes() != d2.tobytes())
    print("data sign keeps paired PSF", p1.tobytes() == p2.tobytes())


if __name__ == "__main__":
    cases = (("f4", 1e-4), ("f8", 1e-6), ("f8", 1e-10))
    for precision, epsilon in (*cases, ("f8", 1e-12)):
        probe(precision, epsilon)
    for precision, epsilon in cases:
        probe(precision, epsilon, w_scale=32)
