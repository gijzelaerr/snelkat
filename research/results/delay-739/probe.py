# SPDX-License-Identifier: MIT
"""The test proposed in research/delay-determined-739.md, on simulated spectra of
one baseline. `python research/results/delay-739/probe.py` prints its table
(25 s on one laptop core)."""

import numpy as np
from scipy.special import ive
from scipy.stats import ncx2


def stein(g, p):
    """P(a competitor of response p beats the truth), E/N0 = g."""
    r = np.sqrt(np.clip(1 - p * p, 0, 1))
    a = np.sqrt(g / 2 * (1 - r))
    b = np.sqrt(g / 2 * (1 + r))
    q = ncx2.sf(b * b, 2, np.maximum(a * a, 1e-300))
    return q - 0.5 * np.exp(-((a - b) ** 2) / 2) * ive(0, a * b)


def lags(f, win, over=64):
    B = np.ptp(f)
    return np.arange(-win, win + 1e-15, 1 / (over * B))


def spec(f, x, t):
    return np.abs(np.exp(-2j * np.pi * np.outer(t, f - f.mean())) @ x)


def solve(f, v, w, win):
    """weighted peak, its E/N0 and the summed chance of a wrong peak"""
    t = lags(f, win)
    q = spec(f, w * v, t)
    i = q.argmax()
    W = w.sum()
    g = q[i] ** 2 / W
    tau = t[i]
    P = spec(f, w, t - tau) / W
    res = 1 / np.ptp(f)
    # local maxima of P outside the main lobe
    low = np.abs(t - tau) > res / 2
    pk = np.r_[True, P[1:] >= P[:-1]] & np.r_[P[:-1] >= P[1:], True] & low
    return tau, g, float(np.sum(stein(g, np.minimum(P[pk], 1))))


def run(name, f, sn, tau, win, n=400):
    f = np.asarray(f, float) * 1e6
    sn = np.broadcast_to(np.asarray(sn, float), f.shape)
    r = np.random.default_rng(739)
    wrong = 0
    pr = []
    wf = 0
    kept = 0
    for _ in range(n):
        v = (
            np.exp(2j * np.pi * (f - f[0]) * tau * 1e-9)
            + (r.normal(size=len(f)) + 1j * r.normal(size=len(f))) / np.sqrt(2) / sn
        )
        t, _g, p = solve(f, v, sn**2, win * 1e-9)
        bad = abs(t * 1e9 - tau) > 0.5e3 / np.ptp(f / 1e6)
        wrong += bad
        pr.append(p)
        flag = p > 0.01
        kept += not flag
        wf += bad and not flag
    print(
        f"{name:44s} wrong {wrong / n:6.3f}  predicted {np.mean(np.minimum(pr, 1)):6.3f}  kept {kept / n:6.3f}  kept and wrong {wf / n:6.3f}",
        flush=True,
    )


c = np.arange
run("1: 1021,1037 (tau 38.3, +-62.5)", [1021, 1037], 20, 38.336, 62.5)
run("1b: 1000,2,4,6 (tau 499.8, +-500)", [1000, 1002, 1004, 1006], 20, 499.8, 500)
run("1c: same, prior +-200, tau 150", [1000, 1002, 1004, 1006], 20, 150, 200)
run(
    "2: halves 3/0.25",
    1000 + c(32),
    np.r_[np.full(16, 3.0), np.full(16, 0.25)],
    40,
    500,
)
run("4: 1000,2,2.2,13.2 (tau 100)", [1000, 1002, 1002.2, 1013.2], 20, 100, 250)
run("4b: same, signal to noise 5", [1000, 1002, 1002.2, 1013.2], 5, 100, 250)
e = np.r_[c(4), 60 + c(4)] + 1000
for s in (20, 10, 5, 3):
    run(f"a: first and last 4 of 64, s/n {s}", e, s, 31.25, 500)
run("9 and 12 of 1 MHz, +-500", [1009, 1012], 20, 10, 500)
run("9 and 12 of 1 MHz, prior +-100", [1009, 1012], 20, 10, 100)
for s in (0.7, 0.5, 0.35):
    run(f"64 even, s/n {s}", 1000 + c(64), s, 40, 500)
