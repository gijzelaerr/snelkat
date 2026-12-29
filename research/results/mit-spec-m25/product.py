# SPDX-License-Identifier: MIT
"""Test the two B1 products. No writes by default.

For glacier, --temporary-fixtures materialises the test inputs beneath this
probe directory for the duration of the call. --full prints every gate value.
"""
import gc
import json
import sys
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np


def attempt(tag, fn, *args):
    try:
        value = fn(*args)
        if isinstance(value, np.ndarray):
            print(tag, value.shape, value.dtype, value.ravel()[:8])
        else:
            print(tag, value)
        return value
    except Exception as exc:
        print(tag, type(exc).__name__, str(exc))


def fixture(b, root, case, change=None):
    # Inputs from tests/test_beam_holography.py and tests/test_b1_pointing_selfcal.py.
    m = (np.arange(b.NPIX) - b.CENTRE_INDEX) * b.PIXEL_DEG
    x, y = np.meshgrid(m, m)
    channels = [0, 2, 5]

    def maps(cx, cy, width, scale, pointing):
        out = np.zeros((4, 6, m.size, m.size), np.complex64)
        for i in range(6):
            w = width * (1 + (0.05 if pointing else 0.1) * i)
            v = np.exp(-2 * np.log(2) * ((x - cx) ** 2 + (y - cy) ** 2) / w**2)
            out[0, i] = scale * v
            out[1, i] = 0.01j * v * (x - cx) if pointing else 0.01j * v
            out[3, i] = (0.95 if pointing else 0.9) * v
        return out

    if case == "pointing":
        avg = maps(0.02, -0.03, 1, 1, True)
        a = maps(0.05, -0.01, 1.02, 1, True)[:, channels]
        d = maps(-0.03, 0.04, 0.98, 1.01, True)[:, channels]
    else:
        avg = maps(0.05, -0.1, 1, 1, False)
        a = avg[:, channels]
        d = 1.01 * a
    if change == "edge":
        avg[0, :, :, -1] = 1
    if change == "zero":
        avg[:] = 0
    if change == "nan":
        avg[0, :, b.CENTRE_INDEX, b.CENTRE_INDEX] = np.nan
    if change != "no average":
        np.save(root / "array_average_native.npy", avg)
    if change != "no sampled":
        np.save(root / "antennas_sampled.npy", np.stack([a, d], axis=1))
    freq = 1000.0 + 10.0 * np.arange(6)
    if change == "uneven":
        freq = np.array([1000, 1001, 1020, 1025, 1031, 1050], dtype=float)
    if change == "reverse":
        freq = freq[::-1]
    if change == "duplicate":
        freq[2] = freq[1]
    pols = np.array([b"HH", b"HV", b"VH", b"VV"])
    names = np.array([b"m000", b"m001", b"array_average"])
    if change == "missing pol":
        pols = pols[:3]
    if change == "pol order":
        pols = pols[::-1]
    if change == "unicode":
        pols, names = pols.astype("U"), names.astype("U")
    if change == "margin":
        m = m + 0.01
    small = dict(pols=pols, antnames=names, freq_MHz=freq, margin_deg=m)
    if change == "missing freq":
        del small["freq_MHz"]
    if change == "no pols":
        del small["pols"]
    np.savez(root / "small.npz", **small)
    manifest = {"channels_sampled": channels, "antennas_sampled": [0, 1]}
    if change == "missing channels":
        manifest.pop("channels_sampled")
    if change == "missing key":
        manifest.pop("antennas_sampled")
    if change == "sparse":
        manifest["channels_sampled"] = [1, 3, 4]
    if change == "one":
        manifest["channels_sampled"] = [2]
    if change == "short":
        manifest["channels_sampled"] = [0, 2]
    if change == "reverse ants":
        manifest["antennas_sampled"] = [1, 0]
    (root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")


def gate(b, model, case):
    xx, yy = b.grid(1.5, b.PIXEL_DEG / 2)
    for ant in ("array_average", 0, 1):
        for mhz in (1000, 1010, 1011, 1015, 1020, 1025, 1030, 1040, 1050):
            freq = mhz * 1e6
            raw = model.raw_jones(ant, xx, yy, freq)
            j = model.jones(ant, xx, yy, freq)
            p = model.power_i(ant, xx, yy, freq)
            print("gate", case, model.flip, ant, mhz, raw.shape, raw.dtype,
                  j.shape, j.dtype, p.shape, p.dtype,
                  all(np.isfinite(arr).all() for arr in (raw, j, p)), np.max(p))
            if "--full" in sys.argv:
                for a, d, power in zip(raw.reshape(-1, 4), j.reshape(-1, 4), p.ravel(), strict=True):
                    print(*(float(z) for v in (*a, *d) for z in (v.real, v.imag)), float(power))


def sample(b, root, case, kw):
    print("fixture", case, kw)
    beam = b.HolographyBeam(root, **kw)
    for key in dir(beam):
        if key.startswith("_"):
            continue
        attr = getattr(beam, key)
        if not callable(attr):
            if isinstance(attr, np.ndarray):
                print(key, type(attr).__name__, attr.dtype, attr.shape, attr.ravel()[:6])
            else:
                print(key, attr)
    m = beam.margin_deg
    x, y = np.array([0, 0.1, -0.25]), np.array([0, -0.2, 0.05])
    for ant in ("array_average", "1", 0, 1, 2, b.ARRAY_AVERAGE, "m000", "absent", -1, None):
        attempt(("channels", ant), beam.channels_for, ant)
        for mhz in (999.999, 1000, 1010, 1015, 1020, 1040, 1050, 1050.001, np.nan):
            attempt(("bracket", ant, mhz), beam.bracket, ant, mhz * 1e6)
        attempt(("norm", ant), beam.norm, ant, 1.015e9)
        attempt(("raw", ant), beam.raw_jones, ant, x, y, 1.015e9)
        attempt(("J", ant), beam.jones, ant, x, y, 1.015e9)
    for ant in ("array_average", 1):
        for ch in (1, 2, 5):
            maps = attempt(("maps", ant, ch), beam._maps, ant, ch)
            if maps is not None:
                c = b.CENTRE_INDEX
                print("centre", maps[..., c, c])
                real, imag = beam._coefficients(ant, ch)
                print("coeff", real.shape, real.dtype, imag.dtype, real[..., c, c], imag[..., c, c])
    for loc in (m[0] - 1e-6, m[0], m[1], -3.93749, -3.90001, -3.90, -3.875001,
                -3.875, 0, 3.875, 3.875001, 3.9, 3.90001, 3.93749, m[-1], m[-1] + 1e-6, np.nan):
        px, py = np.array([loc, 0.0]), np.array([0.0, loc])
        attempt(("pixels", loc), beam.pixel_coordinates, px, py)
        attempt(("boundary", loc), beam.jones, "array_average", px, py, 1e9)
    for a, d in ((0.0, 0.0), (x, 0), (x[:, None], y[None, :]), (x[:0], y[:0]), (x, y[:2]), (x[:1], y[:1])):
        attempt("shape", beam.jones, "array_average", a, d, 1e9)
    attempt("freq vector", beam.jones, "array_average", x, y, np.full(x.shape, 1.015e9))
    if beam.flip in (1, -1):
        gate(b, beam, case + str(kw))


def changed(b, root, change):
    fixture(b, root, "holography", change)
    beam = b.HolographyBeam(root)
    x = np.array([0.0, 0.15])
    print("loaded", change, beam.antnames, beam.sampled_antennas)
    if change == "edge":
        from scipy.ndimage import map_coordinates, spline_filter

        x = np.array([-3.90625, -3.901, 0., 3.901, 3.90625])
        points = beam.pixel_coordinates(x, x)
        elem = beam.sample_channel("array_average", 0, x, x)
        print("edge", points, elem.shape, elem.dtype, elem[..., 0, 0])
        coeff = spline_filter(beam.average[0, 0].real, order=3, mode="mirror")
        for mode in ("mirror", "nearest", "constant"):
            ref = map_coordinates(coeff, points, order=3, mode=mode, prefilter=False)
            print("sample delta", mode, np.max(np.abs(elem[..., 0, 0] - ref)))
        for sign in (-1, 1):
            out = np.array([sign * np.nextafter(3.90625, np.inf)])
            attempt("x exterior", beam.pixel_coordinates, out, np.zeros(1))
            attempt("y exterior", beam.pixel_coordinates, np.zeros(1), out)
        z = np.array([0.125, 0.21])
        for ant, lo, hi, w in (("array_average", 1, 2, 0.5), (1, 0, 2, 0.75)):
            a = beam.sample_channel(ant, lo, z, -z)
            d = beam.sample_channel(ant, hi, z, -z)
            raw = beam.raw_jones(ant, z, -z, 1.015e9)
            norm = beam.norm(ant, 1.015e9)
            print("differences", ant, np.max(np.abs(raw - ((1 - w) * a + w * d))),
                  np.max(np.abs(beam.jones(ant, z, -z, 1.015e9) - raw / norm)))
    attempt(("origin", change), beam.pixel_coordinates, np.zeros(1), np.zeros(1))
    for ant in ("array_average", 1):
        for freq in (1000, 1010, 1020, 1050):
            attempt(("tie", change, ant, freq), beam.bracket, ant, freq * 1e6)
        attempt(("bracket", change, ant), beam.bracket, ant, 1.015e9)
        attempt(("norm", change, ant), beam.norm, ant, 1.015e9)
        attempt(("raw", change, ant), beam.raw_jones, ant, x, -x, 1.015e9)
        attempt(("J", change, ant), beam.jones, ant, x, -x, 1.015e9)


def main():
    from snel import beam_holography as b

    if "--temporary-fixtures" in sys.argv and "--root" not in sys.argv:
        # Close any memory maps held by the model before removing fixtures on Windows.
        with TemporaryDirectory(dir=Path(__file__).resolve().parent) as tmp:
            cmd = [sys.executable, "-I", "-B", "-W", "ignore", __file__, *sys.argv[1:], "--root", tmp]
            result = subprocess.run(cmd, stderr=subprocess.DEVNULL)
        if result.returncode:
            raise RuntimeError(f"fixture process returned {result.returncode}")
        return
    np.set_printoptions(precision=14, threshold=50)
    arr = np.zeros((2, 2, 5, 5), dtype="f4")
    arr[0, 1, 0, 0] = 1
    arr[1, 0, 2, 2] = 1
    h = attempt("prefilter", b._prefilter, arr)
    if h is not None:
        from scipy.ndimage import spline_filter

        for mode in ("mirror", "reflect", "nearest"):
            ref = np.array([[spline_filter(a, order=3, mode=mode) for a in row] for row in arr])
            print("prefilter delta", mode, np.max(np.abs(h - ref)))
        print("corner", h[0, 1], "middle", h[1, 0], "other", np.abs(h[0, 0]).max())
    if "--temporary-fixtures" not in sys.argv:
        print("pass --temporary-fixtures for product probes")
        return
    base = Path(sys.argv[sys.argv.index("--root") + 1])
    selected = sys.argv[sys.argv.index("--case") + 1] if "--case" in sys.argv else "all"
    for case in ("holography", "pointing"):
        if selected not in ("all", case):
            continue
        root = base / case
        root.mkdir()
        fixture(b, root, case)
        for kw in ({}, {"flip": -1}, {"native_average": False}, {"flip": -1, "native_average": False}, {"flip": 0}):
            try:
                sample(b, root, case, kw)
            except Exception as exc:
                print(case, kw, type(exc).__name__, str(exc))
            gc.collect()
    if selected not in ("all", "validation"):
        return
    for change in ("zero", "nan", "edge", "missing key", "missing channels", "missing freq", "no average", "no sampled", "pol order", "unicode",
                   "short", "sparse", "one", "missing pol", "no pols", "reverse ants", "uneven", "reverse", "duplicate", "margin"):
        directory = base / change
        directory.mkdir()
        try:
            changed(b, directory, change)
        except Exception as exc:
            print(change, type(exc).__name__, str(exc))
        gc.collect()


if __name__ == "__main__":
    try:
        main()
    except BaseException as exc:
        print(type(exc).__name__, str(exc))
        raise SystemExit(1) from None
