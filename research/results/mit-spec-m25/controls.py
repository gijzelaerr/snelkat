# SPDX-License-Identifier: MIT
"""Public control behaviour, fixture grids, handedness and frequency edges.

Pass --full for unrounded C-order sample pairs (real, imaginary), on stdout.
Without --full, large planes are summarised, never used to certify the gate.
"""
import sys
from importlib import metadata

import numpy as np


def show(tag, fn, *args, **kwargs):
    try:
        v = fn(*args, **kwargs)
        if isinstance(v, np.ndarray):
            a = v.reshape(-1)
            print(tag, v.shape, v.dtype, a if a.size <= 16 else a[:4])
        else:
            print(tag, v)
        return v
    except Exception as exc:
        print(tag, type(exc).__name__, str(exc))


def full_plane(model, label, ant, x, y, hz):
    raw = model.raw_jones(ant, x, y, hz)
    j = model.jones(ant, x, y, hz)
    p = model.power_i(ant, x, y, hz)
    print(label, hz, j.shape, j.dtype, p.shape, p.dtype, "finite",
          np.isfinite(raw).all(), np.isfinite(j).all(), np.isfinite(p).all(), "max", np.abs(j).max(axis=(0, 1)))
    if "--full" in sys.argv:
        for a, matrix, power in zip(raw.reshape(-1, 4), j.reshape(-1, 4), p.ravel(), strict=True):
            print(*(float(z) for v in (*a, *matrix) for z in (v.real, v.imag)), float(power))
    return p


def sample(b, model, label, hz):
    x, y = np.array([0, 0.3, -0.7, 1.1]), np.array([0, -0.4, 0.2, 0.9])
    for method in ("jones", "power_i", "raw_jones"):
        if hasattr(model, method):
            show((label, method), getattr(model, method), 0, x, y, hz)
    first = model.jones(0, x, y, hz)
    print("selector delta", label, np.max(abs(first - model.jones("array_average", x, y, hz))))
    show("average", model.jones, "array_average", x, y, hz)
    show("mismatch", model.jones, 0, x[:2], y[:3], hz)
    show("one", model.jones, 0, x[:1], y[:1], hz)
    show("nan coord", model.jones, 0, np.array([np.nan]), np.zeros(1), hz)
    show("nan freq", model.jones, 0, x[:1], y[:1], np.nan)
    if label in ("L", "UHF"):
        for mhz in ([900, 1000, 1284, 1650] if label == "L" else [550, 700, 816, 1050]):
            u, v = np.append(x, [2.0, 3.0]), np.append(y, [1.2, -0.4])
            a = model.raw_jones(0, u, v, mhz * 1e6)
            d = np.zeros_like(a)
            d[:, 0, 0] = model.model.HH(u, v, mhz)
            d[:, 1, 1] = model.model.VV(u, v, mhz)
            scale = np.sqrt(0.5 * np.sum(abs(d[0])**2))
            print("raw delta", label, mhz, np.max(abs(a - d)), "min", d.real.min(),
                  "J delta", np.max(abs(model.jones(0, u, v, mhz * 1e6) - d / scale)))
    show("scalar", model.jones, 0, 0.3, -0.4, hz)
    show("broadcast", model.jones, 0, x[:2, None], y[None, :2], hz)
    show("empty", model.jones, 0, x[:0], y[:0], hz)
    show("freq vector", model.jones, 0, x, y, np.full(x.shape, hz))
    show("reflect x", model.jones, 0, -x, y, hz)
    show("reflect y", model.jones, 0, x, -y, hz)
    for edge in (3.5, 4.0, 4.999, 5.0, 5.001, 6.0):
        for a, d in ((edge, 0), (0, edge), (-edge, 0), (0, -edge), (edge, edge)):
            show(("edge", a, d), model.jones, 0, np.array([a]), np.array([d]), hz)
    for edge in getattr(model, "band_hz", ()):
        for f in (np.nextafter(edge, -np.inf), edge, np.nextafter(edge, np.inf)):
            show(("limit", f), model.jones, 0, x[1:2], y[1:2], f)
    if label == "UHF":
        mhz = [549.999, 550, 700, 816, 1050, 1050.001, 1284]
    else:
        mhz = [856, 899.999, 900, 1000, 1050, 1284, 1284.049, 1284.05,
               1284.051, 1284.1, 1650, 1650.001, 1670, 1670.001, 1700]
    for f in mhz:
        show((label, f), model.jones, 0, x[1:2], y[1:2], f * 1e6)
        if label in ("L", "UHF"):
            show(("raw", f), model._raw, 0, x, y, f * 1e6)
    print("repeat delta", label, np.max(abs(model.jones(0, x, y, hz) - first)))
    xx, yy = b.grid(1.5, b.PIXEL_DEG)
    p = full_plane(model, label, 0, xx, yy, hz)
    show("fit", b.fit_main_lobe, p, xx, yy)
    if label != "UHF":
        xx, yy = b.grid(3.5, b.PIXEL_DEG)
        for f in (1.0e9, 1.015e9, 1.05e9, hz):
            full_plane(model, label, "array_average", xx, yy, f)


def direct(b):
    from importlib.resources import files

    from eidos.create_beam import recon_par, zernike_parameters

    data = files("eidos").joinpath("data/meerkat_beam_coeffs_ah_zp_dct.npy")
    # Only the trusted package resource. Report the schema, never its data.
    ah = np.load(data, allow_pickle=True).item()
    print("AH", {k: (v.shape, str(v.dtype)) for k, v in ah.items()})
    for n, thr in ((128, 20), (128, 10), (128, 5), (256, 20)):
        model = b.EidosBeam(npix=n, thresh=thr)
        params, freq = zernike_parameters(str(data), npix=n, diameter=10, thr=thr)
        print("params", n, thr, params.shape, freq.shape)
        for f in (1000, 1015, 1050, 1284, 1650):
            k = np.argmin(abs(freq - f))
            print("centre power", n, thr, f, model.power_i(0, 0., 0., f * 1e6))
            try:
                image = recon_par(params[k])
                print("direct", n, thr, f, image.shape, image.dtype)
            except Exception as exc:
                print("direct", n, thr, f, type(exc).__name__, str(exc))


def main():
    from snel import beam_holography as b

    np.set_printoptions(precision=13)
    if "--direct" in sys.argv:
        direct(b)
        return
    for label, cls, kw, f in (
        ("L", b.KatBeam, {}, 1.284e9),
        ("UHF", b.KatBeam, {}, 816e6),
        ("E128", b.EidosBeam, {"npix": 128}, 1.284e9),
        ("E128-", b.EidosBeam, {"npix": 128, "flip": -1}, 1.284e9),
        ("Edefault", b.EidosBeam, {}, 1.284e9),
    ):
        try:
            model = cls("UHF") if label == "UHF" else cls(**kw)
            print(label, getattr(model, "band_hz", None))
            sample(b, model, label, f)
        except Exception as exc:
            print(label, type(exc).__name__, str(exc))
    show("S", b.KatBeam, "S")
    for pair in ([580e6, 1080e6], [900e6, 1e9]):
        show(pair, lambda chan=pair: b.KatBeam(chan_freq=chan).model.name)
    try:
        print("eidos", metadata.version("eidos"))
    except metadata.PackageNotFoundError:
        print("EIDOS unavailable")
        return
    for n, flip in ((127, 1), (64, 0), (64, 2), (1, 1), (0, 1)):
        try:
            variant = b.EidosBeam(npix=n, flip=flip)
            show(("variant", n, flip), variant.jones, 0, np.array([0.0, 0.31]),
                 np.array([0.0, -0.17]), 1.284e9)
        except Exception as exc:
            print(n, flip, type(exc).__name__, str(exc))


if __name__ == "__main__":
    try:
        main()
    except BaseException as exc:
        print(type(exc).__name__, str(exc))
        raise SystemExit(1) from None
