# SPDX-License-Identifier: MIT
"""Indicative interleaved wall times for identical synthetic public API calls."""

import os
import sys
from pathlib import Path
from statistics import median
from time import perf_counter_ns


def compare(label, operation, args, *, repeats=12, warmups=2, **kwargs):
    def run(api):
        return getattr(api, operation)(*args, **kwargs)

    def outputs(api):
        result = run(api)
        if operation == "imaging_weights":
            return (
                result["weights"],
                np.array(list(result["sums"].values())),
                *([result["grid"]] if "grid" in result else []),
            )
        return result

    def verify():
        for got, ref in zip(outputs(candidate), outputs(wheel), strict=True):
            # Bound the temporary byte copies on a 387 MB grid.
            assert got.shape == ref.shape and got.dtype == ref.dtype
            a, b = got.ravel(), ref.ravel()
            for start in range(0, a.size, 1048576):
                block = slice(start, start + 1048576)
                bytes_equal(f"{label} offset {start}", a[block], b[block])

    verify()

    samples = {"M6": [], "0.7.0": []}
    methods = [("M6", candidate), ("0.7.0", wheel)]
    for i in range(warmups + repeats):
        for name, api in methods[:: 1 if i % 2 == 0 else -1]:
            start = perf_counter_ns()
            result = run(api)
            elapsed = perf_counter_ns() - start
            del result
            if i >= warmups:
                samples[name].append(elapsed / 1e6)
    return samples


def report(label, operation, args):
    samples = compare(label, operation, args)
    print(label, "outputs matched, milliseconds")
    for name, times in samples.items():
        print(
            name,
            "median",
            round(median(times), 3),
            "repeats",
            [round(t, 3) for t in times],
        )


def grids(mode):
    """Run once per process so Rayon sees the requested pool at startup."""
    threads = int(os.environ["RAYON_NUM_THREADS"])
    rng = np.random.default_rng(263)
    shape = (20000, 64)
    args = (
        rng.uniform(-2500, 2500, (shape[0], 3)),
        np.linspace(0.18, 0.35, shape[1]),
        rng.uniform(0.1, 1, shape).astype("f4"),
        np.ones(shape[0], "u1"),
    )
    if mode == "compact":
        args[0][:] *= 0.04
    print(
        "| Threads | Side | Rank size | Return grid | M6 ms | 0.7.0 ms | M6 repeats | 0.7.0 repeats |"
    )
    print("|---:|---:|---:|---|---:|---:|---|---|")
    cases = (
        [(9832, size, grid) for size in (0, 16) for grid in (False, True)]
        if mode != "grids"
        else [(side, size, True) for side in (616, 4916, 9832) for size in (0, 16, 64)]
    )
    for side, size, grid in cases:
        times = compare(
            f"{side}/{size}",
            "imaging_weights",
            args,
            width=side,
            height=side,
            rank_filter=(3, size) if size else None,
            return_grid=grid,
            warmups=1,
            repeats=3,
        )
        measurements = [f"{median(t):.3f}" for t in times.values()]
        measurements.extend(", ".join(f"{x:.3f}" for x in t) for t in times.values())
        print(
            f"| {threads} | {side} | {size or 'off'} | {grid} | "
            + " | ".join(measurements)
            + " |",
            flush=True,
        )


def main():
    if sys.argv[1:] in (["grids"], ["diagnose"], ["compact"]):
        grids(sys.argv[1])
        return
    rng = np.random.default_rng(263)
    shape = (4096, 128)
    uvw = rng.uniform(-2500, 2500, (shape[0], 3))
    wave = np.linspace(0.18, 0.35, shape[1])
    weights = rng.uniform(0.1, 1, shape).astype("f4")
    selected = np.ones(shape[0], "u1")
    report("Briggs default", "imaging_weights", (uvw, wave, weights, selected))
    corr = (*shape, 4)
    data = rng.standard_normal((*corr, 2), dtype="f4").view("c8").reshape(corr)
    q = rng.uniform(0.1, 1, corr).astype("f4")
    flags = (rng.random(corr) < 0.1).astype("u1")
    report("Stokes I", "stokes_i", (data, q, flags))


if __name__ == "__main__":
    try:
        import numpy as np
        from snel import core_weights as wheel

        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        from m6 import core_weights as candidate
        from m6.replay import bytes_equal

        main()
    except BaseException as exc:  # noqa: BLE001 - no tracebacks in the wheel environment
        print(type(exc).__name__, str(exc))
        sys.exit(1)
