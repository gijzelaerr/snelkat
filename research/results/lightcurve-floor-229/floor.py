# SPDX-License-Identifier: MIT
"""What is the scatter of a light curve made of? (research/lightcurve-floor-229.md)

    python floor.py nash MS --field F --model PREFIX [--channels-out M] --out DIR
    python floor.py dd DD16_ROOT --out DIR [--pulses]
    python floor.py oracle-write DD16_ROOT COPY.ms
    python floor.py oracle-read DD16_ROOT --out DIR IMAGE.fits:K ...
    python floor.py score --nash DIR [--dd DIR --pulses DIR --oracle DIR] --out DIR

`nash`: arms R0, U5 and U15 in one pass over the MS, which is only read. `dd`:
arms DI and DD from DD16's stored gains (tools/oracles/dd16/dd16.py's root);
with --pulses, both are solved again, without and with ten pulses in the data.
`oracle-write` puts arm DD's residual into the DATA column of a *copy* of
sub.ms, for WSClean. `score` applies the frozen rule (section 4). Each
command writes result.json; the Stokes I snapshots stay in DIR/<arm>.npy."""

import argparse
import importlib.util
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
SIGMA_GAIN, PULSE = 0.90, (0.95, 1.05)
ABOVE, BELOW = 1.05, 0.85
ORACLE, REPRODUCED = 1e-5, 1e-5
PULSES, PULSE_SIGMA, PULSE_SEED, PULSE_RADIUS_DEG = 10, 10.0, 229, 0.3
PULSE_CLEAR_PX = 10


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


class Arm:
    """The snapshots of one residual, and what section 3 reads from them."""

    def __init__(self, name, out, intervals, cut=0.0):
        self.name, self.cut, self.path = name, cut, Path(out) / f"{name}.npy"
        self.cube = np.lib.format.open_memmap(
            self.path, mode="w+", dtype=np.float32, shape=(intervals, SIZE, SIZE)
        )
        self.sigma, self.channel, self.stokes_v = [], [], []
        self.found, self.null_c, self.null_v = {}, {}, {}
        self.before = None  # (time, V image)

    def add(self, k, when, uvw, freq, vis_i, w_i, vis_v=None, w_v=None, gap=math.inf):
        w = keep_long(uvw, freq, w_i, self.cut)
        picture = image(uvw, freq, vis_i, w)
        self.cube[k] = picture
        sigma = lc.robust_sigma(picture)
        self.sigma.append(sigma)
        if not math.isfinite(sigma):  # an integration without data
            self.channel.append(math.nan)
            self.before = None
            return
        add(self.found, count(picture, sigma))
        second, use, factor = channel_noise(vis_i, w)
        null = image(uvw, freq, second, use) * factor
        self.channel.append(lc.robust_sigma(null))
        add(self.null_c, count(null, self.channel[-1]))
        if vis_v is None:
            return
        now = image(uvw, freq, vis_v, keep_long(uvw, freq, w_v, self.cut))
        if self.before is not None and when - self.before[0] <= gap:
            null = (now - self.before[1]) / math.sqrt(2)
            self.stokes_v.append(lc.robust_sigma(null))
            add(self.null_v, count(null, self.stokes_v[-1]))
        self.before = when, now

    def result(self):
        self.cube.flush()
        good = np.flatnonzero(np.isfinite(self.sigma))
        if len(good) < 0.9 * len(self.sigma):
            raise Void(f"{self.name}: {len(good)} of {len(self.sigma)} hold data")
        mean = np.zeros((SIZE, SIZE))
        for k in good:
            mean += self.cube[k]
        mean /= len(good)
        steady, top, bottom = [], 0.0, 0.0
        previous = None
        for k in good:
            rest = self.cube[k] - mean
            steady.append(lc.robust_sigma(rest))
            bottom += float(np.square(rest).sum())
            if previous is not None:
                top += float((rest * previous).sum())
            previous = rest
        sigma = float(np.median(np.array(self.sigma)[good]))
        channel = float(np.nanmedian(self.channel))
        by_v = float(np.median(self.stokes_v)) if self.stokes_v else None
        noise = channel if by_v is None else by_v
        return {
            "sigma_jy": sigma,
            "noise_jy": noise,
            "noise_from": "channels" if by_v is None else "stokes V",
            "noise_channels_jy": channel,
            "noise_stokes_v_jy": by_v,
            "excess_jy": math.sqrt(max(sigma**2 - noise**2, 0.0)),
            "sigma_without_the_mean_jy": float(np.median(steady)),
            "neighbour_correlation": top / bottom,
            "integrations": len(good),
            "candidates": self.found,
            "candidates_null_channels": self.null_c,
            "candidates_null_stokes_v": self.null_v or None,
            "uv_cut_wavelengths": self.cut,
        }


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
            uvw, vis, w = stokes(data, flag, flag_row, t.getcol_rows("UVW", sel))
            _, vis_v, w_v = stokes(data, flag, flag_row, uvw, "V")
            for arm in arms:
                arm.add(k, when[k], uvw, freq, vis, w, vis_v, w_v, gap)
            if k % 25 == 0:
                log(f"integration {k + 1}/{len(sels)}")
    return {"ms": ms.as_posix(), "field": name, "model": args.model or args.model_column,
            "arms": {arm.name: arm.result() for arm in arms}}  # fmt: skip


# -- glacier: DI and DD -------------------------------------------------------------


def subtract(data, models, gains, block, a1, a2):
    """data - sum over directions of G_p M G_q^H (XX and YY), as DD16 forms it."""
    out = np.array(data, np.complex64)
    for f in range(models.shape[2]):
        gp, gq = gains[block, 0, a1, f], gains[block, 0, a2, f]
        for hand, corr in ((0, 0), (1, 3)):
            out[..., corr] -= (
                gp[:, None, hand] * models[:, :, f, corr] * np.conj(gq[:, None, hand])
            )
    return out


def load_dd16():
    path = Path(__file__).resolve().parents[3] / "tools" / "oracles" / "dd16"
    spec = importlib.util.spec_from_file_location("dd16", path / "dd16.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Field16:
    """DD16's data, flags, M12 model and stored solutions; only read."""

    def __init__(self, root):
        self.dd16, self.root = load_dd16(), Path(root)
        _, self.ctx, _, _ = self.dd16.contexts(self.root)
        self.model = np.load(self.dd16.model_path(self.root, "M12"))
        four = self.dd16.dd4.facet_models(self.ctx, self.model)
        self.models = {"DI": four.sum(axis=2, keepdims=True), "DD": four}
        self.c = self.ctx["c"]

    def stored(self, arm):
        """The gains DD16 imaged with, once they give its residual image back."""
        folder = self.root / "points" / "M12" / {"DI": "DI", "DD": "R"}[arm]
        with np.load(folder / "gains.npz") as saved:
            gains = saved["clipped"]
        ctx = self.ctx
        if arm == "DI":
            ctx = dict(ctx, ndir=1, idx=np.zeros_like(ctx["idx"]))
        again = self.dd16.dd10.residual_image(
            ctx, self.models[arm], gains, self.c["w_I"]
        )
        want = np.load(folder / "residual.npy")
        error = float(np.abs(again - want).max() / np.abs(want).max())
        if not error <= REPRODUCED:
            raise Void(
                f"{arm}: DD16's residual image is reproduced to {error:.1e} only"
            )
        return gains, error

    def solved(self, arm, data):
        """The gains for `data`, solved and clipped as DD16 does."""
        from snel import dd_facets

        ctx = dict(self.ctx, c=dict(self.c, DATA=data))
        sol = self.dd16.dd11.solve_cycle(ctx, self.models[arm], "gs", second=False)[
            "sol"
        ]
        return dd_facets.pinned_image_gains(
            np.asarray(sol.gains), np.asarray(sol.flags), 99
        )[0]

    def residual(self, arm, gains, data=None):
        c = self.c
        return subtract(c["DATA"] if data is None else data, self.models[arm], gains,
                        self.ctx["block"], c["ANTENNA1"], c["ANTENNA2"])  # fmt: skip

    def times(self):
        """[(time, rows)] per integration."""
        order = np.argsort(self.c["TIME"], kind="stable")
        times = self.c["TIME"][order]
        parts = np.split(order, np.flatnonzero(np.diff(times)) + 1)
        return [(float(self.c["TIME"][p[0]]), np.sort(p)) for p in parts]

    def pick(self, residual, rows):
        c = self.c
        return stokes(residual[rows], c["FLAG"][rows].astype(bool),
                      c["FLAG_ROW"][rows].astype(bool), c["UVW"][rows])  # fmt: skip


def dd(args, log=print):
    field, out = Field16(args.root), Path(args.out)
    spans, freq = field.times(), field.c["freq"]
    result = {"root": str(args.root), "arms": {}, "reproduced": {}}
    gains = {}
    for name in ("DI", "DD"):
        gains[name], result["reproduced"][name] = field.stored(name)
    if args.pulses:
        return {**result, "pulses": pulses(field, gains, spans, log)}
    for name in ("DI", "DD"):
        residual = field.residual(name, gains[name])
        arm = Arm(name, out, len(spans))
        for k, (when, rows) in enumerate(spans):
            uvw, vis, w = field.pick(residual, rows)
            arm.add(k, when, uvw, freq, vis, w)
            if k % 50 == 0:
                log(f"{name} {k + 1}/{len(spans)}")
        result["arms"][name] = arm.result()
    return result


def pulse_layout(model, delta, intervals, seed=PULSE_SEED):
    """[(interval, l, m)] at places without model flux within PULSE_CLEAR_PX."""
    rng = np.random.default_rng(seed)
    ny, nx = model.shape
    when = np.sort(rng.choice(intervals, PULSES, replace=False))
    places = []
    for _ in range(10_000):
        r = math.radians(PULSE_RADIUS_DEG) * math.sqrt(rng.uniform())
        angle = rng.uniform(0, 2 * math.pi)
        x = round(nx / 2 - r * math.sin(angle) / delta)
        y = round(ny / 2 + r * math.cos(angle) / delta)
        d = PULSE_CLEAR_PX
        if model[max(y - d, 0) : y + d + 1, max(x - d, 0) : x + d + 1].any():
            continue
        places.append((-(x - nx / 2) * delta, (y - ny / 2) * delta))
        if len(places) == PULSES:
            return [(int(k), *p) for k, p in zip(when, places, strict=True)]
    raise Void("no empty places for the pulses")


def point(uvw, freq, el, em):
    """The visibilities of 1 Jy at (l, m); `lc.dft` there gives 1 back."""
    n1 = math.sqrt(1 - el * el - em * em) - 1
    path = uvw[:, 0] * el + uvw[:, 1] * em + uvw[:, 2] * n1
    return np.exp(2j * np.pi / LIGHT * path[:, None] * np.asarray(freq))


def pulses(field, gains, spans, log):
    """Flux recovered over flux put in, per pulse and arm (section 3)."""
    freq = field.c["freq"]
    residual = field.residual("DI", gains["DI"])
    some = [
        lc.robust_sigma(image(*_order(field.pick(residual, rows), freq)))
        for _, rows in spans[:: max(len(spans) // 10, 1)]
    ]
    flux = PULSE_SIGMA * float(np.median(some))
    layout = pulse_layout(field.model, field.dd16.dd4.DELTA, len(spans))
    data = field.c["DATA"].copy()
    for k, el, em in layout:
        rows = spans[k][1]
        wave = flux * point(field.c["UVW"][rows], freq, el, em)
        data[rows, :, 0] += wave
        data[rows, :, 3] += wave
    out = {"flux_jy": flux, "layout": layout}
    for name in ("DI", "DD"):
        log(f"{name}: solving with and without the pulses")
        with_them = field.residual(name, field.solved(name, data), data)
        without = field.residual(name, field.solved(name, field.c["DATA"]))
        got = []
        for k, el, em in layout:
            pair = []
            for cells in (with_them, without):
                uvw, vis, w = field.pick(cells, spans[k][1])
                pair.append(
                    float(lc.dft(uvw, freq, vis, w, np.array([[el, em]]))[0][0])
                )
            got.append((pair[0] - pair[1]) / flux)
        out[name] = got
    out["dd_over_di"] = float(np.median(np.array(out["DD"]) / np.array(out["DI"])))
    return out


def _order(picked, freq):
    uvw, vis, w = picked
    return uvw, freq, vis, w


# -- WSClean's snapshots of arm DD ----------------------------------------------------


def inside_grid(uvw, freq, weight):
    """WSClean drops samples beyond its grid (ts-p1.md 9.1): drop them here too."""
    limit = 1 / (2 * SCALE * lc.ARCSEC)
    wave = np.asarray(freq) / LIGHT
    beyond = (np.abs(uvw[:, 0])[:, None] * wave >= limit) | (
        np.abs(uvw[:, 1])[:, None] * wave >= limit
    )
    return np.where(beyond, np.float32(0), weight)


def oracle_write(args):
    field = Field16(args.root)
    copy = Path(args.copy).resolve()
    if copy == Path(field.ctx["st"]["subms"]).resolve():
        raise SystemExit("this is DD16's own MS: give a copy")
    residual = field.residual("DD", field.stored("DD")[0])
    c = field.c
    flag = c["FLAG"].astype(bool) | c["FLAG_ROW"].astype(bool)[:, None, None]
    with core_ms.open_table(copy, readonly=False) as t:
        if not np.array_equal(t.getcol("TIME"), c["TIME"]):
            raise SystemExit("the copy's rows are not those of sub.ms")
        t.putcol("DATA", residual[..., [0, 3]])
        t.putcol("FLAG", flag[..., [0, 3]])
        t.putcol("WEIGHT_SPECTRUM", np.ones(residual.shape[:2] + (2,), np.float32))
    return {"copy": str(copy), "integrations": len(field.times())}


def oracle_read(args):
    """The largest difference from WSClean's snapshots, over their peak."""
    from astropy.io import fits

    field = Field16(args.root)
    residual = field.residual("DD", field.stored("DD")[0])
    spans, freq, worst = field.times(), field.c["freq"], {}
    for item in args.images:
        path, k = item.rsplit(":", 1)
        uvw, vis, w = field.pick(residual, spans[int(k)][1])
        mine = image(uvw, freq, vis, inside_grid(uvw, freq, w))
        theirs = np.asarray(fits.getdata(path), np.float64).squeeze()
        worst[k] = float(np.abs(mine - theirs).max() / np.abs(theirs).max())
    if len(worst) < 3:
        raise Void("three snapshots are needed")
    return {"difference_over_peak": worst, "passes": max(worst.values()) <= ORACLE}


# -- the rule ----------------------------------------------------------------------------


def share(ratio):
    if ratio <= ACCOUNTS:
        return "accounts for the floor"
    return "contributes" if ratio <= CONTRIBUTES else "null"


def judge(arms, pulse=None, oracle=None):
    """Section 4. `arms`: {name: Arm.result()}; DI and DD may be missing."""
    void = []
    for name, a in arms.items():
        if a["noise_jy"] > ABOVE * a["sigma_jy"]:
            void.append(f"{name}: the noise is above the scatter")
    base = arms["R0"]
    if base["noise_channels_jy"] < BELOW * base["noise_stokes_v_jy"]:
        void.append("R0: Stokes V holds more than noise")
    out = {"void": void, "arms": {}, "verdict": None}
    pairs = [("U5", "R0"), ("U15", "R0")]
    if "DD" in arms:
        if not (oracle and oracle["passes"]):
            void.append("DD: the snapshots were not confirmed by WSClean")
        pairs.append(("DD", "DI"))
    for name, against in pairs:
        a, b = arms[name], arms[against]
        if b["excess_jy"] == 0:
            continue
        ratio = a["excess_jy"] / b["excess_jy"]
        row = {"excess_ratio": ratio, "reading": share(ratio),
               "sigma_ratio": a["sigma_jy"] / b["sigma_jy"]}  # fmt: skip
        helps = row["reading"] != "null"
        if name == "DD":
            kept = pulse and PULSE[0] <= pulse["dd_over_di"] <= PULSE[1]
            row["pulses"] = pulse and pulse["dd_over_di"]
            row["advise"] = bool(helps and kept)
        else:
            row["advise"] = bool(helps and row["sigma_ratio"] <= SIGMA_GAIN)
        out["arms"][name] = row
    if void:
        out["verdict"] = "void"
    elif base["excess_jy"] <= MOSTLY_NOISE * base["noise_jy"]:
        out["verdict"] = "the floor is mostly noise"
    elif all(row["reading"] == "null" for row in out["arms"].values()):
        out["verdict"] = "null: cause unknown"
    else:
        out["verdict"] = "; ".join(
            f"{n} {r['reading']}"
            for n, r in out["arms"].items()
            if r["reading"] != "null"
        )
    return out


def score(args):
    def read(folder):
        return json.loads((Path(folder) / "result.json").read_text())

    arms, pulse, oracle = read(args.nash)["arms"], None, None
    if args.dd:
        arms.update(read(args.dd)["arms"])
        pulse = read(args.pulses)["pulses"] if args.pulses else None
        oracle = read(args.oracle) if args.oracle else None
    return judge(arms, pulse, oracle)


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
    q = sub.add_parser("dd")
    q.add_argument("root")
    q.add_argument("--pulses", action="store_true")
    q.add_argument("--out", required=True)
    q = sub.add_parser("oracle-write")
    q.add_argument("root")
    q.add_argument("copy")
    q = sub.add_parser("oracle-read")
    q.add_argument("root")
    q.add_argument("images", nargs="+", metavar="FITS:INTEGRATION")
    q.add_argument("--out", required=True)
    q = sub.add_parser("score")
    q.add_argument("--nash", required=True)
    for name in ("--dd", "--pulses", "--oracle"):
        q.add_argument(name)
    q.add_argument("--out", required=True)
    args = p.parse_args(argv)
    if getattr(args, "out", None):
        out = Path(args.out).resolve()
        for source in (getattr(args, "ms", None), getattr(args, "root", None)):
            if source and Path(source).resolve() in (out, *out.parents):
                p.error("--out must be outside the input")
        out.mkdir(parents=True)
    run = {"nash": nash, "dd": dd, "oracle-write": oracle_write,
           "oracle-read": oracle_read, "score": score}[args.command]  # fmt: skip
    started = time.perf_counter()
    try:
        result = run(args)
    except Void as exc:
        result = {"void": [str(exc)], "verdict": "void"}
    result["seconds"] = time.perf_counter() - started
    text = json.dumps(result, indent=1)
    if getattr(args, "out", None):
        (Path(args.out) / "result.json").write_text(text + "\n", encoding="utf-8")
    print(text)
    return 2 if result.get("verdict") == "void" else 0


if __name__ == "__main__":
    sys.exit(main())
