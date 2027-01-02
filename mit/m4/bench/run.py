# SPDX-License-Identifier: MIT
"""Matched round trips. Launch from mit/m4 with safe.py, see README.md."""

import argparse
import ctypes
import json
import os
import platform
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import _core
import core_wgridder as candidate
import gates
import numpy as np
import snel
from snel import core_ms, core_weights
from snel import core_wgridder as wheel


def synthetic(path, rows, channels, tile, edge):
    """Test-only MS writer. No table under the supplied path is modified."""
    from snel import core_ms_write as w

    rng = np.random.default_rng(259)
    shape = (rows, channels, 4)
    data = (rng.normal(size=shape) + 1j * rng.normal(size=shape)).astype("c8")
    uvw = rng.uniform(-500, 500, (rows, 3))
    flags = rng.random(shape) < 0.04
    weight = rng.uniform(0.2, 1, shape).astype("f4")
    if edge:
        with core_ms.open_table(edge / "t05-tcellsm") as t:
            if rows != t.nrows:
                raise ValueError("edge row count must match the fixture")
            for i in range(rows):
                cell = t.getcol("F32", i, 1)[0].flatten()
                uvw[i] = 100 * np.resize(cell, 3)
                data[i] = np.resize(cell, (channels, 8)).view("c8")
                weight[i] = np.resize(abs(cell), shape[1:])
                flags[i] = np.resize(cell < -1, shape[1:])
    cols = [
        w.makearrcoldesc("DATA", 0j, shape=shape[1:], valuetype="complex"),
        w.makearrcoldesc("WEIGHT_SPECTRUM", 0.0, shape=shape[1:], valuetype="float"),
        w.makearrcoldesc("FLAG", False, shape=shape[1:]),
    ]
    managers = {
        f"*{k}": {
            "TYPE": "TiledColumnStMan",
            "NAME": f"tile{k}",
            "COLUMNS": [col["name"]],
            "SPEC": {"DEFAULTTILESHAPE": [4, channels, tile]},
        }
        for k, col in enumerate(cols, 1)
    }
    zero = np.zeros(rows, "i4")
    with w.default_ms(path, cols, managers) as table:
        table.addrows(rows)
        for name, array in {
            "DATA": data,
            "UVW": uvw,
            "FLAG": flags,
            "WEIGHT_SPECTRUM": weight,
            "ANTENNA1": zero,
            "ANTENNA2": zero + 1,
            "FIELD_ID": zero,
            "DATA_DESC_ID": zero,
            "FLAG_ROW": np.zeros(rows, bool),
        }.items():
            table.putcol(name, array)
    for name, fields in (
        ("SPECTRAL_WINDOW", {"CHAN_FREQ": np.linspace(0.9e9, 1.2e9, channels)}),
        ("DATA_DESCRIPTION", {"SPECTRAL_WINDOW_ID": 0, "POLARIZATION_ID": 0}),
        ("POLARIZATION", {"CORR_TYPE": np.arange(9, 13, dtype="i4")}),
    ):
        with w.table(str(path / name), readonly=False) as t:
            t.addrows(1)
            for col, value in fields.items():
                t.putcell(col, 0, value)


def tiles(ms, args):
    with core_ms.open_table(ms / "DATA_DESCRIPTION") as t:
        spw = int(t.getcol("SPECTRAL_WINDOW_ID", args.dd, 1)[0])
        pol = int(t.getcol("POLARIZATION_ID", args.dd, 1)[0])
    with core_ms.open_table(ms / "POLARIZATION") as t:
        if tuple(t.getcol("CORR_TYPE", pol, 1)[0]) != (9, 10, 11, 12):
            raise ValueError("requires XX, XY, YX, YY")
    with core_ms.open_table(ms / "SPECTRAL_WINDOW") as t:
        freq = t.getcol("CHAN_FREQ", spw, 1)[0]
    with core_ms.open_table(ms) as t:
        if not 0 <= args.start < args.stop <= t.nrows:
            raise ValueError("invalid row interval")
        for start in range(args.start, args.stop, args.tile_rows):
            count = min(args.tile_rows, args.stop - start)

            def get(name, start=start, count=count):
                return t.getcol(name, start, count)

            matches = get("DATA_DESC_ID") == args.dd
            if not matches.any():
                continue
            selected = np.flatnonzero(matches)
            live = (
                matches
                & (get("FIELD_ID") == args.field)
                & (get("ANTENNA1") != get("ANTENNA2"))
                & ~get("FLAG_ROW").astype(bool)
            )
            u = get("UVW").astype("f8")
            live &= np.isfinite(u).all(axis=1)
            u[~live] = 0
            # Different data descriptions may have incompatible cell shapes.
            # Keep the imager's row tile, selecting DD before array decoding.
            u = u[matches]
            live = live[matches]
            for lo in range(0, len(freq), args.block):
                cut = slice(lo, min(lo + args.block, len(freq)))

                def read(name, start=start, count=count, cut=cut, selected=selected):
                    if len(selected) != count:
                        return t.getcol_rows(name, start + selected, chans=cut)
                    return t.getcol(name, start, count, chans=cut)

                data = read(args.column)
                flags = read("FLAG").astype(bool)
                if "WEIGHT_SPECTRUM" in t.columns:
                    w = read("WEIGHT_SPECTRUM")
                else:
                    w = np.broadcast_to(
                        read("WEIGHT", cut=None)[:, None, :], data.shape
                    ).copy()
                z, a = core_weights.stokes_i(data, w, flags)
                a[~live] = 0
                z[(a == 0) & ~np.isfinite(z)] = 0
                order = np.argsort(freq[cut], kind="stable")
                yield (
                    start,
                    lo,
                    {
                        "uvw": u,
                        "freq": freq[cut][order].astype("f8"),
                        "vis": np.ascontiguousarray(z[:, order]),
                        "wgt": np.ascontiguousarray(a[:, order]),
                    },
                )


def peak_rss():
    if sys.platform == "win32":

        class Counters(ctypes.Structure):
            _fields_ = [
                ("size", ctypes.c_uint32),
                ("faults", ctypes.c_uint32),
                ("peak", ctypes.c_size_t),
                ("other", ctypes.c_size_t * 7),
            ]

        c = Counters()
        if not ctypes.windll.psapi.GetProcessMemoryInfo(
            ctypes.c_void_p(-1), ctypes.byref(c), ctypes.sizeof(c)
        ):
            raise ctypes.WinError()
        return c.peak
    import resource

    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (
        1 if sys.platform == "darwin" else 1024
    )


def roundtrip(api, inputs, n, cell, eps):
    kw = {
        "uvw": inputs["uvw"],
        "freq": inputs["freq"],
        "wgt": inputs["wgt"],
        "pixsize_x": cell,
        "pixsize_y": cell,
        "epsilon": eps,
        "flip_v": True,
        "flip_w": True,
        "return_info": True,
    }
    t = time.perf_counter_ns()
    dirty, di = api.vis2dirty(**kw, vis=inputs["vis"], npix_x=n, npix_y=n)
    mid = time.perf_counter_ns()
    vis, vi = api.dirty2vis(**kw, dirty=dirty)
    end = time.perf_counter_ns()
    return {"D": dirty, "V": vis}, [di, vi], [(mid - t) * 1e-9, (end - mid) * 1e-9]


def worker(root, arm, eps, n, cell):
    threads = int(os.environ["RAYON_NUM_THREADS"])
    api = wheel if arm == "wheel" else candidate
    if arm == "simd" and _core.experiment(arm, threads) != threads:
        raise RuntimeError("pool size mismatch")
    records = []
    for warm in (True, False):
        for path in sorted(
            root.glob("*.npz"), key=lambda p: tuple(map(int, p.stem.split("-")))
        ):
            with np.load(path) as f:
                inputs = {key: f[key] for key in ("vis", "uvw", "freq", "wgt")}
                arrays, plans, seconds = roundtrip(api, inputs, n, cell, eps)
                if warm:
                    continue
                errors = {k: gates.error(f[k], a, a.dtype) for k, a in arrays.items()}
                live = [p["nvis"] for p in plans]
                cells = [p["nvis"] * p["supp"] ** 3 for p in plans]
                records.append(
                    {
                        "tile": path.stem,
                        "inputs": [gates.digest(x) for x in inputs.values()],
                        "seconds": seconds,
                        "live": live,
                        "cells": cells,
                        "errors": errors,
                        "plans": plans,
                        "hashes": [gates.digest(a) for a in arrays.values()],
                    }
                )
    wall = sum(sum(r["seconds"]) for r in records)
    active = sum(sum(r["live"]) for r in records)
    updates = sum(sum(r["cells"]) for r in records)
    if not active or not wall:
        raise ValueError("no active timed work")
    return {
        "arm": arm,
        "backend": candidate.backend() if arm == "simd" else wheel.backend(),
        "threads": threads,
        "epsilon": eps,
        "wall": wall,
        "vis_s": active / wall,
        "cells_s": updates / wall,
        "peak_rss": peak_rss(),
        "active": active,
        "updates": updates,
        "max_difference": {
            k: max(r["errors"][k]["peak"] for r in records) for k in "DV"
        },
        "inside": all(
            e[m] is not None and e[m] <= eps
            for r in records
            for e in r["errors"].values()
            for m in ("relative_rms", "relative_peak")
        ),
        "tiles": records,
    }


def run(args):
    if (
        args.pairs < 3
        or min(args.tile_rows, args.block, args.pixels, args.threads) < 1
        or args.cell <= 0
    ):
        raise ValueError("invalid workload or fewer than three pairs")
    with tempfile.TemporaryDirectory(dir="target") as folder:
        root = Path(folder)
        ms = args.ms
        if args.edge or args.synthetic:
            ms = root / "fixture.ms"
            synthetic(
                ms,
                args.stop,
                args.channels,
                args.tile_rows,
                args.ms if args.edge else None,
            )
        for eps in (1e-4, 1e-6):
            refs = []
            for start, lo, inputs in tiles(ms, args):
                inputs["vis"] = inputs["vis"].astype("c8" if eps == 1e-4 else "c16")
                inputs["wgt"] = inputs["wgt"].astype("f4" if eps == 1e-4 else "f8")
                if not all(np.isfinite(a).all() for a in inputs.values()):
                    raise ValueError("nonfinite selected data")
                arrays, plans, seconds = roundtrip(
                    candidate, inputs, args.pixels, args.cell, eps
                )
                if not all(np.isfinite(a).all() for a in arrays.values()):
                    raise ValueError("nonfinite scalar products")
                np.savez(root / f"{start}-{lo}.npz", **inputs, **arrays)
                refs.append(
                    {
                        "start": start,
                        "lo": lo,
                        "seconds": seconds,
                        "plans": plans,
                        "hashes": [gates.digest(a) for a in arrays.values()],
                    }
                )
            for threads in (1, args.threads):
                baseline = {}
                for pair in range(args.pairs):
                    runs = []
                    for arm in ("wheel", "simd"):
                        proc = subprocess.run(
                            [
                                sys.executable,
                                "-I",
                                "-B",
                                "-W",
                                "ignore",
                                "safe.py",
                                "bench/run.py",
                                "worker",
                                str(root),
                                arm,
                                str(eps),
                                str(args.pixels),
                                str(args.cell),
                            ],
                            check=False,
                            capture_output=True,
                            text=True,
                            env=os.environ
                            | {
                                "RAYON_NUM_THREADS": str(threads),
                                "PYTHONWARNINGS": "ignore",
                            },
                        )
                        if proc.returncode:
                            raise RuntimeError(proc.stdout.strip() or "worker failed")
                        result = json.loads(proc.stdout)
                        hashes = [r["hashes"] for r in result["tiles"]]
                        if hashes != baseline.setdefault(arm, hashes):
                            raise ValueError("non-reproducible repeats")
                        runs.append(result)
                    a, b = runs
                    if [(r["inputs"], r["live"]) for r in a["tiles"]] != [
                        (r["inputs"], r["live"]) for r in b["tiles"]
                    ]:
                        raise ValueError("workload mismatch")
                    rate = b["vis_s"] / a["vis_s"]
                    row = {
                        "host": platform.node(),
                        "wheel": snel.__version__,
                        "indicative": bool(
                            args.edge
                            or args.synthetic
                            or platform.node().lower() == "glacier"
                        ),
                        "source": "edge-derived"
                        if args.edge
                        else "synthetic"
                        if args.synthetic
                        else "MS",
                        "options": vars(args),
                        "pair": pair + 1,
                        "threads": threads,
                        "epsilon": eps,
                        "arms": runs,
                        "scalar": refs,
                        "rate_ratio": rate,
                        "meets_pair": rate >= 2 and b["inside"],
                    }
                    print(
                        json.dumps(
                            row, default=str, allow_nan=False, separators=(",", ":")
                        ),
                        flush=True,
                    )


if __name__ == "__main__":
    if snel.__version__ != "0.7.0":
        raise ValueError("requires snelkat 0.7.0")
    if sys.argv[1:2] == ["worker"]:
        print(
            json.dumps(
                worker(
                    Path(sys.argv[2]),
                    sys.argv[3],
                    float(sys.argv[4]),
                    int(sys.argv[5]),
                    float(sys.argv[6]),
                ),
                allow_nan=False,
            )
        )
    else:
        parser = argparse.ArgumentParser()
        parser.add_argument("ms", type=Path)
        parser.add_argument("start", type=int)
        parser.add_argument("stop", type=int)
        parser.add_argument("--column", default="DATA")
        parser.add_argument("--tile-rows", type=int, required=True)
        parser.add_argument("--block", type=int, default=8)
        parser.add_argument("--pixels", type=int, default=128)
        parser.add_argument("--cell", type=float, default=2e-4)
        parser.add_argument("--field", type=int, default=0)
        parser.add_argument("--dd", type=int, default=0)
        parser.add_argument("--pairs", type=int, default=3)
        parser.add_argument(
            "--threads",
            type=int,
            default=getattr(os, "process_cpu_count", os.cpu_count)() or 1,
        )
        demo = parser.add_mutually_exclusive_group()
        demo.add_argument("--edge", action="store_true")
        demo.add_argument("--synthetic", action="store_true")
        parser.add_argument("--channels", type=int, default=8)
        run(parser.parse_args())
