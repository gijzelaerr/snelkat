# SPDX-License-Identifier: MIT
"""Synthetic extension of test 2. Run through safe.py. Never opens a data set."""

import json
import math
import os
import platform
import subprocess
import sys
from types import SimpleNamespace

import _core
import gates
import numpy as np
import snel
from bench.inner import positions
from bench.run import candidate, peak_rss, roundtrip, wheel


def check(inputs, output, cell):
    # Direct checks of the actual round trip, including all four corners
    # and extrema of w. Work in short blocks to bound oracle storage.
    u, v, w = inputs["uvw"].T
    z = inputs["vis"].ravel().astype("c16")
    n = len(output["D"])
    l = (np.arange(n) - n // 2) * cell
    m = -l
    locations = [(i, j) for i in (0, n - 1) for j in (0, n - 1)]
    locations += [(n // 2, n // 2), (n // 3, n // 4)]
    sample = [int(w.argmin()), int(w.argmax()), len(w) // 2, 0]
    dirty, vis = [], []
    for i, j in locations:
        r = l[i] ** 2 + m[j] ** 2
        turns = u * l[i] + v * m[j] + w * (r / (1 + np.sqrt(1 - r)))
        terms = z * np.exp(2j * np.pi * turns)
        dirty.append(math.fsum(terms.real))
    for k in sample:
        totals = []
        for start in range(0, n, 128):
            x = l[start : start + 128, None]
            r = x**2 + m**2
            turns = u[k] * x + v[k] * m + w[k] * (r / (1 + np.sqrt(1 - r)))
            terms = output["D"][start : start + 128] * np.exp(-2j * np.pi * turns)
            totals.append(terms.sum(dtype=np.complex128))
        vis.append(
            complex(
                math.fsum(x.real for x in totals), math.fsum(x.imag for x in totals)
            )
        )
    return {
        key: gates.error(
            np.asarray(ref), actual.astype(np.asarray(ref).dtype), np.asarray(ref).dtype
        )
        for key, ref, actual in [
            ("D", dirty, np.array([output["D"][i, j] for i, j in locations])),
            ("V", vis, output["V"].ravel()[sample]),
        ]
    }


def worker(arm, n, eps, pair):
    threads = int(os.environ["RAYON_NUM_THREADS"])
    api = wheel if arm == "wheel" else candidate
    assert snel.__version__ == "0.7.0"
    if arm == "simd":
        assert _core.experiment(arm, threads) == threads
    raw = positions(SimpleNamespace(ms=None, angles=64))
    z = (raw[:, 3] + 1j * raw[:, 4]).astype("c8" if eps == 1e-4 else "c16")
    inputs = {
        "uvw": raw[:, :3].copy(),
        "freq": np.array([299792458.0]),
        "vis": z[:, None],
        "wgt": None,
    }
    cell = 0.02048 / n
    hashes = [gates.digest(a) for a in inputs.values() if a is not None]
    warm, plans, warm_s = roundtrip(api, inputs, n, cell, eps)
    warm_hash = [gates.digest(a) for a in warm.values()]
    del warm
    out, timed, seconds = roundtrip(api, inputs, n, cell, eps)
    peak = peak_rss()
    assert plans == timed
    assert warm_hash == [gates.digest(a) for a in out.values()]
    assert all(np.isfinite(a).all() for a in out.values())
    assert all(p["nvis"] == len(z) for p in plans)
    metrics = check(inputs, out, cell) if pair == 0 else None
    data = {
        "host": platform.node(),
        "system": sys.platform,
        "indicative": True,
        "arm": arm,
        "pair": pair,
        "threads": threads,
        "eps": eps,
        "n": n,
        "cell": cell,
        "w": [float(raw[:, 2].min()), float(raw[:, 2].max())],
        "inputs": hashes,
        "hashes": warm_hash,
        "plans": plans,
        "seconds": seconds,
        "warm": warm_s,
        "peak": peak,
        "direct_subset": metrics,
        "ns_vis": [1e9 * s / len(z) for s in seconds],
        "gcells_s": [
            len(z) * p["supp"] ** 3 / s / 1e9
            for p, s in zip(plans, seconds, strict=True)
        ],
        "combined_ns": sum(seconds) * 1e9 / (2 * len(z)),
    }
    print(json.dumps(data, allow_nan=False), flush=True)


def run(n, eps, pairs):
    seen = {}
    for pair in range(pairs):
        inputs = None
        for arm in ("wheel", "simd"):
            job = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-B",
                    "-W",
                    "ignore",
                    "safe.py",
                    "bench/full5.py",
                    "worker",
                    arm,
                    str(n),
                    str(eps),
                    str(pair),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            if job.returncode:
                raise RuntimeError(f"{arm} exit {job.returncode} {job.stdout.strip()}")
            row = json.loads(job.stdout)
            print(json.dumps(row), flush=True)
            if inputs is not None:
                assert inputs == row["inputs"]
            inputs = row["inputs"]
            assert seen.setdefault(arm, row["hashes"]) == row["hashes"]


if __name__ == "__main__":
    if sys.argv[1] == "worker":
        worker(sys.argv[2], int(sys.argv[3]), float(sys.argv[4]), int(sys.argv[5]))
    else:
        run(int(sys.argv[1]), float(sys.argv[2]), int(sys.argv[3]))
