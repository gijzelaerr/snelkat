#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Issue #181 on real calibrators (research/real-data-checks.md, part A).

    python real181.py run MS STRATEGY SCAN OUT.json [--no-inject]
    python real181.py score OUT.json [OUT.json ...]

MS is a copy of the calibrator scans whose FLAG holds the flags before the flag
stage (`research/results/cal-avg-flag/extract.py`), read only. `run` flags one
scan with STRATEGY twice, `input_flags: values` and `missing` on every
sum_threshold step. The injections, the recall and the survival proxy
are cal-avg-flag's own (its section 6), imported from there. `score`
applies the frozen rule.
"""

import json
import sys
import time
from pathlib import Path

import numpy as np
import snel
from snel import core_flag, core_injection_model, meerkat  # noqa: F401

sys.modules["rang"] = snel  # cal-avg-flag's scripts predate the rename
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "cal-avg-flag"))
import calflag as cf
import inject as inj

MODES = ("values", "missing")


def strategy(path, mode):
    steps = cf.strategy(Path(path))
    n = 0
    for s in steps:
        if s["task"] == "sum_threshold":
            s.setdefault("kwargs", {})["input_flags"] = mode
            n += 1
    if not n:
        raise SystemExit(f"{path}: no sum_threshold step")
    return steps


def spectrum(flags, scan):
    """Per channel and parallel hand, the median over cross rows of |V| on
    unflagged cells (NaN where fewer than 20): what a flux scale is read from,
    without a solve (the scans are raw, so one gain over the band would
    depend on which channels are kept)."""
    ok = ~flags[..., [0, 3]] & cf.cross(scan)[:, None, None]
    amp = np.abs(scan["data"][..., [0, 3]])
    out = np.full(amp.shape[1:], np.nan)
    for c in range(amp.shape[1]):
        for h in range(2):
            v = amp[:, c, h][ok[:, c, h]]
            if v.size >= 20:
                out[c, h] = np.median(v)
    return out


def run(ms, path, number, out, do_inject):
    scan = cf.load_scan(number, ms=ms, with_flag_d=False)
    cross = cf.cross(scan)
    elig = (~scan["flag"].any(axis=2)) & cross[:, None]
    sigma = inj.noise_sigma_rows(scan)
    rec = {"ms": str(ms), "strategy": Path(path).name, "scan": int(number),
           "rows": len(cross), "input": cf.fraction(scan["flag"], scan), "arms": {}}  # fmt: skip
    spectra = {}
    for mode in MODES:
        t0 = time.perf_counter()
        steps = strategy(path, mode)
        fl = cf.tricolour(scan, steps)["flags"]
        kept = (~fl[..., 0]) & cross[:, None]
        w = kept.sum(axis=1)[sigma > 0] / sigma[sigma > 0] ** 2
        arm = {
            "fraction": cf.fraction(fl, scan),
            "new_flags": int((fl[..., 0] & elig).sum()),
            "chance": float((fl[..., 0] & elig).sum() / max(1, elig.sum())),
            "noise_of_mean": float(w.sum() ** -0.5) if w.sum() else None,
            "survival_failing": cf.survival(fl, scan),
        }
        arm["survival_failing"].pop("per_interval", None)
        spectra[mode] = spectrum(fl, scan)
        rec["arms"][mode] = arm
        arm["hits"] = {m: [0, 0] for m in inj.MORPHOLOGIES}
        for seed in inj.SEEDS if do_inject else ():
            data, masks, _ = inj.inject(scan, seed, convention="indep")
            r = inj.recall(cf.tricolour(scan, steps, data=data)["flags"], masks)
            for m, h in arm["hits"].items():
                h[0] += r[m]["flagged"]
                h[1] += r[m]["cells"]
        arm["seconds"] = round(time.perf_counter() - t0, 1)
    r = spectra["missing"] / spectra["values"]
    r = r[np.isfinite(r)]
    rec["amplitude_ratio"] = float(np.median(r)) if r.size else None
    rec["amplitude_channels"] = int(r.size)
    Path(out).write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")


def score(paths):
    recs = [json.loads(Path(p).read_text(encoding="utf-8")) for p in paths]
    arm = {m: [r["arms"][m] for r in recs] for m in MODES}
    drop = [
        v["fraction"] - m["fraction"] for v, m in zip(arm["values"], arm["missing"])
    ]

    def net(mode, morphs):
        hit = sum(a["hits"][m][0] for a in arm[mode] for m in morphs)
        cells = sum(a["hits"][m][1] for a in arm[mode] for m in morphs)
        base = sum(a["chance"] * a["hits"][m][1] for a in arm[mode] for m in morphs)
        return (hit - base) / cells

    names = inj.MORPHOLOGIES
    each = {m: net("missing", [m]) - net("values", [m]) for m in names}
    pooled = net("missing", names) - net("values", names)
    flux = [r["amplitude_ratio"] for r in recs]
    fails = [m["survival_failing"]["fail_any_interval"]
             - v["survival_failing"]["fail_any_interval"]
             for v, m in zip(arm["values"], arm["missing"])]  # fmt: skip
    gates = {
        "F1_kept": bool(np.median(drop) >= 0.05 and min(drop) >= -0.01),
        "F2_recall": bool(pooled >= -0.05 and min(each.values()) >= -0.10),
        "F3_antennas": max(fails) <= 0,
        "F4_flux": bool(max(abs(f - 1) for f in flux) <= 0.01),
    }
    out = {"scans": [f"{Path(r['ms']).name}:{r['scan']}" for r in recs],
           "fraction_drop": drop, "recall_net_change": {"pooled": pooled, **each},
           "failing_antennas_change": fails, "amplitude_ratio": flux, "gates": gates,
           "pass": all(gates.values())}  # fmt: skip
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if x != "--no-inject"]
    if len(a) == 5 and a[0] == "run":
        run(Path(a[1]), a[2], a[3], a[4], "--no-inject" not in sys.argv)
    elif len(a) > 1 and a[0] == "score":
        score(a[1:])
    else:
        raise SystemExit(__doc__)
