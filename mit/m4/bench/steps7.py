# SPDX-License-Identifier: MIT
"""Test 2 attribution. Use a saved release library for each cumulative step."""

import json
import statistics
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np

# Local, isolated snapshot of our own Python bridge and release library.
step = int(sys.argv[1])
sys.path.insert(0, str(Path(f"target/step7-{step}").resolve()))
import _core
import gates
from bench.inner import positions
from bench.run import candidate, peak_rss, roundtrip


def measure(n, workers):
    raw = positions(SimpleNamespace(ms=None, angles=64))
    inputs = {
        "uvw": raw[:, :3].copy(),
        "freq": np.array([299792458.0]),
        "vis": (raw[:, 3] + 1j * raw[:, 4]).astype("c8")[:, None],
        "wgt": None,
    }
    assert _core.experiment("simd", workers) == workers
    seconds = []
    for i in range(4):
        cpu = time.process_time()
        result, plans, times = roundtrip(candidate, inputs, n, 0.02048 / n, 1e-4)
        cpu = time.process_time() - cpu
        hashes = [gates.digest(x) for x in result.values()]
        del result
        if i == 0:
            warm = hashes, plans
        assert warm == (hashes, plans)
        seconds.append([*times, cpu])
    row = {
        "step": step,
        "workers": workers,
        "n": n,
        "nvis": len(raw),
        "seconds": seconds,
        "hashes": hashes,
        "plans": plans,
        "peak": peak_rss(),
        "diag": _core.diagnostics(),
        "ms": [round(1000 * statistics.median(t), 3) for t in zip(*seconds[1:])],
    }
    dest = Path(f"target/step7-{step}-{workers}-{n}.json")
    if step:
        before = json.loads(Path(f"target/step7-0-{workers}-{n}.json").read_text())
        assert before["hashes"] == hashes and before["plans"] == plans
    dest.write_text(json.dumps(row))
    print(step, workers, n, row["ms"], flush=True)


if __name__ == "__main__":
    for pixels in (1024, 4096):
        measure(pixels, 4)
