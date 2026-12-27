# SPDX-License-Identifier: MIT
"""#93 cut (research/interp-default-93.md): the target image when `linear` flags the data next
to flagged calibrator solutions, and when `linearvalid` keeps them, against truth.

    python sim93.py OUT SEED     # OUT/i-SEED.json   (seeds 9301-9305)
    python sim93.py OUT score    # the frozen rule: OUT/score.json
"""

import itertools
import json
import sys
from pathlib import Path

import numpy as np
from snel import cal_apply
from snel.formats import caltable

ROOT = Path(__file__).resolve().parents[3]
SEEDS = range(9301, 9306)
NANT = 61
FREQ = 1.284e9
DRIFTS = (3, 10, 30)  # degrees rms over 25 min
PATTERNS = ("edge", "scan")
NOISES = (0.0, 3.0)  # Jy, rms of the complex noise per correlation
ARMS = ("linear", "linearvalid", "full")
MINUTES = 300
CYCLE, CAL = (
    25,
    5,
)  # minutes from one calibrator scan's start to the next, and its length
SOURCES = ((1.0, 0.0, 0.0), (0.3, np.radians(20 / 60), 0.0))  # Jy, l, m
NPIX, CELL = 128, np.radians(5 / 3600)


def uvw_tracks():
    """(minute, baseline, 2) uv in wavelengths, declination -60 deg, HA -2.5 to 2.5 h."""
    lines = (ROOT / "data" / "meerkat.itrf.txt").read_text().splitlines()
    pos = np.array(
        [[float(x) for x in ln.split()[:3]] for ln in lines if ln and ln[0] != "#"]
    )[:NANT]
    a1, a2 = np.triu_indices(NANT, 1)
    d = pos[a2] - pos[a1]
    lon = np.arctan2(pos[0, 1], pos[0, 0])
    ha = np.radians(15) * np.linspace(-2.5, 2.5, MINUTES) - lon  # Greenwich hour angle
    dec = np.radians(-60)
    s, c = np.sin(ha)[:, None], np.cos(ha)[:, None]
    u = s * d[:, 0] + c * d[:, 1]
    v = np.sin(dec) * (-c * d[:, 0] + s * d[:, 1]) + np.cos(dec) * d[:, 2]
    return a1, a2, np.stack([u, v], -1) * FREQ / 299792458.0


def kernels(uv):
    """The l and m exponentials (n, NPIX) of `uv`: the image kernel separates."""
    x = (np.arange(NPIX) - NPIX // 2) * CELL
    return [
        np.exp(2j * np.pi * np.outer(uv[:, i], x)).astype(np.complex64) for i in (0, 1)
    ]


def dirty(vis, eul, evm, keep):
    """Naturally weighted dirty image (NPIX, NPIX) of `vis` (n,) over `keep`, w ignored."""
    image = np.zeros((NPIX, NPIX))
    vis = np.where(keep, vis, 0).astype(np.complex64)
    for s in range(0, len(vis), 50000):
        part = slice(s, s + 50000)
        image += ((eul[part] * vis[part, None]).T @ evm[part]).real
    return image / keep.sum()


def run(out, seed):
    a1, a2, uv = uvw_tracks()
    nbl = len(a1)
    minute = np.arange(MINUTES + CAL)  # a last calibrator scan closes the track
    is_cal = minute % CYCLE < CAL
    slots = np.flatnonzero(is_cal)
    nscan = len(slots) // CAL
    target = np.flatnonzero(~is_cal[:MINUTES])
    uvt = uv[target].reshape(-1, 2)
    eul, evm = kernels(uvt)
    sky = sum(
        f * np.exp(-2j * np.pi * (uvt[:, 0] * l0 + uvt[:, 1] * m0))
        for f, l0, m0 in SOURCES
    )
    p, q = np.tile(a1, len(target)), np.tile(a2, len(target))
    row_t = np.repeat(np.arange(len(target)), nbl)
    time0 = 5.1e9
    subtables = {
        "SPECTRAL_WINDOW": {"CHAN_FREQ": [np.array([FREQ])], "NUM_CHAN": np.array([1])},
    }
    cases = []
    for drift, pattern in itertools.product(DRIFTS, PATTERNS):
        rng = np.random.default_rng([seed, drift, PATTERNS.index(pattern)])
        step = np.radians(drift) / np.sqrt(CYCLE)
        shape = (len(minute), NANT, 2)
        phase = np.cumsum(rng.normal(0, step, shape), 0)
        phase += rng.uniform(-np.pi, np.pi, (1, NANT, 2))
        amp = np.exp(np.cumsum(rng.normal(0, step / 10, shape), 0))
        g = amp * np.exp(1j * phase)
        flags = np.zeros((len(slots), NANT, 1, 2), bool)
        for scan in range(nscan):
            first = scan * CAL
            if pattern == "edge":
                ants = rng.choice(NANT, 15, replace=False)
                flags[first + CAL - 1, ants[:8]] = True
                flags[first, ants[8:]] = True
            else:
                flags[first : first + CAL, rng.choice(NANT, 9, replace=False)] = True
        tables = {
            name: caltable.from_gains(
                "G", time0 + 60.0 * slots, np.arange(NANT), g[slots][:, :, None], fl,
                subtables=subtables, interval=60.0,
            )
            for name, fl in (("flagged", flags), ("full", None))
        }  # fmt: skip
        noise = rng.normal(0, 1 / np.sqrt(2), (2, len(p), 2))
        noise = noise[0] + 1j * noise[1]
        gt = g[target]
        gpq = gt[row_t, p] * np.conj(gt[row_t, q])  # (row, hand)
        for sigma in NOISES:
            data = np.zeros((len(p), 1, 4), np.complex64)
            data[:, 0, [0, 3]] = gpq * sky[:, None] + sigma * noise
            case = {"seed": seed, "drift_deg": drift, "pattern": pattern,
                    "noise_jy": sigma, "arms": {}}  # fmt: skip
            for arm in ARMS:
                v, f = cal_apply.apply(
                    data, np.zeros(data.shape, bool), time0 + 60.0 * target[row_t], p, q,
                    np.array([FREQ]), [tables["full" if arm == "full" else "flagged"]],
                    interp="linear" if arm == "full" else arm,
                )  # fmt: skip
                keep = ~f[:, 0, [0, 3]].any(-1)
                stokes = 0.5 * (v[:, 0, 0] + v[:, 0, 3])
                error = dirty(stokes - sky, eul, evm, keep)
                c = NPIX // 2
                case["arms"][arm] = {
                    "kept": float(keep.mean()),
                    "error_rms_jy": float(np.sqrt(np.mean(error**2))),
                    "flux_ratio": float(
                        np.mean(stokes[keep].real) / np.mean(sky[keep].real)
                    ),
                    "centre_error_jy": float(error[c, c]),
                }
            cases.append(case)
    (out / f"i-{seed}.json").write_text(json.dumps(cases, indent=1) + "\n")


def score(out):
    cases = [c for s in SEEDS for c in json.loads((out / f"i-{s}.json").read_text())]
    rows = []
    for pattern, drift, noise in itertools.product(PATTERNS, DRIFTS, NOISES):
        c = [x["arms"] for x in cases
             if (x["pattern"], x["drift_deg"], x["noise_jy"]) == (pattern, drift, noise)]  # fmt: skip
        med = {f"{a}_{k}": float(np.median([x[a][k] for x in c]))
               for a in ARMS for k in ("kept", "error_rms_jy", "flux_ratio")}  # fmt: skip
        rows.append({"pattern": pattern, "drift_deg": drift, "noise_jy": noise, **med,
                     "rms_ratio": med["linearvalid_error_rms_jy"] / med["linear_error_rms_jy"],
                     "flux_ratio_change": med["linearvalid_flux_ratio"] / med["linear_flux_ratio"] - 1})  # fmt: skip
    gated = [r for r in rows if r["noise_jy"] > 0]
    verdict = {}
    for name, part in (("edge", ["edge"]), ("scan", ["scan"]), ("both", PATTERNS)):
        g = [r for r in gated if r["pattern"] in part]
        verdict[name] = (
            max(r["rms_ratio"] for r in g) <= 1.02
            and min(r["rms_ratio"] for r in g) <= 0.95
            and max(abs(r["flux_ratio_change"]) for r in g) <= 0.01
        )
    result = {"supports_linearvalid": verdict, "rows": rows}
    (out / "score.json").write_text(json.dumps(result, indent=1) + "\n")
    print(verdict)
    for r in rows:
        print({k: round(v, 5) if isinstance(v, float) else v for k, v in r.items()})


if __name__ == "__main__":
    OUT = Path(sys.argv[1])
    OUT.mkdir(parents=True, exist_ok=True)
    score(OUT) if sys.argv[2] == "score" else run(OUT, int(sys.argv[2]))
