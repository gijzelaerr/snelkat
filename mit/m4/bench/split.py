# SPDX-License-Identifier: MIT
"""Round 3 curved call attribution. Run via safe.py from mit/m4."""

import argparse
import ctypes
import hashlib
import json
import platform
import runpy
import tempfile
from collections import Counter
from pathlib import Path
from time import perf_counter_ns
from types import SimpleNamespace
from unittest.mock import patch

from bench.inner import pin
from bench.instrument import ROOT, STAGES


def combined(parts):
    return hashlib.sha256(json.dumps(parts, separators=(",", ":")).encode()).hexdigest()


def fixtures(edge, run):
    args = argparse.Namespace(
        start=0,
        stop=4 if edge else 16384,
        tile_rows=2 if edge else 1024,
        block=4 if edge else 8,
        field=0,
        dd=0,
        column="DATA",
    )
    with tempfile.TemporaryDirectory(dir="target") as scratch:
        ms = Path(scratch) / "fixture.ms"
        run.synthetic(
            ms,
            args.stop,
            8,
            args.tile_rows,
            Path("../../tests/data/msv2-edge") if edge else None,
        )
        return [data for _, _, data in run.tiles(ms, args)]


def narrower(block):
    """Share row/channel shapes and active |w| bounds. Keep both signed extremes too."""
    import numpy as np

    w = block["wgt"]
    live = np.flatnonzero(w)
    depth = (block["uvw"][:, 2, None] * block["freq"]).ravel()[live]
    keep = [depth.argmin(), depth.argmax(), abs(depth).argmin(), abs(depth).argmax()]
    thin = np.zeros_like(w)
    ix = np.union1d(live[::8], live[keep])
    thin.flat[ix] = w.flat[ix]
    return thin


def read_stages(fn):
    parts = {key: fn(i) for i, key in enumerate(STAGES)}
    parts["prepare"] -= parts["nodes"] + parts["field"]
    if (
        min(parts.values()) < 0
        or min(parts["field"], parts["apply"], parts["fft"]) == 0
    ):
        raise ValueError("missing or overlapping phase")
    return parts


def measure(run, arm, api, data, n, eps, read, expected):
    import numpy as np

    inputs = []
    for raw in data:
        block = raw.copy()
        block["vis"] = block["vis"].astype("c8" if eps == 1e-4 else "c16")
        block["wgt"] = block["wgt"].astype("f4" if eps == 1e-4 else "f8")
        inputs.append(block)
    digest = combined(
        [
            [run.gates.digest(b[k]) for k in ("vis", "uvw", "freq", "wgt")]
            for b in inputs
        ]
    )
    if digest != expected["input_hash"]:
        raise ValueError(f"round 3 input mismatch {digest}")
    records = []
    plans = {}
    for rep in range(6):
        totals = {key: Counter() for key in "DV"}
        hashes = []
        for i, block in enumerate(inputs):
            kw = {k: block[k] for k in ("uvw", "freq", "wgt")}
            kw.update(
                pixsize_x=2e-4,
                pixsize_y=2e-4,
                epsilon=eps,
                flip_v=True,
                flip_w=True,
                return_info=True,
            )
            values = []
            for key in "DV":
                if key == "D":
                    fn = api.vis2dirty
                    params = {**kw, "npix_x": n, "npix_y": n, "vis": block["vis"]}
                else:
                    fn = api.dirty2vis
                    params = {**kw, "dirty": values[0]}
                start = perf_counter_ns()
                output, plan = fn(**params)
                elapsed = perf_counter_ns() - start
                t = totals[key]
                t["wall"] += elapsed
                if read:
                    parts = read_stages(read)
                    t.update(parts)
                    t["other"] += elapsed - sum(parts.values())
                if (
                    plans.setdefault((i, key), plan) != plan
                    or not np.isfinite(output).all()
                ):
                    raise ValueError("drift or nonfinite output")
                values.append(output)
                if arm == "wheel":
                    probes(block, plan, fn, params, t, output, rep)
            hashes.append([run.gates.digest(x) for x in values])
        digest_out = combined(hashes)
        if digest_out != expected["output_hash"]:
            raise ValueError(f"round 3 output mismatch {arm} {eps} {digest_out}")
        records.append(totals)
        yield None  # One complete pass. Switch arms outside every timed region.
    distinct = sorted(
        {(p["supp"], p["nu"], p["nv"], p["nplanes"]) for p in plans.values()}
    )
    yield {
        "arm": arm,
        "input": digest,
        "output": digest_out,
        "calls": len(data),
        "active": sum(p["nvis"] for (i, k), p in plans.items() if k == "D"),
        "plans": distinct,
        "ns": records,
    }


def probes(block, plan, fn, params, t, output, rep):
    import numpy as np

    fixed = (plan["kernel_index"], plan["nu"], plan["nv"])
    thin = narrower(block)
    cases = {"forced": block["wgt"], "thin": thin, "zero": np.zeros_like(thin)}
    for label in reversed(cases) if rep % 2 else cases:
        p = {**params, "kernel": fixed, "wgt": cases[label]}
        start = perf_counter_ns()
        result, actual = fn(**p)
        t[label] += perf_counter_ns() - start
        if label == "forced":
            if plan != actual or result.tobytes() != output.tobytes():
                raise ValueError("forced call differs from automatic")
        elif label == "thin":
            if actual != {**plan, "nvis": np.count_nonzero(thin)}:
                raise ValueError(f"changed thin plan {actual} vs {plan}")
            t["thin_active"] += actual["nvis"]
        elif actual["nvis"] or result.any():
            raise ValueError("invalid empty control")


def instrumented():
    # The local ctypes adapter resolves its DLL relative to its own directory.
    # Bind a second instance of the standalone Python API to that adapter
    # at import time only. Leave the normal M4 and snel modules alone.
    adapter = SimpleNamespace(**runpy.run_path(str(ROOT / "_core.py")))
    with patch.dict("sys.modules", {"_core": adapter}):
        api = SimpleNamespace(**runpy.run_path("core_wgridder.py"))
    if adapter.experiment("simd", 1) != 1:
        raise ValueError("invalid timer worker count")
    read = ctypes.CDLL(str(adapter.LIBRARY)).r4_read
    read.argtypes = [ctypes.c_size_t]
    read.restype = ctypes.c_uint64
    return api, read


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cpu", type=int, required=True)
    parser.add_argument("arm", choices=("wheel", "simd", "timers", "interleaved"))
    args = parser.parse_args()
    pin(args.cpu)
    from bench import run

    if run.snel.__version__ != "0.7.0" or run._core.experiment("simd", 1) != 1:
        raise ValueError("invalid backend or worker count")
    arms = {"wheel": (run.wheel, None), "simd": (run.candidate, None)}
    if args.arm in ("timers", "interleaved"):
        arms["timers"] = instrumented()
    if args.arm != "interleaved":
        arms = {args.arm: arms[args.arm]}
    with Path("bench/glacier.txt").open(encoding="utf8") as f:
        historical = [json.loads(line) for line in f if not line.startswith("#")]
    for edge in (False, True):
        name = "edge-r3" if edge else "size-r3"
        data = fixtures(edge, run)
        for eps in (1e-4, 1e-6):
            previous = next(
                r
                for r in historical
                if r["run"] == name and r["threads"] == 1 and r["epsilon"] == eps
            )
            streams = {}
            for arm, (api, read) in arms.items():
                ref = previous["arms"][int(arm != "wheel")]
                if ref["backend"] != api.backend():
                    raise ValueError(f"unexpected backend {api.backend()}")
                streams[arm] = measure(
                    run, arm, api, data, 32 if edge else 64, eps, read, ref
                )
            for rep in range(6):
                for arm in streams if rep % 2 == 0 else reversed(streams):
                    if next(streams[arm]) is not None:
                        raise ValueError("unexpected pass count")
            for arm, stream in streams.items():
                result = next(stream)
                result.update(
                    host=platform.node(),
                    cpu=args.cpu,
                    indicative=True,
                    run=name,
                    epsilon=eps,
                    backend=arms[arm][0].backend(),
                    series=args.arm,
                )
                print(
                    json.dumps(result, allow_nan=False, separators=(",", ":")),
                    flush=True,
                )


if __name__ == "__main__":
    main()
