# SPDX-License-Identifier: MIT
"""Paired W1-size solves and synthetic bandpass repairs on the same host."""

import sys
from pathlib import Path
from statistics import median
from time import perf_counter_ns

import numpy as np

sys.tracebacklimit = 0
sys.path.insert(0, str(Path(__file__).resolve().parent))

from compare import same

SEED = 27713


def inputs():
    rng = np.random.default_rng(SEED)
    shape = (2, 4096, 64, 2)
    gains = rng.standard_normal((*shape, 2), dtype=np.float32).view("c8").reshape(shape)
    flags = rng.random(shape) < 0.12
    yield "fill_gaps", "2x4096x64x2, p=.12", (gains, flags, 3), {}, 3

    p, q = (np.tile(x, 2) for x in np.triu_indices(6, 1))
    bins = np.repeat(np.arange(2), 15)
    model = np.zeros((30, 16, 4), "c8")
    model[..., (0, 3)] = 1
    z = rng.normal(size=(6, 16, 2)) + 1j * rng.normal(size=(6, 16, 2))
    data = model.copy()
    data[..., (0, 3)] = z[p] * z[q].conj()
    mask = np.zeros_like(model, bool)
    mask[:, [0, 4, 5, 8, 9, 10, 15]] = True
    pos = np.column_stack((np.arange(6) * 100.0, np.zeros((6, 2))))
    args = data, model, np.ones(data.shape, "f4"), mask, np.zeros(30, bool), p, q, bins
    options = {
        "nant": 6,
        "positions": pos,
        "minblperant": 3,
        "minsnr": 0.0,
        "fillgaps": 2,
    }
    yield "solve", "30x16x4, 2 bins", args, options, 15


def bench(**implementations):
    for method, desc, args, options, count in inputs():
        cases = list(implementations)
        funcs = {
            name: getattr(module, method) for name, module in implementations.items()
        }
        samples = {name: [] for name in cases}
        before = [a.tobytes() for a in args if isinstance(a, np.ndarray)]
        ref = None
        for name in cases:
            result = funcs[name](*args, **options)
            if method == "solve":
                result = (
                    result.gains,
                    result.flags,
                    result.filled,
                    result.snr,
                    result.err,
                )
            if ref is None:
                ref = result
            else:
                for a, b in zip(result, ref, strict=True):
                    same(method, a, b)
            funcs[name](*args, **options)
        for i in range(11):
            for name in cases if i % 2 == 0 else reversed(cases):
                call = funcs[name]
                start = perf_counter_ns()
                for _ in range(count):
                    call(*args, **options)
                samples[name].append((perf_counter_ns() - start) / count / 1e6)
        assert before == [a.tobytes() for a in args if isinstance(a, np.ndarray)]
        for name, t in samples.items():
            print(
                method,
                desc,
                name,
                "ms/call median",
                round(median(t), 4),
                "range",
                round(min(t), 4),
                round(max(t), 4),
                f"11 x {count}",
            )


if __name__ == "__main__":
    sys.tracebacklimit = 0
    try:
        from snel import cal_bandpass

        from python.snel import cal_bandpass as candidate

        bench(wheel=cal_bandpass, m13=candidate)
    except BaseException as exc:  # noqa: BLE001 - no installed source in errors
        print(type(exc).__name__, str(exc))
        sys.exit(1)
