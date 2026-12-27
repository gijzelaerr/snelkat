# SPDX-License-Identifier: MIT
"""Does a background reference help a light curve? (research/background-228.md)

    python measure.py MS --image FITS --model PREFIX [--channels-out M]
        --field F [--scans 7,9] --seed 20262281 --out DIR

Reads 100 empty positions and five rings of controls around each from the
residual of an MS, and applies the frozen rule (section 4). The MS is only
opened for reading. `--model` is the final image's name as gemclean got it: its
model is predicted in memory. `--model-column` subtracts a column instead.
`--ring` and `--estimate` read one combination only (the held-out reading).
Writes DIR/result.json and DIR/curves.npz."""

import os

os.environ.setdefault("RAYON_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import argparse
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
from snel import core_model, core_ms
from snel import lightcurve as lc

RINGS = (1.25, 2.5, 5.0, 10.0, 25.0)  # controls' distance in r½
CONTROLS, KEEP = 8, 5
POSITIONS, RADIUS_DEG = 100, 0.3
INTERVALS, MISSING = 450, 0.10
EMPTY_SIGMA, MAX_DRAWS = 5.0, 100_000
GAIN, GAIN_UPPER, OUTSIDE, NOISE = 0.70, 0.85, 0.5, 1.10
NOTHING, FOLLOWS = 0.05, 0.95
DRAWS, BOOT_SEED = 10_000, 228
ESTIMATES = ("I", "T")


class Void(RuntimeError):
    """The run decides nothing (section 4, "Void, not null")."""


# -- geometry -----------------------------------------------------------------------


def ring(radius):
    """(8, 2) offsets in radians."""
    angle = 2 * np.pi * np.arange(CONTROLS) / CONTROLS
    return radius * np.stack([np.cos(angle), np.sin(angle)], axis=1)


def half_radius(uvw, freq):
    """r½ (radians): where the beam of `uvw`, averaged over 16 angles, first
    falls to one half."""
    radii = np.arange(0.5, 121.0, 0.5) * lc.ARCSEC
    angle = 2 * np.pi * np.arange(16) / 16
    unit = np.stack([np.cos(angle), np.sin(angle)], axis=1)
    lm = (radii[:, None, None] * unit).reshape(-1, 2)
    profile = beam(uvw, freq, np.ones((len(uvw), len(freq)), np.float32), lm)
    profile = profile.reshape(len(radii), -1).mean(axis=1)
    below = np.flatnonzero(profile < 0.5)
    if not len(below) or below[0] == 0:
        raise Void("the beam does not fall to one half between 0.5 and 120 arcsec")
    k = int(below[0])
    part = (profile[k - 1] - 0.5) / (profile[k - 1] - profile[k])
    return float(radii[k - 1] + part * (radii[k] - radii[k - 1]))


def beam(uvw, freq, weight, lm):
    """The beam at offsets `lm`, without its w term (section 2)."""
    flat = np.array(uvw, np.float64)
    flat[:, 2] = 0.0
    return lc.dft(flat, freq, np.ones(weight.shape, np.complex64), weight, lm)[0]


class DeepImage:
    """Where the final image of the field is empty."""

    def __init__(self, path, centre):
        from astropy.io import fits

        with fits.open(path) as hdus:
            header = hdus[0].header
            self.data = np.asarray(hdus[0].data, np.float32).squeeze()
        if self.data.ndim != 2:
            raise ValueError(f"{path}: one image plane is needed")
        if "SIN" not in header["CTYPE1"]:
            raise ValueError(f"{path}: a SIN projection is needed")
        ra, dec = math.radians(header["CRVAL1"]), math.radians(header["CRVAL2"])
        if math.hypot((ra - centre[0] + math.pi) % (2 * math.pi) - math.pi,
                      dec - centre[1]) > 1e-7:  # fmt: skip
            raise ValueError(f"{path}: not centred on the field's phase centre")
        self.crpix = header["CRPIX1"] - 1, header["CRPIX2"] - 1
        self.step = math.radians(header["CDELT1"]), math.radians(header["CDELT2"])
        finite = self.data[np.isfinite(self.data)]
        self.sigma = lc.robust_sigma(finite)

    def empty(self, point, radius):
        x = self.crpix[0] + point[0] / self.step[0]
        y = self.crpix[1] + point[1] / self.step[1]
        r = radius / abs(self.step[0])
        x0, x1 = math.floor(x - r), math.ceil(x + r) + 1
        y0, y1 = math.floor(y - r), math.ceil(y + r) + 1
        if x0 < 0 or y0 < 0 or y1 > self.data.shape[0] or x1 > self.data.shape[1]:
            raise ValueError("a control lies outside the deep image")
        yy, xx = np.mgrid[y0:y1, x0:x1]
        near = np.hypot(xx - x, yy - y) <= max(r, 1.0)
        # a blank pixel is not known to be empty
        return bool(
            (np.abs(self.data[y0:y1, x0:x1][near]) < EMPTY_SIGMA * self.sigma).all()
        )


class Blank:
    sigma = None

    def empty(self, point, radius):
        return True


def layout(sky, r_half, seed, count=POSITIONS):
    """(positions (p, 2), empty controls (p, ring, 8)) by section 3."""
    rng = np.random.default_rng(seed)
    offsets = np.stack([ring(f * r_half) for f in RINGS])
    points, use = [], []
    for _ in range(MAX_DRAWS):
        r = math.radians(RADIUS_DEG) * math.sqrt(rng.uniform())
        angle = rng.uniform(0, 2 * math.pi)
        point = np.array([r * math.sin(angle), r * math.cos(angle)])
        if not sky.empty(point, r_half):
            continue
        good = np.array(
            [[sky.empty(point + o, r_half) for o in one] for one in offsets]
        )
        if (good.sum(axis=1) >= KEEP).all():
            points.append(point)
            use.append(good)
            if len(points) == count:
                return np.array(points), np.array(use), offsets
    raise Void(f"only {len(points)} positions in {MAX_DRAWS} draws")


# -- reading ------------------------------------------------------------------------


def curves(ms, field, points, offsets, *, model, scans=None, column="CORRECTED_DATA",
           limit=INTERVALS, log=print):  # fmt: skip
    """(f (k, p), controls (k, p, ring, 8), beam at the controls (k, ring, 8),
    facts). `model(positions in the selection)` gives the model cells to
    subtract, or `model` is a column name, or None."""
    freq, corr, _ = core_model.band(ms, field)
    if list(corr) != lc.LINEAR:
        raise ValueError("four linear correlations are needed")
    n = len(points)
    lm = np.concatenate(
        [points, (points[:, None, None] + offsets[None]).reshape(-1, 2)]
    )
    rows, sels = selection(ms, field, scans, limit)
    out, beams, valid = [], [], []
    with core_ms.open_table(ms) as t:
        for k, sel in enumerate(sels):
            data = t.getcol_rows(column, sel)
            if callable(model):
                cells = model(np.searchsorted(rows, sel))
            else:
                cells = None if model is None else t.getcol_rows(model, sel)
            uvw, vis, weight = lc._residual_from_arrays(
                data, cells, None, t.getcol_rows("FLAG", sel),
                t.getcol_rows("FLAG_ROW", sel), t.getcol_rows("UVW", sel), len(freq),
            )  # fmt: skip
            flux, wsum, _ = lc.dft(uvw, freq, vis, weight, lm)
            valid.append(wsum > 0)
            out.append(flux)
            beams.append(beam(uvw, freq, weight, offsets.reshape(-1, 2)))
            if k % 25 == 0:
                log(f"interval {k + 1}/{len(sels)}")
    out, beams, valid = np.array(out), np.array(beams), np.array(valid)
    return (
        out[:, :n],
        out[:, n:].reshape(len(out), n, len(offsets), CONTROLS),
        beams.reshape(len(out), len(offsets), CONTROLS),
        valid,
    )


def selection(ms, field, scans=None, limit=None):
    """(the field's rows, one sorted row array per integration)."""
    rows = np.sort(core_model.selected_rows(ms, field))
    with core_ms.open_table(ms) as t:
        times = t.getcol_rows("TIME", rows)
        if scans:
            keep = np.isin(t.getcol_rows("SCAN_NUMBER", rows), scans)
        else:
            keep = np.ones(len(rows), bool)
    chosen, times = rows[keep], times[keep]
    order = np.argsort(times, kind="stable")
    parts = np.split(chosen[order], np.flatnonzero(np.diff(times[order])) + 1)
    return rows, [np.sort(p) for p in parts[:limit]]


# -- the estimates and the rule --------------------------------------------------------


def referenced(f, controls, beams, use, other=False):
    """{(ring index, estimate): S (k, p)} (section 2). `use` (p, ring, 8): the
    empty controls. `other`: each position takes the next one's reference."""
    out = {}
    for r in range(controls.shape[2]):
        w = use[:, r] / use[:, r].sum(axis=1, keepdims=True)  # (p, 8)
        c = np.einsum("kpc,pc->kp", controls[:, :, r], w)
        leak = np.einsum("kc,pc->kp", beams[:, r], w)
        if other:  # none of the source's own flux is there
            c, leak = np.roll(c, 1, axis=1), np.zeros_like(leak)
        out[r, "I"] = (f - c) / (1 - leak)
        lbar = leak.mean(axis=0)
        out[r, "T"] = f - (c.mean(axis=0) - lbar * f.mean(axis=0)) / (1 - lbar)
    return out


def spread(x):
    """1.4826 x MAD over time, per position."""
    return lc.MAD_TO_SIGMA * np.median(np.abs(x - np.median(x, axis=0)), axis=0)


def rms(x, axis=None):
    return np.sqrt(np.mean(np.square(x), axis=axis))


def judge(f, controls, beams, use, only=None):
    """The numbers of section 3 and the verdict of section 4."""
    n, count = f.shape
    m, s = f.mean(axis=0), spread(f)
    limit = 3 * s / math.sqrt(n)
    out0 = float((np.abs(m) > limit).mean())
    draws = np.random.default_rng(BOOT_SEED).integers(0, count, (DRAWS, count))
    wrong = referenced(f, controls, beams, use, other=True)
    rows = []
    for (r, estimate), series in referenced(f, controls, beams, use).items():
        if only is not None and only != (RINGS[r], estimate):
            continue
        mean = series.mean(axis=0)
        ratios = rms(mean[draws], axis=1) / rms(m[draws], axis=1)
        row = {
            "ring_in_half_radii": RINGS[r],
            "estimate": estimate,
            "rms_jy": float(rms(mean)),
            "gain_ratio": float(rms(mean) / rms(m)),
            "gain_ratio_upper": float(np.quantile(ratios, 0.975)),
            "outside": float((np.abs(mean) > limit).mean()),
            "noise_ratio": float(np.median(spread(series) / s)),
            "own_flux_in_controls": float(
                (beams.mean(axis=0)[r] * use[:, r]).sum(axis=1).mean()
                / use[:, r].sum(axis=1).mean()
            ),
            "gain_ratio_of_another_position": float(
                rms(wrong[r, estimate].mean(axis=0)) / rms(m)
            ),
        }
        row["counts"] = bool(
            row["gain_ratio"] <= GAIN
            and row["gain_ratio_upper"] <= GAIN_UPPER
            and row["outside"] <= OUTSIDE * out0
            and row["noise_ratio"] <= NOISE
        )
        rows.append(row)
    result = {
        "integrations": n,
        "positions": count,
        "outside_before": out0,
        "rms_before_jy": float(rms(m)),
        "noise_per_integration_jy": float(np.median(s)),
        "combinations": rows,
        "chosen": None,
    }
    good = [row for row in rows if row["counts"]]
    if out0 < NOTHING:
        result["verdict"] = "null: nothing to correct"
    elif not good:
        result["verdict"] = "null: no combination counts as a gain"
    else:
        best = min(good, key=lambda row: row["rms_jy"])["ring_in_half_radii"]
        both = {r["estimate"]: r for r in good if r["ring_in_half_radii"] == best}
        name = "T" if "T" in both else "I"
        if len(both) == 2 and both["I"]["noise_ratio"] <= FOLLOWS:
            name = "I"
        result["chosen"] = {"ring_in_half_radii": best, "estimate": name}
        result["verdict"] = "gain"
    return result


# -- the run --------------------------------------------------------------------------


def limit_memory(gb):
    """Stop above `gb` GB of private memory (Linux; the slot's booking elsewhere)."""
    try:
        import resource
    except ImportError:
        return False
    resource.setrlimit(resource.RLIMIT_DATA, (int(gb * 1e9),) * 2)
    return True


def peak_gb():
    try:
        import resource
    except ImportError:
        return None
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024 / 1e9


def run(args, log=print):
    ms = Path(args.ms)
    field, name = lc._field_id(ms, args.field)
    lc._one_data_description(ms, field, name)
    freq, _, centre = core_model.band(ms, field)
    scans = [int(v) for v in args.scans.split(",")] if args.scans else None
    rows, sels = selection(ms, field, scans, INTERVALS)
    if len(sels) < INTERVALS:
        raise Void(f"{len(sels)} integrations, {INTERVALS} are needed")
    with core_ms.open_table(ms) as t:
        some = np.concatenate([sels[k] for k in range(0, len(sels), 50)])
        r_half = half_radius(t.getcol_rows("UVW", some), freq)
    sky = Blank() if args.image == "none" else DeepImage(args.image, centre)
    points, use, offsets = layout(sky, r_half, args.seed)
    if args.model:
        model = core_model.ModelRows(ms, args.model, field, rows,
                                     channels_out=args.channels_out)  # fmt: skip
        if not model.complete:
            raise Void("the model images do not cover every channel")
    else:
        found = lc.model_provenance(ms, field, args.model_column)
        if found["status"] == "stale":
            raise Void(f"{args.model_column}: {found['why']}")
        model = args.model_column
    if args.check:
        block = model.size if args.model else 0
        return {
            "verdict": "check only: no visibility was read",
            "half_radius_arcsec": r_half / lc.ARCSEC,
            "positions": len(points),
            "predict_blocks": args.model and math.ceil(len(rows) / block),
            "predict_gb": args.model and model.native.buffer_bytes(block) / 1e9,
        }, None
    f, controls, beams, valid = curves(
        ms,
        field,
        points,
        offsets,
        model=model,
        scans=scans,
        column=args.column,
        log=log,
    )
    if (~valid).mean() > MISSING:
        raise Void(f"{(~valid).sum()} of {len(valid)} integrations hold no data")
    f, controls, beams = f[valid], controls[valid], beams[valid]
    only = (args.ring, args.estimate) if args.ring else None
    result = {
        "ms": ms.as_posix(),
        "field": name,
        "scans": scans,
        "seed": args.seed,
        "image": args.image,
        "image_sigma_jy": sky.sigma and float(sky.sigma),
        "model": args.model or args.model_column,
        "half_radius_arcsec": r_half / lc.ARCSEC,
        "integrations_without_data": int((~valid).sum()),
        **judge(f, controls, beams, use, only),
    }
    return result, {"f": f, "controls": controls, "beams": beams, "use": use,
                    "points": points, "offsets": offsets}  # fmt: skip


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("ms")
    p.add_argument("--image", required=True, help="the final deep image, or none")
    model = p.add_mutually_exclusive_group(required=True)
    model.add_argument("--model", help="the final image's gemclean -name")
    model.add_argument("--model-column")
    p.add_argument("--channels-out", type=int, default=1, help="of the final image")
    p.add_argument("--column", default="CORRECTED_DATA")
    p.add_argument("--field", default="0")
    p.add_argument("--scans", help="SCAN_NUMBER values, comma-separated")
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--ring", type=float, choices=RINGS)
    p.add_argument("--estimate", choices=ESTIMATES)
    p.add_argument("--check", action="store_true",
                   help="check the inputs and the memory without reading any data")  # fmt: skip
    p.add_argument("--memory-gb", type=float, default=8.0)
    p.add_argument("--out", required=True)
    args = p.parse_args(argv)
    if bool(args.ring) != bool(args.estimate):
        p.error("--ring and --estimate go together")
    out, ms = Path(args.out).resolve(), Path(args.ms).resolve()
    if out == ms or ms in out.parents:
        p.error("--out must be outside the MS")
    out.mkdir(parents=True)
    limited = limit_memory(args.memory_gb)
    started = time.perf_counter()
    arrays = None
    try:
        result, arrays = run(
            args, log=lambda text: print(text, file=sys.stderr, flush=True)
        )
    except (Void, MemoryError) as exc:
        result = {"verdict": f"void: {exc or 'out of memory'}"}
    result.update(seconds=time.perf_counter() - started, peak_gb=peak_gb(),
                  memory_limit_gb=args.memory_gb if limited else None,
                  argv=sys.argv if argv is None else list(argv))  # fmt: skip
    if arrays is not None:
        np.savez_compressed(out / "curves.npz", **arrays)
    (out / "result.json").write_text(
        json.dumps(result, indent=1) + "\n", encoding="utf-8"
    )
    print(json.dumps({k: result.get(k) for k in ("verdict", "chosen")}))
    if args.check:
        print(json.dumps(result))
    return 2 if result["verdict"].startswith("void") else 0


if __name__ == "__main__":
    sys.exit(main())
