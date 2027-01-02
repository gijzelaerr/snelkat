# SPDX-License-Identifier: MIT
"""Public calls only. Launch through safe.py in a fresh process per pool size."""

import json
import os
import platform
import sys
from pathlib import Path
from time import perf_counter_ns, process_time_ns
from types import SimpleNamespace

import gates
import numpy as np
import snel
from bench.inner import positions
from snel import core_wgridder as wheel

COUNT = 1032192
SETTINGS = [(1024, 32), (1024, 64), (4096, 32), (4096, 64)]


def fixture():
    raw = positions(SimpleNamespace(ms=None, angles=64))
    assert len(raw) == COUNT
    return raw


def kwargs(raw, size, bits):
    vis = (raw[:, 3] + 1j * raw[:, 4]).astype("c8" if bits == 32 else "c16")
    return {
        "uvw": raw[:, :3].copy(),
        "freq": np.array([299792458.0]),
        "vis": vis[:, None],
        "wgt": None,
        "pixsize_x": 0.02048 / size,
        "pixsize_y": 0.02048 / size,
        "epsilon": 1e-4 if bits == 32 else 1e-6,
        "flip_v": True,
        "flip_w": True,
        "return_info": True,
    }


def prior(arm, size, bits):
    for line in Path("bench/full5.txt").read_text().splitlines()[1:]:
        row = json.loads(line)
        if (row["arm"], row["n"], row["eps"]) == (
            arm,
            size,
            1e-4 if bits == 32 else 1e-6,
        ):
            return row
    raise ValueError("missing baseline")


def fingerprints(kw):
    return [gates.digest(kw[k]) for k in ("uvw", "freq", "vis")]


def emit(**fields):
    print(
        json.dumps(
            dict(host=platform.node(), indicative=True, **fields),
            allow_nan=False,
            separators=(",", ":"),
        ),
        flush=True,
    )


def probe(raw, size, bits, workers, repeats, controls):
    old = prior("wheel", size, bits)
    p = old["plans"][0]
    assert old["plans"][1] == p
    # Keep geometry extrema and original relative order in the low-count arm.
    w = np.abs(raw[:, 2])
    sub = np.unique(np.r_[np.arange(0, COUNT, 8), w.argmin(), w.argmax()])
    seen = {}
    variants = ["force", "thin", "twice", "narrow", "wide", "crop", "accuracy"]
    if controls:
        variants = ["crop_low", "crop_mid", "crop_high"]
        checks = []
        uvw = raw[:, :3].copy()
        for _ in range(6):
            start = perf_counter_ns()
            wheel.check_uvw(uvw)
            checks.append(perf_counter_ns() - start)
        emit(arm="checks", workers=workers, size=size, bits=bits, ns=checks)
    for rep in range(repeats):
        order = variants if rep % 2 == 0 else variants[::-1]
        cases = (["warm"] if rep == 0 else []) + ["base", *order, "end"]
        if controls:
            cases = ["empty", *order, "positive"]
        for case in cases:
            n = size // 2 if case.startswith("crop") else size
            data = raw[sub] if case == "thin" else raw
            if case == "empty":
                data = raw[:0]
            kw = kwargs(data, size, bits)
            if case == "twice":
                for k in ("uvw", "vis"):
                    kw[k] = np.concatenate([kw[k], kw[k]])
            if case in ("narrow", "wide"):
                kw["uvw"][:, 2] *= 0.01 if case == "narrow" else 2.5
            if case == "positive":
                kw["uvw"][:, 2] = w
            if case.startswith("crop_"):
                kw["uvw"][:, 2] *= {"crop_low": 0.01, "crop_mid": 4, "crop_high": 10}[
                    case
                ]
            if case == "accuracy":
                kw["epsilon"] = 1e-5 if bits == 32 else 1e-4
            elif case in variants:
                kw["kernel"] = (p["kernel_index"], p["nu"], p["nv"])
            inputs = fingerprints(kw)
            if not controls and case not in ("thin", "twice", "wide", "narrow"):
                assert inputs == old["inputs"]
            vis = kw.pop("vis")
            start_cpu = process_time_ns()
            start = perf_counter_ns()
            d, di = wheel.vis2dirty(**kw, vis=vis, npix_x=n, npix_y=n)
            mid = perf_counter_ns()
            mid_cpu = process_time_ns()
            v, vi = wheel.dirty2vis(**kw, dirty=d)
            end = perf_counter_ns()
            end_cpu = process_time_ns()
            assert di == vi and di["nvis"] == len(vis)
            assert np.isfinite(d).all() and np.isfinite(v).all()
            hashes = [gates.digest(a) for a in (d, v)]
            emit(
                arm="wheel",
                workers=workers,
                size=size,
                bits=bits,
                n=n,
                eps=kw["epsilon"],
                rep=rep,
                case=case,
                plan=di,
                inputs=inputs,
                hashes=hashes,
                ns=[mid - start, end - mid],
                cpu=[mid_cpu - start_cpu, end_cpu - mid_cpu],
            )
            assert seen.setdefault(case, hashes) == hashes
            if case in ("base", "warm", "end", "force"):
                assert di == p
                assert hashes == seen["warm"]
                if workers == 4:
                    assert hashes == old["hashes"]
            del d, v


if __name__ == "__main__":
    assert snel.__version__ == "0.7.0"
    pool = int(os.environ["RAYON_NUM_THREADS"])
    assert pool in (1, 4)
    raw = fixture()
    for size, bits in SETTINGS[int(sys.argv[1]) : int(sys.argv[2])]:
        probe(raw, size, bits, pool, int(sys.argv[3]), sys.argv[4:] == ["--controls"])
