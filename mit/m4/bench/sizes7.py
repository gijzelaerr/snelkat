# SPDX-License-Identifier: MIT
"""Synthetic test 2 at imaging dimensions. Run with safe.py from mit/m4."""

import hashlib
import json
import os
import platform
import statistics
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import _core
import numpy as np
import snel
from bench.full5 import check
from bench.inner import positions
from bench.run import candidate, peak_rss, roundtrip, wheel

# One channel block, frequencies in GHz. Synthetic geometry only.
CASES = {
    "cut": (2048, 1024, 0.60, 1.00),
    "L": (4096, 64, 1.30, 1.36),
    "UHF": (6144, 128, 0.75, 0.80),
}
C = 299792458.0
CELL = 3 * np.pi / 648000


def digest(a):
    return hashlib.sha256(memoryview(a).cast("B")).hexdigest()


def generate(name, eps, count):
    n, nc, low, high = CASES[name]
    nr = count // nc
    rng = np.random.default_rng(259)
    # Same projected synthetic array as test 1. Recover metre baselines
    # at the first channel. Keep a fixed +/-2.18 corner turns to bound
    # plane work across fields. No sign folding.
    angles = max(2, (nr + 2015) // 2016)
    raw = positions(SimpleNamespace(ms=None, angles=angles))
    xyz = np.ascontiguousarray(raw[::8, :3] * (C / 0.9e9))
    uvw = xyz[rng.choice(len(xyz), nr, replace=False)]
    freq = np.linspace(low, high, nc) * 1e9
    r = 2 * (n * CELL / 2) ** 2
    q = r / (1 + np.sqrt(1 - r))
    uvw[:, 2] *= 2.18 * C / (q * freq[-1] * abs(uvw[:, 2]).max())
    z = np.empty((nr, nc), "c8" if eps == 1e-4 else "c16")
    z.real = rng.standard_normal(z.shape)
    z.imag = rng.standard_normal(z.shape)
    return {"uvw": uvw, "freq": freq, "vis": z, "wgt": None}


def worker(name, eps, threads, count):
    assert (
        snel.__version__ == "0.7.0" and int(os.environ["RAYON_NUM_THREADS"]) == threads
    )
    assert _core.experiment("simd", threads) == threads
    n = CASES[name][0]
    data = generate(name, eps, count)
    nvis = data["vis"].size
    assert nvis == count
    header = {
        "case": name,
        "eps": eps,
        "threads": threads,
        "shape": data["vis"].shape,
        "n": n,
        "nvis": nvis,
        "cell": CELL,
        "seed": 259,
        "inputs": [digest(x) for x in data.values() if x is not None],
        "host": platform.node(),
        "platform": sys.platform,
        "processor": os.getenv("PROCESSOR_IDENTIFIER"),
        "backend": candidate.backend(),
        "wheel": snel.__version__,
        "numpy": np.__version__,
        "build": hashlib.sha256(_core.LIBRARY.read_bytes()).hexdigest(),
    }
    seen = {}
    for pair in range(4):
        for arm, api in (("wheel", wheel), ("m4", candidate)):
            cpu = time.process_time()
            out, plans, seconds = roundtrip(api, data, n, CELL, eps)
            cpu = time.process_time() - cpu
            rss = peak_rss()
            hashes = [digest(x) for x in out.values()]
            assert all(p["nvis"] == nvis for p in plans)
            assert all(np.isfinite(x).all() for x in out.values())
            assert seen.setdefault(arm, (hashes, plans)) == (hashes, plans)
            row = dict(
                **header,
                arm=arm,
                pair=pair,
                warm=pair == 0,
                plans=plans,
                hashes=hashes,
                seconds=seconds,
                cpu=cpu,
                peak_process=rss,
                ns_vis=[s * 1e9 / nvis for s in seconds],
                diagnostic=_core.diagnostics() if arm == "m4" else None,
            )
            if pair == 0 and threads == 4:
                xyz = data["uvw"][:, None, :] * (data["freq"] / C)[None, :, None]
                row["subset"] = check(
                    {"uvw": xyz.reshape(-1, 3), "vis": data["vis"]}, out, CELL
                )
                del xyz
            del out
            print(json.dumps(row, allow_nan=False), flush=True)


def series(names, counts):
    for name in names:
        for eps in (1e-4, 1e-6):
            for threads in counts:
                dest = Path(f"target/sizes7-{name}-{eps}-{threads}.txt")
                cmd = [
                    sys.executable,
                    "-I",
                    "-B",
                    "-W",
                    "ignore",
                    "safe.py",
                    "bench/sizes7.py",
                    "worker",
                    name,
                    str(eps),
                    str(threads),
                    str(2**22),
                ]
                # Only the timed process uses the requested test 2 worker budget.
                env = dict(os.environ, RAYON_NUM_THREADS=str(threads))
                print(time.strftime("%H:%M:%S"), name, eps, threads, flush=True)
                with dest.open("w") as output:
                    rc = subprocess.run(
                        cmd,
                        env=env,
                        stdout=output,
                        stderr=subprocess.DEVNULL,
                        check=False,
                    ).returncode
                if rc:
                    raise RuntimeError(f"exit {rc} in {dest}")
                print(summary(read(dest)), flush=True)


def read(path):
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    assert [(r["pair"], r["arm"]) for r in rows] == [
        (p, a) for p in range(4) for a in ("wheel", "m4")
    ]
    return rows


def summary(rows):
    return [
        round(statistics.median(r["ns_vis"][i] for r in rows[2 + a :: 2]), 1)
        for a in (0, 1)
        for i in (0, 1)
    ]


def audit():
    builds, seen = set(), {}
    with Path("bench/sizes7.txt").open("w") as out:
        print("# SPDX-License-Identifier: MIT", file=out)
        for name in CASES:
            for eps in (1e-4, 1e-6):
                for t in (1, 4, 16):
                    rows = read(Path(f"target/sizes7-{name}-{eps}-{t}.txt"))
                    for r in rows:
                        assert (r["case"], r["eps"], r["threads"]) == (name, eps, t)
                        builds.add(r["build"])
                        k = (name, eps)
                        assert seen.setdefault(k, r["inputs"]) == r["inputs"]
                        if r["arm"] == "m4":
                            stable = r["plans"], r["hashes"], r["diagnostic"]
                            assert seen.setdefault(k + ("m4",), stable) == stable
                        print(json.dumps(r, separators=(",", ":")), file=out)
                    print(name, eps, t, summary(rows))
    assert len(builds) == 1
    print(builds)


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "worker":
        worker(sys.argv[2], float(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]))
    elif mode == "audit":
        audit()
    else:
        series(mode.split(","), list(map(int, sys.argv[2:])))
