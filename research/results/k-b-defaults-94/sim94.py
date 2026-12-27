# SPDX-License-Identifier: MIT
"""#94 cuts (research/k-b-defaults-94.md): `k_zero_start` on simulated K solves, and
`bandpass_model_divided` on simulated averaged B solves, against truth.

    python sim94.py OUT k SEED     # OUT/k-SEED.json   (seeds 9401-9405)
    python sim94.py OUT b SEED     # OUT/b-SEED.json   (seeds 9411-9415)
    python sim94.py OUT k2 SEED    # OUT/k2-SEED.json  (seeds 9421-9425, amendment 2)
    python sim94.py OUT score      # the frozen rule: OUT/score.json
"""

import itertools
import json
import sys
import time
from pathlib import Path

import numpy as np
from snel import cal_delay, cal_gain

NANT = 32
SEEDS = {"k": range(9401, 9406), "b": range(9411, 9416), "k2": range(9421, 9426)}
SNRS = (0.5, 3.0, 100.0)
SPREADS, KEPT = (0.5, 10.0), (2, 8, 32)  # ns; cells on the reference baseline
KEPT2, PHASE2 = (
    (2, 8),
    np.radians(30),
)  # amendment 2: antenna phases after a phase solution
DRIFTS = (0, 5, 20, 60)  # degrees rms over the B interval
A1, A2 = np.triu_indices(NANT, 1)


def visibilities(phase_p, phase_q, snr, rng):
    """(row, chan, 4) data of the unit model with gains exp(i phase) on the parallel hands."""
    data = np.zeros((*phase_p.shape[:2], 4), np.complex64)
    sigma = 1 / snr / np.sqrt(2)
    for c, h in ((0, 0), (3, 1)):
        noise = rng.normal(0, sigma, (2, *phase_p.shape[:2]))
        data[..., c] = (
            np.exp(1j * (phase_p[..., h] - phase_q[..., h])) + noise[0] + 1j * noise[1]
        )
    return data


def k_case(spread, kept, snr, seed, phase=np.pi, nchan=256, nint=8, ndump=2):
    rng = np.random.default_rng([seed, int(spread * 10), kept, int(snr * 10)])
    freq = 856e6 + 856e6 / nchan * (np.arange(nchan) + 0.5)
    tau = rng.uniform(-spread, spread, (nint, NANT, 2))
    phi = rng.uniform(-phase, phase, (nint, NANT, 2))
    nbl = len(A1)
    tb = np.repeat(np.arange(nint), nbl * ndump)
    p, q = np.tile(A1, nint * ndump), np.tile(A2, nint * ndump)
    ramp = 2 * np.pi * 1e-9 * (freq - freq.mean())[None, :, None]
    pp = phi[tb, p][:, None] + ramp * tau[tb, p][:, None]
    pq = phi[tb, q][:, None] + ramp * tau[tb, q][:, None]
    data = visibilities(pp, pq, snr, rng)
    flag = np.zeros((len(tb), nchan), bool)
    sparse = np.zeros((nint, NANT), bool)
    for t in range(1, nint, 2):
        for a in rng.choice(np.arange(1, NANT), 3, replace=False):
            sparse[t, a] = True
    dump = np.tile(np.repeat(np.arange(ndump), nbl), nint)
    for t, a in zip(*np.nonzero(sparse)):
        for bl in np.flatnonzero((A1 == a) | (A2 == a)):
            rows = np.flatnonzero((tb == t) & (p == A1[bl]) & (q == A2[bl]))
            assert len(np.unique(dump[rows])) == ndump
            n = kept if A1[bl] == 0 else 6 * kept
            keep = np.ones(ndump * nchan, bool)
            keep[rng.choice(ndump * nchan, n, replace=False)] = False
            flag[rows] |= keep.reshape(ndump, nchan)
    model = np.zeros((1, 1, 4), np.complex64)
    model[..., 0] = model[..., 3] = 1
    out = {"spread_ns": spread, "kept": kept, "snr": snr, "seed": seed, "arms": {}}
    want = tau - tau[:, :1]
    err, flags = {}, {}
    for arm, on in (("off", False), ("on", True)):
        t0 = time.perf_counter()
        s = cal_delay.solve(
            data, model, np.ones(data.shape, np.float32),
            np.broadcast_to(flag[..., None], data.shape), np.zeros(len(tb), bool), p, q, tb,
            nant=NANT, chan_freq=freq, refant=0, kind="delay_and_offset", zero_start=on,
        )  # fmt: skip
        d = np.asarray(s.delays).reshape(nint, NANT, 2)
        err[arm] = np.abs((d - d[:, :1]) - want)
        flags[arm] = np.asarray(s.flags).reshape(nint, NANT, 2)
        bad = (err[arm] > 1.0) & ~flags[arm]
        sp = np.broadcast_to(sparse[..., None], bad.shape)
        out["arms"][arm] = {
            "sparse_outliers": int((bad & sp).sum()),
            "other_outliers": int((bad & ~sp).sum()),
            "sparse_solutions": int((sp & ~flags[arm]).sum()),
            "other_solutions": int((~sp & ~flags[arm]).sum()),
            "median_error_ns": float(np.median(err[arm][~flags[arm]])),
            "seconds": time.perf_counter() - t0,
        }
    ok = ~flags["off"] & ~flags["on"]
    right = ok & (err["off"] <= 1) & (err["on"] <= 1)
    out["became_outliers"] = int((ok & (err["off"] <= 1) & (err["on"] > 1)).sum())
    out["largest_worsening_ns"] = float((err["on"] - err["off"])[right].max())
    return out


def averaged(d, m, w, f, nbl, ndump):
    """Weighted means over the dumps, per baseline, channel and correlation
    (tests/test_e2_average_time.py's reference, on rows in (dump, baseline) order)."""
    shape = (ndump, nbl, *d.shape[1:])
    d, m, f = d.reshape(shape), m.reshape(shape), f.reshape(shape)
    w = np.where(f, 0.0, w.reshape(shape).astype(np.float64))
    sw = w.sum(0)
    ok = sw > 0
    return (
        ((w * d).sum(0) / np.where(ok, sw, 1)).astype(np.complex64),
        ((w * m).sum(0) / np.where(ok, sw, 1)).astype(np.complex64),
        sw.astype(np.float32),
        ~ok,
    )


def b_case(drift, snr, seed, nchan=64, ndump=48):
    rng = np.random.default_rng([seed, drift, int(snr * 10)])
    nbl = len(A1)
    b = (1 + rng.uniform(-0.2, 0.2, (nchan, NANT, 2))) * np.exp(
        1j * np.radians(30) * rng.uniform(-1, 1, (nchan, NANT, 2))
    )
    walk = np.cumsum(rng.normal(0, 1, (ndump, NANT, 2)), axis=0)
    walk -= walk.mean(0)
    walk *= np.radians(drift) / walk.std(0)
    g = np.exp(1j * walk)
    data = np.zeros((ndump * nbl, nchan, 4), np.complex64)
    model = np.zeros_like(data)
    sigma = 1 / snr / np.sqrt(2)
    for c, h in ((0, 0), (3, 1)):
        m = (g[:, A1, h] * np.conj(g[:, A2, h])).reshape(-1, 1)
        j = (b[:, A1, h] * np.conj(b[:, A2, h])).T
        noise = rng.normal(0, sigma, (2, ndump * nbl, nchan))
        model[..., c] = m
        data[..., c] = m * np.tile(j, (ndump, 1)) + noise[0] + 1j * noise[1]
    w, f = np.ones(data.shape, np.float32), np.zeros(data.shape, bool)
    # the cross hands of the unit model are zero; keep them unflagged for the kernel
    dd, dm, dw, df = cal_gain.model_divided(data, model, w, f)
    problems = {
        "averaged": averaged(data, model, w, f, nbl, ndump),
        "divided": averaged(dd, dm, dw, df, nbl, ndump),
        "unaveraged": (data, model, w, f),
    }
    out = {"drift_deg": drift, "snr": snr, "seed": seed, "rms": {}}
    for arm, (d, m, wt, fl) in problems.items():
        n = len(d) // nbl
        s = cal_gain.solve(
            d, m, wt, fl, np.zeros(len(d), bool), np.tile(A1, n), np.tile(A2, n),
            np.zeros(len(d), np.int64), nant=NANT, freq_bin=np.arange(nchan), refant=0,
            refantmode="strict", casa_rules=False, max_iterations=200,
        )  # fmt: skip
        r = s.gains[0] / b
        r = r / np.exp(1j * np.angle(r[:, :1]))
        out["rms"][arm] = float(np.sqrt(np.mean(np.abs(r - 1)[~s.flags[0]] ** 2)))
        out.setdefault("flagged", {})[arm] = float(s.flags.mean())
    return out


def score_k(k, kept):
    def outliers(c, arm):
        return c["arms"][arm]["sparse_outliers"] + c["arms"][arm]["other_outliers"]

    gate = [c for c in k if c["spread_ns"] == 0.5 and c["snr"] == 100]
    off = sum(c["arms"]["off"]["sparse_outliers"] for c in gate)
    on = sum(c["arms"]["on"]["sparse_outliers"] for c in gate)
    rule = {
        "1_never_more": all(outliers(c, "on") <= outliers(c, "off") for c in k),
        "2_sparse_fall_90": off > 0 and on <= 0.1 * off,
        "3_none_became": all(c["became_outliers"] == 0 for c in k),
    }
    rule = {"supports": all(rule.values()), "sparse_off_on": [off, on], **rule}
    table = []
    for sp, n, snr in itertools.product(SPREADS, kept, SNRS):
        c = [x for x in k if (x["spread_ns"], x["kept"], x["snr"]) == (sp, n, snr)]
        table.append({"spread_ns": sp, "kept": n, "snr": snr, **{
            f"{a}_{w}": sum(x["arms"][a][w] for x in c) for a in ("off", "on")
            for w in ("sparse_outliers", "sparse_solutions", "other_outliers", "other_solutions")},
            "became": sum(x["became_outliers"] for x in c),
            "largest_worsening_ns": max(x["largest_worsening_ns"] for x in c)})  # fmt: skip
    return rule, table


def score(out):
    k, b, k2 = (
        [c for s in SEEDS[w] for c in json.loads((out / f"{w}-{s}.json").read_text())]
        for w in ("k", "b", "k2")
    )
    ratios = [c["rms"]["divided"] / c["rms"]["averaged"] for c in b]
    b_rule = {"worst": max(ratios), "best": min(ratios),
              "supports": max(ratios) <= 1.02 and min(ratios) <= 0.90}  # fmt: skip
    b_table = []
    for dr, snr in itertools.product(DRIFTS, SNRS):
        c = [x for x in b if (x["drift_deg"], x["snr"]) == (dr, snr)]
        b_table.append({"drift_deg": dr, "snr": snr, **{
            a: float(np.median([x["rms"][a] for x in c])) for a in c[0]["rms"]}})  # fmt: skip
    k_rule, k_table = score_k(k, KEPT)
    k2_rule, k2_table = score_k(k2, KEPT2)
    result = {"k_rule": k_rule, "k2_rule": k2_rule, "b_rule": b_rule,
              "k": k_table, "k2": k2_table, "b": b_table}  # fmt: skip
    (out / "score.json").write_text(json.dumps(result, indent=1) + "\n")
    for row in [k_rule, *k_table, k2_rule, *k2_table, b_rule, *b_table]:
        print(row)


def main(out, what, seed=None):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    if what == "score":
        return score(out)
    seed = int(seed)
    if what == "k":
        cases = [k_case(*c, seed) for c in itertools.product(SPREADS, KEPT, SNRS)]
    elif what == "k2":
        grid = itertools.product(SPREADS, KEPT2, SNRS)
        cases = [k_case(*c, seed, PHASE2) for c in grid]
    else:
        cases = [b_case(*c, seed) for c in itertools.product(DRIFTS, SNRS)]
    (out / f"{what}-{seed}.json").write_text(json.dumps(cases, indent=1) + "\n")


if __name__ == "__main__":
    main(*sys.argv[1:])
