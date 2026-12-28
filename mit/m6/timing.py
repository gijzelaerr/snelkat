# SPDX-License-Identifier: MIT
"""Indicative interleaved wall times for identical synthetic public API calls."""

import sys
from pathlib import Path
from statistics import median
from time import perf_counter_ns


def compare(label, operation, args):
    def run(api):
        return getattr(api, operation)(*args)

    def outputs(api):
        result = run(api)
        if operation == "imaging_weights":
            return (
                result["weights"],
                result["grid"],
                np.array(list(result["sums"].values())),
            )
        return result

    for got, ref in zip(outputs(candidate), outputs(wheel), strict=True):
        bytes_equal(label, got, ref)

    samples = {"M6": [], "0.7.0": []}
    methods = [("M6", candidate), ("0.7.0", wheel)]
    for i in range(14):
        for name, api in methods[:: 1 if i % 2 == 0 else -1]:
            start = perf_counter_ns()
            result = run(api)
            elapsed = perf_counter_ns() - start
            del result
            if i >= 2:
                samples[name].append(elapsed / 1e6)
    print(label, "outputs matched, milliseconds")
    for name, times in samples.items():
        print(
            name,
            "median",
            round(median(times), 3),
            "repeats",
            [round(t, 3) for t in times],
        )


def main():
    rng = np.random.default_rng(263)
    shape = (4096, 128)
    uvw = rng.uniform(-2500, 2500, (shape[0], 3))
    wave = np.linspace(0.18, 0.35, shape[1])
    weights = rng.uniform(0.1, 1, shape).astype("f4")
    selected = np.ones(shape[0], "u1")
    compare("Briggs default", "imaging_weights", (uvw, wave, weights, selected))
    corr = (*shape, 4)
    data = rng.standard_normal((*corr, 2), dtype="f4").view("c8").reshape(corr)
    q = rng.uniform(0.1, 1, corr).astype("f4")
    flags = (rng.random(corr) < 0.1).astype("u1")
    compare("Stokes I", "stokes_i", (data, q, flags))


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
