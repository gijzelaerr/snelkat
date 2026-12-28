# SPDX-License-Identifier: MIT
"""Four ways to take the continuum out of a line cube (research/contsub-quality-224.md)

    python recipes.py hold-out COPY.ms
    python recipes.py real CUT.ms --field 1 [--model PREFIX --channels-out N] --out DIR
    python recipes.py casa CUT.ms CASA.ms --field 1 --out DIR
    python recipes.py contsub DIR LINE.fits
    python recipes.py simulate --out DIR
    python recipes.py score BLIND SIMULATION --selfcal DIR --casa DIR --contsub FILE --out DIR

`real` reads gate L-1's cut and never writes it. `hold-out` flags the held-out
channels in a *copy* of it, to clean a model that has not seen them; `real
--model` with that model is the run that decides, and `real` without it takes
MODEL_DATA, for the check against CASA. `casa` repeats arm MUI from
CASA's own uvcontsub output (its DATA column, the only one it writes); `contsub` compares the
stamp that `real` writes (DIR/stamp.fits) with contsub 1.0.5's line cube of it
(contsub_seeded.py STAMP PREFIX 3 4000 0). `score` applies the frozen rule."""

import argparse
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
from snel import (
    core_model,
    core_ms,
    core_ms_write,
    core_weights,
    core_wgridder,
    line_fit,
    line_imcontsub,
)

ARCSEC, LIGHT, KM_S = math.pi / 648000, 299_792_458.0, 299_792.458
HI = 1.420405752e9
RECIPES = ("M", "MU", "MUI", "MF")
HELD = (60, 69)  # `cut.ms` channels no fit sees
FIT = "0:0~36;46~59;70~95"  # gate L-1's, without them
SOURCES, RADIUS, APART = 10, 300.0, 600.0  # arcsec
REAL = {"size": 4096, "scale": 1.5, "window": 9, "grow": 4, "segments": 4000.0}
SIM = {"size": 2880, "scale": 3.0, "window": 31, "grow": 16, "segments": 1000.0}
CLIP, ROUNDS = 2.3, 5
AT_NOISE, SAME, KEEPS = 1.10, 0.05, (0.95, 1.05)
SEED, DRAWS = 224, 10_000
DEC = math.radians(-60.9)
CASA_LIMIT = 0.01


class Void(RuntimeError):
    """The run decides nothing."""


# -- the recipes -----------------------------------------------------------------------


def rms(x, axis=None):
    """1.4826 x MAD; NaN left out."""
    middle = np.nanmedian(x, axis=axis, keepdims=True)
    return 1.4826 * np.nanmedian(np.abs(x - middle), axis=axis)


def median_smooth(freq, spectra, window, grow, forced=None):
    """MIGHTEE DR1's continuum (arXiv:2409.17713, section 3.6) of (P, C) spectra:
    five rounds of clipping at 2.3 sigma, single-channel detections dropped,
    the rest grown by `grow` channels, linear interpolation across the mask,
    a running median and a first-order Savitzky-Golay filter, both `window`
    channels wide. `forced` (C,): channels masked whatever they hold."""
    from scipy import ndimage

    p, c = spectra.shape
    finite = np.isfinite(spectra)
    out = np.full((p, c), np.nan)
    good = finite.any(axis=1)
    if not good.any():
        return out
    y, ok = np.asarray(spectra[good], float), finite[good]
    use = ok if forced is None else ok & ~np.asarray(forced)[None]
    keep = use.copy()
    for _ in range(ROUNDS):
        held = np.where(keep, y, np.nan)
        middle = np.nanmedian(held, axis=1, keepdims=True)
        keep = use & (np.abs(y - middle) <= CLIP * rms(held, axis=1)[:, None])
    line = use & ~keep
    row = np.ones((1, 3), bool)
    line = ndimage.binary_dilation(
        ndimage.binary_erosion(line, row), row, iterations=grow
    )
    mask = line | ~use
    x = np.arange(c)
    smooth = np.empty_like(y)
    for i in range(len(y)):
        there = ~mask[i]
        if there.sum() < 2:
            there = use[i]
        smooth[i] = np.interp(x, x[there], y[i, there]) if there.any() else np.nan
    smooth = ndimage.median_filter(smooth, size=(1, window), mode="nearest")
    # first order on evenly spaced channels, symmetric window: a running mean
    smooth = ndimage.uniform_filter1d(smooth, window, axis=1, mode="nearest")
    out[good] = smooth
    return out


def spline(freq, spectra, segments, masked=None):
    """`snel line imcontsub`'s continuum; `masked` (P, C) or (C,) left out."""
    w = np.ones(spectra.shape)
    if masked is not None:
        w = np.where(masked, 0.0, w)
    return line_imcontsub.fit_spectra(freq, spectra, w, 3, segments, seed=0)


def finish(freq, m, mu, setup, forced=None, masked=None):
    """{recipe: spectra without continuum} from the spectra of M and MU."""
    if masked is None:
        masked = forced
    return {
        "M": m,
        "MU": mu,
        "MUI": mu - spline(freq, mu, setup["segments"], masked),
        "MF": m - median_smooth(freq, m, setup["window"], setup["grow"], forced),
    }


# -- imaging ------------------------------------------------------------------------------


def planes(uvw, freq, sets, weight, setup):
    """Yields (channel, [image per set]), Briggs 0.5 per channel. `weight`
    (rows, chans) is zero where flagged; a channel without weight is NaN."""
    n, scale = setup["size"], setup["scale"]
    for c in range(len(freq)):
        w = np.ascontiguousarray(weight[:, c : c + 1], np.float32)
        if not w.any():
            yield c, [np.full((n, n), np.nan, np.float32) for _ in sets]
            continue
        briggs = core_weights.imaging_weights(
            uvw, core_weights.wsclean_wavelengths(freq[c : c + 1]), w,
            np.ones(len(uvw), bool), width=n, height=n,
            pixel_scale=core_weights.pixel_scale_radians(scale), return_grid=False,
        )["weights"]  # fmt: skip
        yield c, [
            core_wgridder.fits_image(
                uvw, freq[c : c + 1], np.ascontiguousarray(vis[:, c : c + 1]), w, n, n,
                scale, imaging_weights=briggs,
            )["dirty"].astype(np.float32)
            for vis in sets
        ]  # fmt: skip


def disc(setup, y, x):
    """Flat pixel numbers within RADIUS of (y, x), or None outside."""
    n, r = setup["size"], RADIUS / setup["scale"]
    k = math.floor(r)
    dy, dx = np.mgrid[-k : k + 1, -k : k + 1]
    inside = np.hypot(dy, dx) <= r
    yy, xx = y + dy[inside], x + dx[inside]
    if yy.min() < 0 or xx.min() < 0 or yy.max() >= n or xx.max() >= n:
        return None
    return yy * n + xx


def brightest(model, setup):
    """The ten brightest places of the model's image, 10' apart, whose discs lie
    in the image: [(y, x)]."""
    left, n = np.abs(model), setup["size"]
    edge = math.ceil(RADIUS / setup["scale"]) + 1
    left[:edge] = left[-edge:] = left[:, :edge] = left[:, -edge:] = 0
    yy, xx = np.ogrid[:n, :n]
    out = []
    for _ in range(SOURCES):
        y, x = np.unravel_index(int(left.argmax()), left.shape)
        if left[y, x] <= 0:
            raise Void(f"only {len(out)} sources 10' apart in the image")
        out.append((int(y), int(x)))
        left[np.hypot(yy - y, xx - x) * setup["scale"] < APART] = 0
    return out


def empty(model, sources, setup, count=SOURCES, draws=2000):
    """The `count` discs, clear of the sources and of each other, where the
    model's image is weakest at its brightest pixel."""
    rng, n = np.random.default_rng(SEED), setup["size"]
    edge, apart = math.ceil(RADIUS / setup["scale"]) + 1, APART / setup["scale"]
    seen = []
    for _ in range(draws):
        y, x = (int(v) for v in rng.integers(edge, n - edge, 2))
        if any(math.hypot(y - a, x - b) < apart for a, b in sources):
            continue
        seen.append((float(np.abs(model.ravel()[disc(setup, y, x)]).max()), y, x))
    out = []
    for _, y, x in sorted(seen):
        if all(math.hypot(y - a, x - b) >= apart for a, b in out):
            out.append((y, x))
            if len(out) == count:
                return out
    raise Void(f"only {len(out)} empty discs")


def residuals(cubes, spots):
    """{recipe: (rms per source and channel (10, C) over M's rms in the empty
    discs, the recipe's own rms there (C,))} from {recipe: [spectra (P, C) per
    disc]}, sources first. One denominator for all: a recipe that raises the
    noise everywhere must not look better for it. A disc in which a recipe
    blanks pixels that M has gives NaN."""
    each = {}
    for name, discs in cubes.items():
        each[name] = np.array([rms(d, axis=0) for d in discs])
        for k, (d, m) in enumerate(zip(discs, cubes["M"], strict=True)):
            each[name][k, (np.isnan(d) & np.isfinite(m)).any(axis=0)] = np.nan
    base = np.median(each["M"][spots:], axis=0)
    with np.errstate(invalid="ignore", divide="ignore"):
        return {
            name: (v[:spots] / base, np.median(v[spots:], axis=0))
            for name, v in each.items()
        }


def continuum_left(freq, sets, uvw, weight, model_vis, setup, forced=None):
    """Images M and MU, applies the recipes in twenty discs, and measures them."""
    middle = [c for c in range(len(freq)) if weight[:, c].any()]
    some = middle[:: max(len(middle) // 8, 1)]
    model = np.zeros((setup["size"],) * 2)
    for _, (picture,) in planes(uvw, freq[some], [model_vis[:, some]], weight[:, some],
                                setup):  # fmt: skip
        model += picture / len(some)
    sources = brightest(model.copy(), setup)
    spots = sources + empty(model, sources, setup)
    pixels = [disc(setup, *s) for s in spots]
    m, mu = ([np.empty((len(p), len(freq)), np.float32) for p in pixels] for _ in "ab")
    for c, (one, two) in planes(uvw, freq, sets, weight, setup):
        for k, p in enumerate(pixels):
            m[k][:, c], mu[k][:, c] = one.ravel()[p], two.ravel()[p]
    cubes = {name: [] for name in RECIPES}
    for a, b in zip(m, mu, strict=True):
        for name, spectra in finish(freq, a, b, setup, forced).items():
            cubes[name].append(spectra)
    flux = [float(model[s]) for s in sources]
    return residuals(cubes, len(sources)), spots, flux, mu[0]


def report(measured, channels, each=False):
    """r of section 4 over `channels`, with the per-source values; `each` adds
    every source's and channel's, which the rule needs."""
    out = {}
    for name, (ratio, own) in measured.items():
        out[name] = {
            "r": float(np.nanmedian(ratio[:, channels])),
            "r_per_source": np.nanmedian(ratio[:, channels], axis=1).tolist(),
            "empty_rms_jy": float(np.nanmedian(own[channels])),
            "empty_rms_over_m": float(np.nanmedian((own / measured["M"][1])[channels])),
        }
        if each:
            out[name]["each"] = ratio[:, channels].tolist()
    return out


# -- the real cut ------------------------------------------------------------------------


def hold_out(args):
    """Flags the held-out channels of a copy."""
    if Path(args.ms).resolve().name == "cut.ms":
        raise SystemExit("that is the gate's own cut: give a copy under another name")
    t = core_ms_write.open_table(str(args.ms), readonly=False)
    flag = t.getcol("FLAG").astype(bool)
    if flag.shape[1] != 96:
        raise SystemExit(f"{flag.shape[1]} channels, gate L-1's cut has 96")
    flag[:, HELD[0] : HELD[1] + 1] = True
    t.putcol("FLAG", flag)
    t.close()
    return {"flagged_channels": list(HELD), "rows": len(flag)}


def read(ms, field, fitted, casa=None, model=None, channels_out=1):
    """(uvw, freq, Stokes I of M, of MU, of the model, weight) for `field`;
    with `casa`, MU is that MS's DATA, where CASA's uvcontsub puts its result. The model is MODEL_DATA, or
    is predicted from the images `model`."""
    with core_ms.open_table(Path(ms) / "SPECTRAL_WINDOW") as t:
        freq = np.asarray(t.getcol("CHAN_FREQ"), float).reshape(-1)
    parts = []
    with core_ms.open_table(ms) as t:
        other = core_ms.open_table(casa) if casa else None
        ids, ant = t.getcol("FIELD_ID"), (t.getcol("ANTENNA1"), t.getcol("ANTENNA2"))
        rows = np.flatnonzero((ids == field) & (ant[0] != ant[1]))
        if other is not None:
            for key in ("TIME", "ANTENNA1", "ANTENNA2", "FIELD_ID"):
                if not np.array_equal(t.getcol(key), other.getcol(key)):
                    raise Void(f"CASA's MS has other rows ({key})")
        predicted = None
        if model:
            predicted = core_model.ModelRows(ms, model, field, rows,
                                             channels_out=channels_out)  # fmt: skip
            if not predicted.complete:
                raise Void("the model images do not cover every channel")
        for lo in range(0, len(rows), 20_000):
            sel = rows[lo : lo + 20_000]
            data = t.getcol_rows("CORRECTED_DATA", sel)
            if predicted is None:
                sky_vis = t.getcol_rows("MODEL_DATA", sel)
            else:
                sky_vis = predicted(np.arange(lo, lo + len(sel)))
            flag = t.getcol_rows("FLAG", sel).astype(bool)
            flag |= t.getcol_rows("FLAG_ROW", sel).astype(bool)[:, None, None]
            w = t.getcol_rows("WEIGHT_SPECTRUM", sel)
            line = data - sky_vis
            if other is None:
                flat, bad = line_fit.subtract_continuum(line, w, flag, fitted, freq)
            else:
                flat = other.getcol_rows("DATA", sel)
                bad = flag | other.getcol_rows("FLAG", sel).astype(bool)
            m, wm = core_weights.stokes_i(line, w, bad)
            mu, _ = core_weights.stokes_i(flat, w, bad)
            parts.append((t.getcol_rows("UVW", sel), m, mu,
                          core_weights.stokes_i(sky_vis, w, bad)[0], wm))  # fmt: skip
        if other is not None:
            other.close()
    uvw, m, mu, sky, w = (np.concatenate(v) for v in zip(*parts, strict=True))
    return np.asarray(uvw, float), freq, m, mu, sky, w


def real(args):
    out = Path(args.out)
    probe = Path(args.ms) / "SPECTRAL_WINDOW"
    with core_ms.open_table(probe) as t:
        freq = np.asarray(t.getcol("CHAN_FREQ"), float).reshape(-1)
    if len(freq) != 96:
        raise Void(f"{len(freq)} channels, gate L-1's cut has 96")
    fitted = line_fit.channel_selection(FIT, freq)
    uvw, freq, m, mu, sky, w = read(
        args.ms, args.field, fitted, getattr(args, "casa", None),
        getattr(args, "model", None), getattr(args, "channels_out", 1),
    )  # fmt: skip
    held = np.zeros(len(freq), bool)
    held[HELD[0] : HELD[1] + 1] = True
    measured, spots, flux, first = continuum_left(
        freq, [m, mu], uvw, w, sky, REAL, forced=~fitted
    )
    for name in RECIPES:
        if not np.isfinite(measured[name][1][held]).all():
            raise Void(f"{name} has no value in a held-out channel")
    np.savez_compressed(out / "ratios.npz", **{k: v[0] for k, v in measured.items()})
    write_stamp(out / "stamp.fits", first, freq)
    return {"held_out": report(measured, held, each=True),
            "fitted": report(measured, fitted),
            "model": getattr(args, "model", None) or "MODEL_DATA",
            "spots": spots, "model_peak_jy": flux}  # fmt: skip


def write_stamp(path, spectra, freq):
    """The brightest source's disc of MU as a cube, one column per pixel, for
    contsub; only channels with data."""
    from astropy.io import fits

    good = np.isfinite(spectra).all(axis=0)
    first, last = np.flatnonzero(good)[[0, -1]]
    data = np.nan_to_num(spectra[:, first : last + 1].T[:, None, :]).astype(np.float32)
    header = fits.Header()
    step = float(freq[1] - freq[0])
    for k, (kind, value, delta, unit) in enumerate(
        (("RA---SIN", 243.8, -1.5 / 3600, "deg"), ("DEC--SIN", -60.9, 1.5 / 3600, "deg"),
         ("FREQ", float(freq[first]), step, "Hz")), 1):  # fmt: skip
        header[f"CTYPE{k}"], header[f"CRVAL{k}"], header[f"CDELT{k}"] = (
            kind,
            value,
            delta,
        )
        header[f"CRPIX{k}"], header[f"CUNIT{k}"] = 1.0, unit
    header["RESTFRQ"] = HI
    fits.PrimaryHDU(data, header).writeto(path)


def contsub(args):
    """The rms of our spline and of contsub's on the same stamp, no mask."""
    from astropy.io import fits

    stamp = Path(args.folder) / "stamp.fits"
    line_imcontsub.subtract(stamp, prefix=Path(args.folder) / "stamp-snel", order=3,
                            segments_kms=REAL["segments"], seed=0, overwrite=True)  # fmt: skip
    ours = fits.getdata(Path(args.folder) / "stamp-snel-line.fits")[:, 0]
    theirs = np.asarray(fits.getdata(args.line)).reshape(ours.shape)
    ratio = float(np.nanmedian(rms(ours, axis=1) / rms(theirs, axis=1)))
    return {"rms_ratio": ratio, "passes": within(ratio)}


# -- the simulation -------------------------------------------------------------------------


def smooth(rng, x, size, terms=3):
    """`size` random smooth curves over `x`, unit variance."""
    span = (x - x[0]) / (x[-1] - x[0])
    k = np.arange(1, terms + 1)
    a, turn = rng.normal(size=(*size, terms)), rng.uniform(0, 2 * np.pi, (*size, terms))
    return (a[..., None] * np.cos(np.pi * k[:, None] * span + turn[..., None])).sum(
        -2
    ) / (math.sqrt(terms / 2))


def tracks(times, dec=DEC):
    """MeerKAT's uvw (rows, 3), antennas and time index for hour angles `times`."""
    from snel import simtruth

    xyz = simtruth.antenna_table()[0]
    xyz = xyz - xyz.mean(axis=0)
    a1, a2 = np.triu_indices(len(xyz), 1)
    turned = []
    lon = math.radians(21.44389)
    x = xyz[:, 0] * math.cos(lon) + xyz[:, 1] * math.sin(lon)
    y = -xyz[:, 0] * math.sin(lon) + xyz[:, 1] * math.cos(lon)
    for h in times:
        s, c = math.sin(h), math.cos(h)
        u = s * x + c * y
        v = -math.sin(dec) * (c * x - s * y) + math.cos(dec) * xyz[:, 2]
        w = math.cos(dec) * (c * x - s * y) + math.sin(dec) * xyz[:, 2]
        ant = np.stack([u, v, w], axis=1)
        turned.append(ant[a2] - ant[a1])
    n = len(a1)
    return np.concatenate(turned), np.tile(a1, len(times)), np.tile(a2, len(times)), (
        np.repeat(np.arange(len(times)), n))  # fmt: skip


def wave(uvw, freq, el, em):
    n1 = math.sqrt(1 - el * el - em * em) - 1
    path = uvw[:, 0] * el + uvw[:, 1] * em + uvw[:, 2] * n1
    return np.exp(2j * np.pi / LIGHT * path[:, None] * freq).astype(np.complex64)


def place(rng, taken, low, high, apart, setup):
    """A pixel (y, x) whose distance to the centre is `low` to `high` radians and
    to every one of `taken` at least `apart` radians."""
    step, n = setup["scale"] * ARCSEC, setup["size"]
    for _ in range(100_000):
        r, a = math.sqrt(rng.uniform(low**2, high**2)), rng.uniform(0, 2 * math.pi)
        y, x = (
            round(n / 2 + r * math.cos(a) / step),
            round(n / 2 - r * math.sin(a) / step),
        )
        if all(math.hypot(y - q, x - p) * step >= apart for q, p in taken):
            return y, x
    raise Void("no room for another source")


def simulate(args, channels=400, steps=60, setup=SIM):
    """Section 3's simulated field: r of each recipe, and the flux each keeps."""
    rng = np.random.default_rng(SEED)
    freq = HI - 26_123.0 * (np.arange(channels) - channels // 2)
    freq = np.sort(freq)
    uvw, a1, a2, at = tracks(np.linspace(-0.13, 0.13, steps))
    step = setup["scale"] * ARCSEC

    def lm(spot):
        half = setup["size"] / 2
        return -(spot[1] - half) * step, (spot[0] - half) * step

    room = (setup["size"] / 2 - RADIUS / setup["scale"] - 2) * step
    sources = []
    for _ in range(SOURCES):
        sources.append(
            place(rng, sources, 0, min(math.radians(1), room), APART * ARCSEC, setup)
        )
    flux = np.geomspace(1.0, 0.1, SOURCES)
    slope = rng.normal(-0.7, 0.3, SOURCES)
    model = np.zeros((len(uvw), channels), np.complex64)
    for spot, s, alpha in zip(sources, flux, slope, strict=True):
        model += wave(uvw, freq, *lm(spot)) * (s * (freq / HI) ** alpha).astype(
            np.float32
        )
    ants, blocks = int(a2.max()) + 1, max(steps // 10, 1)  # new gains every 10 steps
    gain = 1 + 0.01 * smooth(rng, freq, (blocks, ants))
    gain = gain * np.exp(1j * math.radians(1) * smooth(rng, freq, (blocks, ants)))
    block = np.minimum(at // 10, blocks - 1)
    error = (gain[block, a1] * np.conj(gain[block, a2])).astype(np.complex64)
    # an image noise of 0.2 mJy per channel, one hour of MeerKAT at 26 kHz
    sigma = 2e-4 * math.sqrt(len(uvw))
    left = model * (error - 1)
    del error
    for part in (left.real, left.imag):
        part += np.float32(sigma) * rng.standard_normal(left.shape, np.float32)
    weight = np.ones(left.shape, np.float32)
    every = np.ones(channels, bool)

    def fit(vis):
        out = np.empty_like(vis)
        for lo in range(0, len(vis), 10_000):
            v = vis[lo : lo + 10_000, :, None]
            out[lo : lo + 10_000] = line_fit.subtract_continuum(
                v, np.ones(v.shape), np.zeros(v.shape, bool), every, freq
            )[0][..., 0]
        return out

    measured, spots, _, _ = continuum_left(
        freq, [left, fit(left)], uvw, weight, model, setup
    )
    noise = float(np.median(measured["MU"][1]))
    # the lines: half within 5' of a bright source, half away from all
    lines, taken = [], list(sources)
    velocity = KM_S * abs(freq[1] - freq[0]) / HI
    for k in range(20):
        near = k % 2 == 0
        if near:
            y0, x0 = sources[k // 2]
            r, a = rng.uniform(60, RADIUS) / setup["scale"], rng.uniform(0, 2 * math.pi)
            spot = round(y0 + r * math.cos(a)), round(x0 + r * math.sin(a))
        else:
            spot = place(rng, taken, 0, room, RADIUS * ARCSEC, setup)
        taken.append(spot)
        width = rng.uniform(50, 300) / velocity
        lines.append({"near": near, "spot": spot, "fwhm_channels": width,
                      "centre": rng.uniform(0.2, 0.8) * channels,
                      "peak_jy": rng.uniform(5, 30) * noise})  # fmt: skip
    with_lines = left.copy()
    x = np.arange(channels)
    for line in lines:
        shape = np.exp(
            -4 * math.log(2) * ((x - line["centre"]) / line["fwhm_channels"]) ** 2
        )
        line["shape"] = shape
        with_lines += wave(uvw, freq, *lm(line["spot"])) * (
            line["peak_jy"] * shape
        ).astype(np.float32)
    n = setup["size"]
    where = np.array([line["spot"][0] * n + line["spot"][1] for line in lines])
    got = np.empty((4, len(lines), channels), np.float32)
    sets = [left, fit(left), with_lines, fit(with_lines)]
    for c, pictures in planes(uvw, freq, sets, weight, setup):
        got[:, :, c] = [p.ravel()[where] for p in pictures]
    masked = np.array(
        [np.abs(x - v["centre"]) <= 1.5 * v["fwhm_channels"] for v in lines]
    )
    before = finish(freq, got[0], got[1], setup, masked=masked)
    after = finish(freq, got[2], got[3], setup, masked=masked)
    # without a mask, as a run that never looked for lines (reported only)
    before["MUI, no mask"] = finish(freq, got[0], got[1], setup)["MUI"]
    after["MUI, no mask"] = finish(freq, got[2], got[3], setup)["MUI"]
    near = np.array([v["near"] for v in lines])
    kept = {}
    for name in after:
        ratio = []
        for k, line in enumerate(lines):
            window = np.abs(x - line["centre"]) <= line["fwhm_channels"]
            put = line["peak_jy"] * line["shape"][window].sum()
            # other lines' sidelobes reach this pixel too: M holds them all
            others = after["M"][k] - before["M"][k] - line["peak_jy"] * line["shape"]
            gained = after[name][k] - before[name][k] - others
            ratio.append(float(gained[window].sum() / put))
        ratio = np.array(ratio)
        blanked = int(np.isnan(ratio).sum())  # no fit under the mask: a lost line
        ratio = np.nan_to_num(ratio)
        kept[name] = {"all": float(np.median(ratio)), "near": float(np.median(ratio[near])),
                      "blanked": blanked, "each": ratio.tolist()}  # fmt: skip
    for line in lines:
        del line["shape"]
    return {"residual": report(measured, np.ones(channels, bool)), "line_flux": kept,
            "noise_jy": noise, "spots": spots, "lines": lines,
            "channel_kms": velocity}  # fmt: skip


# -- the rule ------------------------------------------------------------------------------


def selection(each, names):
    """(gap, interval, optimism) of the recipe with the lowest pooled r in
    `names` to the next. `each`: {name: (sources, channels)}. Every draw takes
    sources with replacement, pools them as r does, and picks its own best:
    the optimism is by how much a gap found by picking exceeds the gap of the
    same pick in all the data. It is never negative, and it is taken off the
    interval too."""
    cube = np.array([each[n] for n in names])

    def gaps(pooled, best):
        """How far the others' lowest lies above `best`, per row."""
        rest = np.where(np.arange(len(names)) == best[:, None], np.inf, pooled)
        return rest.min(axis=1) - pooled[np.arange(len(pooled)), best]

    pick = np.random.default_rng(SEED).integers(
        0, cube.shape[1], (DRAWS, cube.shape[1])
    )
    pooled = np.concatenate(
        [np.median(cube[:, p].reshape(len(names), len(p), -1), axis=2).T
         for p in np.array_split(pick, 20)]
    )  # fmt: skip
    whole = np.median(cube.reshape(len(names), -1), axis=1)
    first, picked = np.full(DRAWS, whole.argmin()), pooled.argmin(axis=1)
    honest = gaps(np.broadcast_to(whole, pooled.shape), picked)
    optimism = max(float((gaps(pooled, picked) - honest).mean()), 0.0)
    low, high = np.quantile(gaps(pooled, first), (0.025, 0.975)) - optimism
    gap = float(gaps(whole[None], first[:1])[0])
    return gap, [float(low), float(high)], optimism


def judge(real, kept, checks=()):
    """Section 5. `real`: report() of the held-out channels, with `each`;
    `kept`: line_flux; `checks`: True, False, or None for one without a value."""
    each = {name: np.array(real[name]["each"], float) for name in RECIPES}
    flux = {n: [kept[n][k] for k in ("all", "near")] for n in RECIPES}
    missing = [f"{n}: a held-out channel has no r" for n, v in each.items()
               if not v.size or not np.isfinite(v).all()]  # fmt: skip
    missing += [
        f"{n}: no line flux" for n, v in flux.items() if not np.isfinite(v).all()
    ]
    missing += ["a check has no value"] * (None in checks)
    out = {"missing": missing}
    if False in checks:
        return {**out, "verdict": "void: a check against CASA or contsub failed"}
    if missing:
        return {**out, "verdict": "undecided: a figure is missing"}
    r = {n: float(np.median(v)) for n, v in each.items()}
    line = {n: all(KEEPS[0] <= v <= KEEPS[1] for v in flux[n]) for n in RECIPES}
    out |= {"r": r, "keeps_the_line": line,
            "at_the_noise": {n: v <= AT_NOISE for n, v in r.items()}}  # fmt: skip
    # a recipe that eats the line is out before the residuals are compared; M,
    # which only subtracts the model, is a candidate like the others
    allowed = sorted((n for n in RECIPES if line[n]), key=r.get)
    out["advised_against"] = [n for n in RECIPES if not line[n]]
    if not line["M"]:
        return {**out, "verdict": "void: M changes no line, and must keep it"}
    if allowed == ["M"]:
        return {**out, "verdict": "M: the only one that keeps the line"}
    gap, interval, optimism = selection(each, allowed)
    out |= {"gap": gap, "gap_interval": interval, "gap_optimism": optimism}
    best, second = allowed[:2]
    if r[best] > r["M"] - SAME:
        return {**out, "verdict": "null: nothing gained over subtracting the model"}
    steps = [n for n in allowed if n != "M"]
    if len(steps) > 1 and r[steps[-1]] - r[best] <= SAME:
        same = ", ".join(sorted(steps))
        return {**out, "verdict": f"null: no difference between {same}"}
    if gap - optimism > SAME and interval[0] > 0:
        return {**out, "verdict": f"{best} is best, before {second}"}
    return {**out, "verdict": f"not decided between {best} and {second}"}


def within(ratio):
    """True or False, or None for a ratio that is not a number."""
    return abs(ratio - 1) <= CASA_LIMIT if math.isfinite(ratio) else None


def score(args):
    def load(folder):
        return json.loads((Path(folder) / "result.json").read_text())

    blind = load(args.real)
    if blind["model"] == "MODEL_DATA":
        raise Void("MODEL_DATA has seen the held-out channels")
    ratio = (
        load(args.casa)["held_out"]["MUI"]["r"]
        / load(args.selfcal)["held_out"]["MUI"]["r"]
    )
    checks = [
        within(ratio),
        json.loads(Path(args.contsub).read_text())["passes"],
    ]
    kept = load(args.simulation)["line_flux"]
    return {**judge(blind["held_out"], kept, checks), "casa_over_snel": ratio}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="command", required=True)
    for name in ("real", "casa"):
        q = sub.add_parser(name)
        q.add_argument("ms")
        if name == "casa":
            q.add_argument("casa", help="uvcontsub's output MS")
        else:
            q.add_argument("--model", help="gemclean -name, cleaned without 60-69")
            q.add_argument("--channels-out", type=int, default=1, help="of --model")
        q.add_argument("--field", type=int, default=1)
    sub.add_parser("simulate")
    sub.add_parser("hold-out").add_argument("ms", help="a copy, never the cut")
    q = sub.add_parser("contsub")
    q.add_argument("folder")
    q.add_argument("line")
    q = sub.add_parser("score")
    q.add_argument("real")
    q.add_argument("simulation")
    for name in ("--selfcal", "--casa", "--contsub"):
        q.add_argument(name, required=True)
    for name in ("real", "casa", "simulate", "score"):
        sub.choices[name].add_argument("--out", required=True)
    args = p.parse_args(argv)
    if args.command == "hold-out":
        print(json.dumps(hold_out(args)))
        return 0
    if args.command == "contsub":
        target = Path(args.folder) / "contsub.json"
    else:
        out = Path(args.out).resolve()
        if getattr(args, "ms", None) and Path(args.ms).resolve() in (out, *out.parents):
            p.error("--out must be outside the MS")
        out.mkdir(parents=True)
        target = out / "result.json"
    run = {"real": real, "casa": real, "simulate": simulate, "contsub": contsub,
           "score": score}[args.command]  # fmt: skip
    started = time.perf_counter()
    try:
        result = run(args)
    except Void as exc:
        result = {"verdict": f"void: {exc}"}
    result["seconds"] = time.perf_counter() - started
    text = json.dumps(result, indent=1)
    target.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 2 if str(result.get("verdict", "")).startswith("void") else 0


if __name__ == "__main__":
    sys.exit(main())
