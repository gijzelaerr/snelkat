# SPDX-License-Identifier: MIT
"""What is the scatter of a light curve made of? (research/lightcurve-floor-229.md)

    python floor.py nash MS --field F --model PREFIX [--channels-out M] --out DIR
    python floor.py oracle MS IMAGE.fits:K ... --field F --out DIR
    python floor.py score --nash DIR --oracle DIR --out DIR

`nash`: arms R0, U5 and U15 in one pass over the MS, which is only read.
`oracle`: three snapshots of its corrected data against WSClean's of the same
integrations. `score` applies the frozen rule (section 4). Each command writes
result.json; the Stokes I snapshots stay in DIR/<arm>.npy."""

import argparse
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
from snel import core_model, core_ms
from snel import lightcurve as lc

LIGHT = 299_792_458.0
SIZE, SCALE = 1024, 4.0
CUTS = {"R0": 0.0, "U5": 500.0, "U15": 1500.0}  # wavelengths
INTEGRATIONS = 450
LEVELS = (5.0, 7.0)
MOSTLY_NOISE, ACCOUNTS, CONTRIBUTES = 0.5, 0.5, 0.8
SIGMA_GAIN = 0.90
ABOVE, BELOW = 1.05, 0.85
ORACLE = 1e-5
ENOUGH = 0.9  # of the integrations, and of the samples (section 4)
STEP = 4  # the noise is read at every fourth pixel in x and y


class Void(RuntimeError):
    """The run decides nothing (section 4)."""


# -- one integration ----------------------------------------------------------------


def keep_long(uvw, freq, weight, cut):
    """`weight` without the samples shorter than `cut` wavelengths."""
    if cut <= 0:
        return weight
    length = np.hypot(uvw[:, 0], uvw[:, 1])[:, None] * (np.asarray(freq) / LIGHT)
    return np.where(length < cut, np.float32(0), weight)


def channel_noise(vis, weight):
    """(vis, weight, factor): the second difference v[c-1] - 2 v[c] + v[c+1] of
    separate groups of three channels, in which a sky cancels to second order.
    The rms of its image times `factor` is the noise of the image of `vis`,
    for noise that is independent and equal between samples."""
    groups = vis.shape[1] // 3
    v = vis[:, : 3 * groups].reshape(len(vis), groups, 3)
    w = weight[:, : 3 * groups].reshape(len(vis), groups, 3).min(axis=2)
    out, use = np.zeros_like(vis), np.zeros_like(weight)
    out[:, 1 : 3 * groups : 3] = v[..., 0] - 2 * v[..., 1] + v[..., 2]
    use[:, 1 : 3 * groups : 3] = w
    total = float(weight.sum(dtype=np.float64))
    left = float(use.sum(dtype=np.float64))
    return out, use, math.sqrt(left / (6 * total)) if total > 0 else math.nan


def image(uvw, freq, vis, weight):
    return lc.snapshot(uvw, freq, vis, weight, SIZE, SCALE)


def count(picture, sigma):
    """{level: [positive, negative]} local maxima, as `--candidates` finds them."""
    return {
        f"{level:g}": [len(lc.local_peaks(s * picture, level * sigma)) for s in (1, -1)]
        for level in LEVELS
    }


def add(total, part):
    for level, pair in part.items():
        old = total.setdefault(level, [0, 0])
        old[0] += pair[0]
        old[1] += pair[1]


def spread(weight):
    """The noise of a weighted mean of samples with unit noise."""
    total = float(weight.sum(dtype=np.float64))
    squares = float(np.square(weight, dtype=np.float64).sum())
    return math.sqrt(squares) / total if total > 0 else math.nan


def scatter(series):
    """The robust rms over the first axis."""
    middle = np.median(series, axis=0)
    return 1.4826 * np.median(np.abs(series - middle), axis=0)


class Arm:
    """The snapshots of one residual, and what section 3 reads from them."""

    def __init__(self, name, out, intervals, cut=0.0):
        self.name, self.cut, self.path = name, cut, Path(out) / f"{name}.npy"
        self.cube = np.lib.format.open_memmap(
            self.path, mode="w+", dtype=np.float32, shape=(intervals, SIZE, SIZE)
        )
        self.sigma = []
        few = len(range(0, SIZE, STEP))
        # noise images over time, NaN where an integration has none
        self.channel, self.stokes_v = (
            np.full((intervals, few, few), np.nan, np.float32) for _ in "cv"
        )
        self.found, self.null_c, self.null_v = {}, {}, {}
        self.before = None  # (time, V image, its expected noise)
        self.kept = self.usual = 0.0  # the weight after and before `matched`

    def retain(self, uvw, freq, usual, kept):
        """Adds one integration's Stokes I weights before and after `matched`,
        those that this arm's uv cut keeps."""
        for name, weight in (("usual", usual), ("kept", kept)):
            total = keep_long(uvw, freq, weight, self.cut).sum(dtype=np.float64)
            setattr(self, name, getattr(self, name) + float(total))

    def add(self, k, when, uvw, freq, vis_i, w_i, vis_v, w_v, gap=math.inf):
        w = keep_long(uvw, freq, w_i, self.cut)
        picture = image(uvw, freq, vis_i, w)
        self.cube[k] = picture
        sigma = lc.robust_sigma(picture)
        self.sigma.append(sigma)
        if not math.isfinite(sigma):  # an integration without data
            self.before = None
            return
        add(self.found, count(picture, sigma))
        second, use, factor = channel_noise(vis_i, w)
        null = image(uvw, freq, second, use) * factor
        self.channel[k] = null[::STEP, ::STEP]
        add(self.null_c, count(null, lc.robust_sigma(null)))
        w_v = keep_long(uvw, freq, w_v, self.cut)
        now, size = image(uvw, freq, vis_v, w_v), spread(w_v)
        if self.before is not None and when - self.before[0] <= gap:
            # the noise that this integration's own Stokes I samples give
            _, other, its = self.before
            null = (now - other) * spread(w) / math.hypot(size, its)
            if np.isfinite(null).all():
                self.stokes_v[k] = null[::STEP, ::STEP]
                add(self.null_v, count(null, lc.robust_sigma(null)))
        self.before = when, now, size

    def over_time(self, good, band=64):
        """Each pixel's robust rms over the integrations: what a light curve
        there scatters by. A source that stays the same adds nothing."""
        out = np.empty((SIZE, SIZE))
        for lo in range(0, SIZE, band):
            out[lo : lo + band] = scatter(
                np.asarray(self.cube[:, lo : lo + band])[good]
            )
        return out

    def noise(self, null, good):
        """The scatter over time of the noise images `null` of the integrations
        in `good`, or None if fewer than 90 % of all integrations have one."""
        there = good[np.isfinite(null[good]).all(axis=(1, 2))]
        if len(there) < ENOUGH * len(null):
            return None
        return float(np.median(scatter(null[there])))

    def result(self):
        self.cube.flush()
        good = np.flatnonzero(np.isfinite(self.sigma))
        if len(good) < ENOUGH * len(self.sigma):
            raise Void(f"{self.name}: {len(good)} of {len(self.sigma)} hold data")
        over_time = self.over_time(good)
        mean = np.zeros((SIZE, SIZE))
        for k in good:
            mean += self.cube[k]
        mean /= len(good)
        top, bottom, previous = 0.0, 0.0, None
        for k in good:
            rest = self.cube[k] - mean
            bottom += float(np.square(rest).sum())
            if previous is not None:
                top += float((rest * previous).sum())
            previous = rest
        sigma = float(np.median(over_time))
        spatial = float(np.median(np.array(self.sigma)[good]))
        noise = self.noise(self.stokes_v, good)
        return {
            "sigma_jy": sigma,
            "noise_jy": noise,
            "noise_channels_jy": self.noise(self.channel, good),
            "excess_jy": None
            if noise is None
            else math.sqrt(max(sigma**2 - noise**2, 0.0)),
            "sigma_across_the_image_jy": spatial,
            "neighbour_correlation": top / bottom,
            "integrations": len(good),
            "candidates": self.found,
            "candidates_null_channels": self.null_c,
            "candidates_null_stokes_v": self.null_v,
            "uv_cut_wavelengths": self.cut,
            "matched_share": self.kept / self.usual if self.usual else math.nan,
        }


def matched(data, flag):
    """`flag`, with a sample's four correlations flagged if any one of them
    cannot be used: Stokes I and V are then made of the same samples."""
    bad = np.asarray(flag, bool) | ~np.isfinite(data)
    return np.broadcast_to(bad.any(axis=-1, keepdims=True), bad.shape)


def stokes(data, flag, flag_row, uvw, polarization="I"):
    """(uvw, vis, weight) with unit weights, as `snel lightcurve` forms them."""
    return lc._residual_from_arrays(
        data, None, None, flag, flag_row, uvw, data.shape[1], polarization
    )


# -- nash: R0, U5, U15 --------------------------------------------------------------


def integrations(ms, field, limit=INTEGRATIONS):
    """(the field's rows, sorted rows per integration, times)."""
    rows = np.sort(core_model.selected_rows(ms, field))
    with core_ms.open_table(ms) as t:
        times = t.getcol_rows("TIME", rows)
    order = np.argsort(times, kind="stable")
    cut = np.flatnonzero(np.diff(times[order])) + 1
    parts = np.split(rows[order], cut)[:limit]
    when = np.array([p[0] for p in np.split(times[order], cut)])[:limit]
    return rows, [np.sort(p) for p in parts], when


def nash(args, log=print):
    ms, out = Path(args.ms), Path(args.out)
    field, name = lc._field_id(ms, args.field)
    lc._one_data_description(ms, field, name)
    freq, corr, _ = core_model.band(ms, field)
    if list(corr) != lc.LINEAR:
        raise Void(f"four linear correlations are needed, not {list(corr)}")
    rows, sels, when = integrations(ms, field, args.integrations)
    if len(sels) < args.integrations:
        raise Void(f"{len(sels)} integrations, {args.integrations} are needed")
    if args.model:
        model = core_model.ModelRows(ms, args.model, field, rows,
                                     channels_out=args.channels_out)  # fmt: skip
        if not model.complete:
            raise Void("the model images do not cover every channel")
    gap = 1.5 * float(np.median(np.diff(when)))
    arms = [Arm(arm, out, len(sels), cut) for arm, cut in CUTS.items()]
    with core_ms.open_table(ms) as t:
        for k, sel in enumerate(sels):
            data = t.getcol_rows(args.column, sel)
            data = data - (
                model(np.searchsorted(rows, sel))
                if args.model
                else t.getcol_rows(args.model_column, sel)
            )
            flag, flag_row = t.getcol_rows("FLAG", sel), t.getcol_rows("FLAG_ROW", sel)
            uvw = t.getcol_rows("UVW", sel)
            usual = stokes(data, flag, flag_row, uvw)[2]
            flag = matched(data, flag)
            uvw, vis, w = stokes(data, flag, flag_row, uvw)
            _, vis_v, w_v = stokes(data, flag, flag_row, uvw, "V")
            for arm in arms:
                arm.retain(uvw, freq, usual, w)
                arm.add(k, when[k], uvw, freq, vis, w, vis_v, w_v, gap)
            if k % 25 == 0:
                log(f"integration {k + 1}/{len(sels)}")
    return {"ms": ms.as_posix(), "field": name, "model": args.model or args.model_column,
            "arms": {arm.name: arm.result() for arm in arms}}  # fmt: skip


# -- WSClean's snapshots ---------------------------------------------------------------


def inside_grid(uvw, freq, weight):
    """WSClean drops samples beyond its grid (ts-p1.md 9.1): drop them here too."""
    limit = 1 / (2 * SCALE * lc.ARCSEC)
    wave = np.asarray(freq) / LIGHT
    beyond = (np.abs(uvw[:, 0])[:, None] * wave >= limit) | (
        np.abs(uvw[:, 1])[:, None] * wave >= limit
    )
    return np.where(beyond, np.float32(0), weight)


def oracle(args):
    """Three snapshots of the *corrected data*, with the MS weights, against
    WSClean's: its largest difference over its peak. The MS is only read, so
    the model subtraction is not part of this check."""
    from astropy.io import fits

    field, name = lc._field_id(args.ms, args.field)
    freq, _, _ = core_model.band(args.ms, field)
    _, sels, _ = integrations(args.ms, field)
    worst = {}
    with core_ms.open_table(args.ms) as t:
        weights = next(c for c in ("WEIGHT_SPECTRUM", "WEIGHT") if c in t.colnames())
        for item in args.images:
            path, k = item.rsplit(":", 1)
            uvw, vis, w = lc._residual(
                t, sels[int(k)], args.column, None, weights, len(freq)
            )
            mine = image(uvw, freq, vis, inside_grid(uvw, freq, w))
            theirs = np.asarray(fits.getdata(path), np.float64).squeeze()
            worst[k] = float(np.abs(mine - theirs).max() / np.abs(theirs).max())
    if len(worst) < 3:
        raise Void("three snapshots are needed")
    return {"field": name, "difference_over_peak": worst,
            "passes": all(v <= ORACLE for v in worst.values())}  # fmt: skip


# -- the rule ----------------------------------------------------------------------------


def share(ratio):
    if ratio <= ACCOUNTS:
        return "accounts for the floor"
    return "contributes" if ratio <= CONTRIBUTES else "null"


NEEDED = ("sigma_jy", "noise_jy", "noise_channels_jy", "excess_jy", "matched_share")


def judge(arms, oracle):
    """Section 4. `arms`: {name: Arm.result()}. A figure that
    is missing in any arm leaves the question undecided."""
    void = [] if oracle["passes"] else ["the snapshots are not WSClean's"]
    missing = []
    for name, a in arms.items():
        lost = [k for k in NEEDED if a[k] is None or not math.isfinite(a[k])]
        missing += [f"{name}: no {k}" for k in lost]
        if lost:
            continue
        if a["matched_share"] < ENOUGH:
            missing.append(f"{name}: the noise needs samples that the curve has not")
        if a["noise_jy"] > ABOVE * a["sigma_jy"]:
            void.append(f"{name}: the noise is above the scatter")
        if a["noise_channels_jy"] < BELOW * a["noise_jy"]:
            void.append(f"{name}: Stokes V holds more than noise")
    base = arms["R0"]
    out = {"void": void, "missing": missing, "arms": {}, "verdict": "void"}
    if missing:
        return {**out, "verdict": "void" if void else "undecided"}
    for name in ("U5", "U15"):
        a = arms[name]
        if base["excess_jy"] == 0:
            continue
        ratio = a["excess_jy"] / base["excess_jy"]
        row = {"excess_ratio": ratio, "reading": share(ratio),
               "sigma_ratio": a["sigma_jy"] / base["sigma_jy"]}  # fmt: skip
        row["advise"] = row["reading"] != "null" and row["sigma_ratio"] <= SIGMA_GAIN
        out["arms"][name] = row
    if void:
        return out
    if base["excess_jy"] <= MOSTLY_NOISE * base["noise_jy"]:
        return {**out, "verdict": "the floor is mostly noise"}
    named = [
        f"{n} {row['reading']}"
        for n, row in out["arms"].items()
        if row["reading"] != "null"
    ]
    out["verdict"] = "; ".join(named) or "null for the uv cuts; the cause stays open"
    return out


def score(args):
    def read(folder):
        return json.loads((Path(folder) / "result.json").read_text())

    return judge(read(args.nash)["arms"], read(args.oracle))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="command", required=True)
    q = sub.add_parser("nash")
    q.add_argument("ms")
    q.add_argument("--field", default="0")
    model = q.add_mutually_exclusive_group(required=True)
    model.add_argument("--model", help="the final image's gemclean -name")
    model.add_argument("--model-column")
    q.add_argument("--channels-out", type=int, default=1, help="of the final image")
    q.add_argument("--column", default="CORRECTED_DATA")
    q.add_argument("--integrations", type=int, default=INTEGRATIONS)
    q.add_argument("--out", required=True)
    q = sub.add_parser("oracle")
    q.add_argument("ms")
    q.add_argument("images", nargs="+", metavar="FITS:INTEGRATION")
    q.add_argument("--field", default="0")
    q.add_argument("--column", default="CORRECTED_DATA")
    q.add_argument("--out", required=True)
    q = sub.add_parser("score")
    q.add_argument("--nash", required=True)
    q.add_argument("--oracle", required=True)
    q.add_argument("--out", required=True)
    args = p.parse_args(argv)
    out = Path(args.out).resolve()
    if getattr(args, "ms", None) and Path(args.ms).resolve() in (out, *out.parents):
        p.error("--out must be outside the input")
    out.mkdir(parents=True)
    run = {"nash": nash, "oracle": oracle, "score": score}[args.command]
    started = time.perf_counter()
    try:
        result = run(args)
    except Void as exc:
        result = {"void": [str(exc)], "verdict": "void"}
    result["seconds"] = time.perf_counter() - started
    text = json.dumps(result, indent=1)
    (out / "result.json").write_text(text + "\n", encoding="utf-8")
    print(text)
    return 2 if result.get("verdict") == "void" else 0


if __name__ == "__main__":
    sys.exit(main())
