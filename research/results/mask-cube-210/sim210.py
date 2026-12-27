# SPDX-License-Identifier: MIT
"""Issue #210 (research/mask-cube-210.md): a mask cube in GeMClean against
WSClean 3.7 on a simulated line MS.

    python sim210.py make SKY RUN            # SKY 1 or 2: MS, masks, truth
    python sim210.py image SKY RUN WSCLEAN   # every run of section 3
    python sim210.py score RUN OUT.json      # section 4
    python sim210.py floor RUN WSCLEAN OUT.json  # section 5: rule 2's miss
"""

import importlib
import importlib.util
import json
import math
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import snel
from astropy.io import fits

# sim226 is an archived script from before the rename: rang is snel.
for name in ("core_cli", "gemclean", "line_regrid", "core_ms_write"):
    importlib.import_module(f"snel.{name}")
sys.modules.setdefault("rang", snel)
_path = Path(__file__).resolve().parents[1] / "gridder-doppler-226" / "sim226.py"
_spec = importlib.util.spec_from_file_location("sim226", _path)
s226 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(s226)

N, SCALE, NCHAN, WIDTH, F0 = 512, 2.0, 8, 26123.046875, 1.4204e9
STEP = SCALE * math.pi / (180 * 3600)
DECS, SEEDS = {1: -30.0, 2: -50.0}, {1: 2101, 2: 2102}
NOISE = 0.5e-3
# Jy at the profile's peak, FWHM on the sky (arcsec), centre and sigma of the
# profile (channels), covered by the mask.
SOURCES = [
    (0.20, 0.0, 1.5, 0.8, True),
    (0.10, 0.0, 4.5, 0.7, True),
    (0.40, 30.0, 3.0, 1.0, True),
    (0.05, 0.0, 3.5, 1.0, False),
]
KINDS = ("dirty", "psf", "model", "residual", "image")
COMMON = [
    "-size", N, N, "-scale", f"{SCALE}asec", "-weight", "briggs", 0,
    "-niter", 100000, "-gain", 0.1, "-mgain", 0.8, "-nmiter", 20,
    "-abs-threshold", 0.0015, "-data-column", "DATA",
    "-wgridder-accuracy", "1e-6", "-no-update-model-required", "-j", 2,
]  # fmt: skip
WS = ["-gridder", "wgridder", "-no-min-grid-resolution", "-pol", "I"]
ARMS = {"H": [], "M": ["-multiscale"]}


def profile(src, k):
    return math.exp(-0.5 * ((k - src[2]) / src[3]) ** 2)


def radius(src):
    return 6.0 if src[1] == 0 else 2 * src[1] / SCALE


def make(sky, run):
    d = Path(run) / f"sky{sky}"
    d.mkdir(parents=True)
    s226.NANT, s226.DUMP, s226.NDUMP = 64, 480.0, 61
    s226.DEC = math.radians(DECS[sky])
    uvw, a1, a2, times, xyz, ra = s226.track()
    rng = np.random.default_rng(SEEDS[sky])
    while True:  # inside the central 2/3, at least 80 pixels apart
        pos = rng.uniform(-N / 3 + 40, N / 3 - 40, (len(SOURCES), 2))
        gaps = np.linalg.norm(pos[:, None] - pos[None], axis=-1)
        if gaps[np.triu_indices(len(pos), 1)].min() >= 80:
            break
    freq = F0 + WIDTH * np.arange(NCHAN)
    vis = np.zeros((len(uvw), NCHAN), complex)
    for src, (dx, dy) in zip(SOURCES, pos, strict=True):
        l, m = -dx * STEP, dy * STEP  # FITS x grows to the west
        path = uvw @ [l, m, math.sqrt(1 - l * l - m * m) - 1]
        sig = math.radians(src[1] / 3600) / (2 * math.sqrt(2 * math.log(2)))
        for k, f in enumerate(freq):
            q2 = (uvw[:, :2] ** 2).sum(1) * (f / s226.C) ** 2
            shape = np.exp(-2 * (math.pi * sig) ** 2 * q2)
            phase = np.exp(2j * math.pi * f / s226.C * path)
            vis[:, k] += src[0] * profile(src, k) * shape * phase
    # Stokes I of two equal hands: sigma_I = s / sqrt(2 rows) per part.
    s = NOISE * math.sqrt(2 * len(uvw))
    shape = (len(uvw), NCHAN, 2)
    noise = s * (rng.standard_normal(shape) + 1j * rng.standard_normal(shape))
    s226.write_ms(
        d / "x.ms", uvw, a1, a2, times, xyz, ra, freq, WIDTH, vis[..., None] + noise
    )
    y, x = np.mgrid[:N, :N]
    mask = np.zeros((NCHAN, N, N), np.float32)
    for src, (dx, dy) in zip(SOURCES, pos, strict=True):
        disc = np.hypot(x - N / 2 - dx, y - N / 2 - dy) <= radius(src)
        for k in range(NCHAN - 1):
            if src[4] and profile(src, k) > 0.05:
                mask[k][disc] = 1
    h = fits.Header()
    for i, (t, v, p, c) in enumerate(
        [
            ("RA---SIN", math.degrees(ra), N / 2 + 1, -SCALE / 3600),
            ("DEC--SIN", DECS[sky], N / 2 + 1, SCALE / 3600),
            ("FREQ", F0, 1, WIDTH),
            ("STOKES", 1, 1, 1),
        ],
        1,
    ):
        h[f"CTYPE{i}"], h[f"CRVAL{i}"], h[f"CRPIX{i}"], h[f"CDELT{i}"] = t, v, p, c
        if i < 4:
            h[f"CUNIT{i}"] = "Hz" if i == 3 else "deg"
    fits.PrimaryHDU(mask[None], h).writeto(d / "cube.fits")
    for k in range(NCHAN):
        fits.PrimaryHDU(mask[None, k : k + 1], h).writeto(d / f"plane{k}.fits")
    fits.PrimaryHDU(np.roll(mask, 1, 0)[None], h).writeto(d / "shifted.fits")
    (d / "truth.json").write_text(json.dumps({"offsets_px": pos.tolist()}))


def image(sky, run, wsclean):
    d = Path(run) / f"sky{sky}"
    ms, gem = d / "x.ms", [sys.executable, "-m", "snel.gemclean"]
    env = os.environ | {"OPENBLAS_NUM_THREADS": "1"}

    def go(out, cmd):
        (d / out).mkdir()
        done = subprocess.run(
            list(map(str, cmd)), capture_output=True, text=True, env=env, check=False
        )
        (d / f"{out}.log").write_text(done.stdout + done.stderr)
        if done.returncode:
            raise SystemExit(f"{out}: exit {done.returncode}\n{done.stderr[-2000:]}")

    cube = ["-channels-out", NCHAN, "-fits-mask"]
    for arm, extra in ARMS.items():
        opts = [*COMMON, *extra]
        for imager, cmd in (("g", gem), ("w", [wsclean, *WS])):
            out = f"{imager}-{arm}-cube"
            go(out, [*cmd, *opts, *cube, d / "cube.fits", "-name", d / out / "i", ms])
            for k in range(NCHAN):
                out = f"{imager}-{arm}-single{k}"
                sel = ["-channel-range", k, k + 1, "-fits-mask", d / f"plane{k}.fits"]
                go(out, [*cmd, *opts, *sel, "-name", d / out / "i", ms])
        out = f"g-{arm}-shifted"
        go(out, [*gem, *opts, *cube, d / "shifted.fits", "-name", d / out / "i", ms])
        out = f"g-{arm}-line"
        line = [Path(sys.executable).parent / "snel", "line", "image", ms, "--batch", 3]
        line += ["--mask", d / "cube.fits", "--name", d / out / "i", "--", *opts]
        go(out, line)


def load(path):
    with fits.open(path) as h:
        return np.asarray(h[0].data, float).squeeze(), h[0].header, h[0].data.tobytes()


def restore(model, header):
    """The model convolved with the header's beam (periodic, by FFT)."""
    k = 2 * math.sqrt(2 * math.log(2))
    a, b = (header[c] * 3600 / SCALE / k for c in ("BMAJ", "BMIN"))
    pa = math.radians(header["BPA"])
    y, x = np.mgrid[:N, :N] - N // 2
    along, across = (
        -x * math.sin(pa) + y * math.cos(pa),
        x * math.cos(pa) + y * math.sin(pa),
    )
    beam = np.exp(-0.5 * ((along / a) ** 2 + (across / b) ** 2))
    spec = np.fft.rfft2(model) * np.fft.rfft2(np.fft.ifftshift(beam))
    return np.fft.irfft2(spec, s=(N, N))


def score_sky(d, arm):
    truth = json.loads((d / "truth.json").read_text())["offsets_px"]
    masks = load(d / "cube.fits")[0] != 0
    y, x = np.mgrid[:N, :N]
    lo, hi = N // 6, N - N // 6
    inner = (slice(lo, hi), slice(lo, hi))
    rows = []
    for k in range(NCHAN):
        paths = {
            "g": d / f"g-{arm}-cube" / f"i-{k:04d}",
            "w": d / f"w-{arm}-cube" / f"i-{k:04d}",
            "g1": d / f"g-{arm}-single{k}" / "i",
            "w1": d / f"w-{arm}-single{k}" / "i",
            "line": d / f"g-{arm}-line" / f"i-{k:04d}",
            "shift": d / f"g-{arm}-shifted" / f"i-{k:04d}",
        }
        im = {
            (p, kind): load(f"{path}-{kind}.fits")
            for p, path in paths.items()
            for kind in KINDS
        }
        header = im["w", "image"][1]
        if "BMAJ" not in header:
            header = im["w", "psf"][1]
        res = im["w", "residual"][0]
        r = res[inner]
        sigma = 1.4826 * float(np.median(np.abs(r - np.median(r))))
        omega = math.pi / (4 * math.log(2)) * header["BMAJ"] * header["BMIN"]
        omega *= (3600 / SCALE) ** 2

        def gap(a, b, im=im, header=header, sigma=sigma):
            sky = [
                restore(im[p, "model"][0], header) + im[p, "residual"][0]
                for p in (a, b)
            ]
            diff = (sky[0] - sky[1])[inner]
            return float(np.sqrt((diff**2).mean())) / sigma, float(np.abs(diff).max())

        def flux(p, im=im, k=k, sigma=sigma, omega=omega):
            out = []
            for src, (dx, dy) in zip(SOURCES, truth, strict=True):
                disc = np.hypot(x - N / 2 - dx, y - N / 2 - dy) <= radius(src)
                if not masks[k][disc].all():
                    continue
                f, w = (float(im[q, "model"][0][disc].sum()) for q in (p, "w"))
                eps = 3 * sigma * math.sqrt(disc.sum() / omega)
                ok = abs(f - w) <= 0.02 * abs(w) + math.sqrt(2) * eps
                out.append({"g": f, "w": w, "ok": bool(ok)})
            return out

        def outside(p, im=im, k=k):
            return int(((im[p, "model"][0] != 0) & ~masks[k]).sum())

        (rms, top), (rms1, top1) = gap("g", "w"), gap("g1", "w1")
        dx, dy = truth[3]
        at = (round(N / 2 + dy), round(N / 2 + dx))
        apart = abs(im["g", "residual"][0][at] - res[at]) / sigma
        empty = not masks[k].any()
        row = {
            "channel": k,
            "sigma_jy": sigma,
            "identical": all(
                im["g", t][2] == im[p, t][2] for t in KINDS for p in ("g1", "line")
            ),
            "relative_difference": {
                t: float(np.abs(im["g", t][0] - im["w", t][0]).max())
                / float(np.abs(im["w", t][0]).max())
                for t in ("dirty", "psf")
            },
            "model_pixels_outside": {p: outside(p) for p in ("g", "w", "shift")},
            "model_pixels": {
                p: int((im[p, "model"][0] != 0).sum()) for p in ("g", "w")
            },
            "clean_rms_over_sigma": [rms, rms1],
            "clean_max_jy": [top, top1],
            "flux": flux("g"),
            "flux_shifted": flux("shift"),
            "uncovered_point_sigma": float(apart),
        }
        row["checks"] = {
            "1 identical": row["identical"],
            "2 dirty and psf": max(row["relative_difference"].values()) <= 3e-7,
            "3 confined": (
                arm == "M" or max(row["model_pixels_outside"][p] for p in "gw") == 0
            )
            and (not empty or max(row["model_pixels"].values()) == 0),
            "4 clean": rms <= max(1.5 * rms1, rms1 + 0.1)
            and top <= max(1.5 * top1, top1 + 1e-4),
            "5 flux": all(f["ok"] for f in row["flux"]),
            "6 outside": row["uncovered_point_sigma"] <= 3,
        }
        rows.append(row)
    picks = json.loads((d / f"g-{arm}-cube" / "i-mask.json").read_text())
    checks = {c: all(r["checks"][c] for r in rows) for c in rows[0]["checks"]}
    checks["3 confined"] &= picks["fits_outside_picks"] == 0
    return {
        "checks": checks,
        "pass": all(checks.values()),
        "teeth": {
            "3 fails when shifted": any(
                r["model_pixels_outside"]["shift"] > 0 for r in rows
            ),
            "5 fails when shifted": not all(
                f["ok"] for r in rows for f in r["flux_shifted"]
            ),
        },
        "picks_outside": picks["fits_outside_picks"],
        "channels": rows,
    }


def score(run, out):
    result = {
        f"sky{sky}-{arm}": score_sky(Path(run) / f"sky{sky}", arm)
        for sky in DECS
        for arm in ARMS
    }
    Path(out).write_text(json.dumps(result, indent=1) + "\n")
    for name, r in result.items():
        print(name, "PASS" if r["pass"] else "FAIL", r["checks"], r["teeth"])


def floor(run, wsclean, out):
    """The noise-only channel's dirty image at several gridding accuracies."""
    rows = {}
    common = COMMON[: COMMON.index("-niter")] + ["-niter", 0, "-data-column", "DATA"]
    common += ["-channel-range", 7, 8, "-no-update-model-required"]
    for sky in DECS:
        d = Path(run) / f"sky{sky}"
        for acc in ("1e-5", "1e-6", "1e-7", "1e-9"):
            im = {}
            for p, cmd in (
                ("g", [sys.executable, "-m", "snel.gemclean"]),
                ("w", [wsclean, *WS]),
            ):
                name = d / f"floor-{p}-{acc}"
                cmd = [*cmd, *common, "-wgridder-accuracy", acc, "-name", name]
                subprocess.run(
                    [*map(str, cmd), str(d / "x.ms")],
                    capture_output=True,
                    check=True,
                    env=os.environ | {"OPENBLAS_NUM_THREADS": "1"},
                )
                im[p] = load(f"{name}-dirty.fits")[0]
            diff = float(np.abs(im["g"] - im["w"]).max())
            peak = float(np.abs(im["w"]).max())
            rows[f"sky{sky} {acc}"] = {"max_jy": diff, "relative": diff / peak}
            print(sky, acc, rows[f"sky{sky} {acc}"])
    Path(out).write_text(json.dumps(rows, indent=1) + "\n")


if __name__ == "__main__":
    if sys.argv[1] == "make":
        make(int(sys.argv[2]), sys.argv[3])
    elif sys.argv[1] == "image":
        image(int(sys.argv[2]), *sys.argv[3:5])
    elif sys.argv[1] == "score":
        score(*sys.argv[2:4])
    elif sys.argv[1] == "floor":
        floor(*sys.argv[2:5])
    else:
        raise SystemExit(__doc__)
