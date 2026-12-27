# SPDX-License-Identifier: MIT
"""Compare two release extensions on the W1 MS. Run under heavy_lock.

python research/results/msw-speed/bench.py BASE.pyd NEW.pyd

One process per arm. A fresh copy of the same input for every process.
Use TEMP/TMP (or TMPDIR) for the temporary tree. Requires Python 3.11+
and psutil for the process I/O counters on Windows.
"""

import hashlib
import importlib.machinery
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from statistics import median
from time import perf_counter, process_time

ROOT = Path(__file__).resolve().parents[3]
NROW, NCHAN, CHUNK = 16_384, 1024, 3227
SEED = 20261227


def load(path):
    sys.path[:0] = [str(ROOT / "python"), str(ROOT / "examples")]
    import snel

    loader = importlib.machinery.ExtensionFileLoader("snel._core", str(path))
    spec = importlib.util.spec_from_file_location(loader.name, path, loader=loader)
    module = importlib.util.module_from_spec(spec)
    sys.modules[loader.name] = snel._core = module
    loader.exec_module(module)
    from snel import core

    if not path.samefile(core.extension().__file__):
        raise RuntimeError(f"did not load {path}")


def digest(ms):
    """All files under MAIN including subtables, lock and unused tile bytes."""
    h = hashlib.sha256()
    paths = sorted(p for p in ms.rglob("*") if p.is_file())
    for p in paths:
        h.update(p.relative_to(ms).as_posix().encode() + b"\0")
        with p.open("rb") as f:
            h.update(hashlib.file_digest(f, "sha256").digest())
    return len(paths), h.hexdigest()


def run(extension, root):
    load(extension)
    import numpy as np
    from snel import core_writeback

    if sys.platform == "win32":
        import psutil

        process = psutil.Process()

        def counters():
            io = process.io_counters()
            return {
                "writes": io.write_count,
                "bytes": io.write_bytes,
                "faults": process.memory_info().num_page_faults,
            }
    else:

        def counters():
            return {}

    rng = np.random.default_rng(SEED)
    with tempfile.TemporaryDirectory(dir=root) as work:
        ms = shutil.copytree(root / "source.ms", Path(work) / "run.ms")
        rounds = []
        for _ in range(2):
            # Materialise the inputs before timing as in apply_jones.
            shape = (NROW, NCHAN, 4)
            data = rng.standard_normal((*shape, 2), np.float32).view(np.complex64)
            data = data.reshape(shape)
            flags = rng.random(shape, dtype=np.float32) < 0.63
            corrected = flag = cpu = 0.0
            with core_writeback.WriteBack(ms, stage="selfcal") as w:
                fresh = w.ensure_column("CORRECTED_DATA", init="deferred")
                before = counters()
                for start, n in w.chunks(CHUNK):
                    t0, c0 = perf_counter(), process_time()
                    w.write("CORRECTED_DATA", start, data[start : start + n])
                    t1 = perf_counter()
                    w.write_flags(start, flags[start : start + n])
                    corrected += t1 - t0
                    flag += perf_counter() - t1
                    cpu += process_time() - c0
                counts = {k: v - before[k] for k, v in counters().items()}
                if fresh:
                    w.initialised("CORRECTED_DATA")
            rounds.append(
                {
                    "corrected": corrected,
                    "flag": flag,
                    "cpu": cpu,
                    "files": digest(ms),
                    "counts": counts,
                }
            )
            del data, flags
    print(json.dumps(rounds))


def main(base, new):
    start = perf_counter()
    if base.samefile(new):
        raise ValueError("provide separate old and new extensions")
    load(base)
    from w1_writeback import make_ms

    print("Rayon threads", os.environ.get("RAYON_NUM_THREADS"), flush=True)
    results = {"A": [], "B": []}
    reference = None
    with tempfile.TemporaryDirectory(prefix="msw-") as work:
        make_ms(Path(work) / "source.ms", NROW, NCHAN, flag="tiled", nant=64)
        for order in ("AB", "BA", "AB"):
            for arm in order:
                ext = base if arm == "A" else new
                raw = subprocess.check_output(
                    [sys.executable, __file__, "--run", ext, work], text=True
                )
                rounds = json.loads(raw)
                files = [r["files"] for r in rounds]
                if reference is None:
                    reference = files
                    print("MS trees by round", files, flush=True)
                if files != reference:
                    raise ValueError(f"{arm} MS files differ: {files}")
                stats = {
                    k: sum(r[k] for r in rounds) for k in ("corrected", "flag", "cpu")
                }
                stats["wall"] = stats["corrected"] + stats["flag"]
                results[arm].append(stats)
                print(arm, json.dumps(stats), [r["counts"] for r in rounds], flush=True)
    for key in results["A"][0]:
        a, b = ([s[key] for s in results[arm]] for arm in "AB")
        paired = median(100 * (x - y) / x for x, y in zip(a, b))
        print(
            f"{key}: A {median(a):.6f} s, B {median(b):.6f} s, paired saved {paired:.2f}%"
        )
    print(f"Total {perf_counter() - start:.2f} s")


if __name__ == "__main__":
    if sys.argv[1] == "--run":
        run(Path(sys.argv[2]), Path(sys.argv[3]))
    else:
        main(*(Path(arg).resolve() for arg in sys.argv[1:]))
