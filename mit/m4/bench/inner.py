# SPDX-License-Identifier: MIT
"""One-plane test 1. Run from mit/m4 via safe.py. See bench/README.md."""

import argparse
import ctypes
import hashlib
import json
import os
import platform
import subprocess
import sys
from pathlib import Path
from statistics import median
from time import perf_counter_ns


def pin(cpu):
    # Before importing either extension or creating any worker threads.
    if cpu < 0:
        raise ValueError("expected a logical CPU number")
    if sys.platform == "win32":
        api = ctypes.windll.kernel32
        process = ctypes.c_void_p(-1)
        mask, system = ctypes.c_size_t(), ctypes.c_size_t()
        if cpu >= 8 * ctypes.sizeof(mask) or not api.SetProcessAffinityMask(
            process, ctypes.c_size_t(1 << cpu)
        ):
            raise ValueError("cannot set processor affinity")
        if not api.GetProcessAffinityMask(
            process, ctypes.byref(mask), ctypes.byref(system)
        ):
            raise ctypes.WinError()
        assert mask.value == 1 << cpu
    else:
        os.sched_setaffinity(0, {cpu})
        assert os.sched_getaffinity(0) == {cpu}
    os.environ["RAYON_NUM_THREADS"] = "1"


def positions(args):
    import numpy as np

    if args.ms:
        from bench.run import tiles

        if args.stop is None:
            raise ValueError("supply --stop with --ms")
        records = []
        for _, _, tile in tiles(args.ms, args):
            z = tile["vis"]
            active = (tile["wgt"] != 0) & (z != 0)
            i, j = np.nonzero(active)
            xyz = tile["uvw"][i] * (tile["freq"][j, None] / 299792458.0)
            records.append(np.column_stack((xyz, z[active].real, z[active].imag)))
        return np.concatenate(records)

    # Project every baseline of a compact core and a sparser outer array.
    rng = np.random.default_rng(259)
    az = rng.uniform(0, 2 * np.pi, 64)
    r = np.sqrt(rng.random(64)) * np.repeat([500.0, 4000.0], [44, 20])
    east, north = r * np.cos(az), r * np.sin(az)
    lat, dec = np.deg2rad([-30.7, -40])
    station = np.column_stack((-north * np.sin(lat), east, north * np.cos(lat)))
    i, j = np.triu_indices(len(station), 1)
    x, y, z = (station[i] - station[j]).T
    h = np.linspace(-np.pi / 3, np.pi / 3, getattr(args, "angles", 32))[:, None]
    q = np.cos(h) * x - np.sin(h) * y
    uvw = np.stack(
        (
            np.sin(h) * x + np.cos(h) * y,
            -np.sin(dec) * q + np.cos(dec) * z,
            np.cos(dec) * q + np.sin(dec) * z,
        ),
        axis=-1,
    )
    ratio = np.linspace(0.9e9, 1.2e9, 8) / 299792458.0
    xyz = (uvw.reshape(-1, 1, 3) * ratio[None, :, None]).reshape(-1, 3)
    return np.column_stack((xyz, rng.normal(size=(len(xyz), 2))))


def ordered(records, cell, plan):
    import numpy as np

    n = plan["nu"]
    if n != plan["nv"] or n % 32:
        raise ValueError("test needs a square plane of whole tiles")
    starts = np.ceil(records[:, :2] * cell * n - plan["supp"] / 2).astype("i8")
    u, v = (starts % n // 32).T
    return records[np.lexsort((records[:, 2], v, u))]


def wheel_call(direction, xyz, vis, sky, freq, eps, cell, kernel):
    """O49/O50, caller-owned buffers. Do not time input or output conversion."""
    import numpy as np
    from snel import _core as extension

    n = len(sky)
    info = np.empty(14)
    opts = list(
        map(float, (n, n, cell, cell, eps, 0, 0, 1.1, 2.6, 0, 0, 0, 0, 0, 1, *kernel))
    )
    suffix = "f32" if sky.dtype == np.float32 else "f64"
    if direction == "gather":
        fn = getattr(extension, "wgridder_dirty2vis_" + suffix)
        result = np.empty_like(vis)
        params = opts, xyz, freq, sky, None, None, result.view(sky.dtype), info
    else:
        fn = getattr(extension, "wgridder_vis2dirty_" + suffix)
        result = np.empty_like(sky)
        params = opts, xyz, freq, vis, None, None, None, result, None, info

    def invoke():
        start = perf_counter_ns()
        status = fn(*params)
        elapsed = perf_counter_ns() - start
        if status:
            raise ValueError(extension.wgridder_last_error())
        return elapsed, tuple(map(int, info[:6])), result

    return invoke


def external(direction, xyz, vis, sky, freq, eps, cell):
    import numpy as np

    auto = wheel_call(direction, xyz, vis, sky, freq, eps, cell, (-1, 0, 0))
    _, plan, reference = auto()
    index, width, nu, nv, planes, count = plan
    if count != len(xyz) or planes not in (0, 1) or width < 1:
        raise ValueError(f"invalid automatic plane {plan}")
    calls = {}
    for stride in (8, 2, 1):
        calls[stride] = wheel_call(
            direction,
            xyz[::stride].copy(),
            vis[::stride].copy(),
            sky,
            freq,
            eps,
            cell,
            (index, nu, nv),
        )
        _, actual, output = calls[stride]()
        if actual != (*plan[:5], len(xyz[::stride])) or not np.isfinite(output).all():
            raise ValueError(f"invalid forced plan or result {actual}")
        if stride == 1 and output.tobytes() != reference.tobytes():
            raise ValueError("forced wheel call differs from automatic")
    walls = []
    for rep in range(5):
        times = {}
        for stride in (8, 2, 1) if rep % 2 == 0 else (1, 2, 8):
            elapsed, actual, _ = calls[stride]()
            if actual != (*plan[:5], len(xyz[::stride])):
                raise ValueError(f"plan drift {actual}")
            times[stride] = elapsed
        walls.append([times[i] for i in (8, 2, 1)])
    low, mid, high = [len(xyz[::s]) for s in (8, 2, 1)]
    slopes = [(c - a) / (high - low) for a, _, c in walls]
    if min(slopes) <= 0:
        raise ValueError(f"nonpositive slope {walls}")
    return {
        "plan": plan,
        "ns": walls,
        "slopes": slopes,
        "lower": median((b - a) / (mid - low) for a, b, c in walls),
        "upper": median((c - b) / (high - mid) for a, b, c in walls),
    }


def compare(args, raw, precision):
    import _core
    import core_wgridder as candidate
    import numpy as np
    import snel

    if snel.__version__ != "0.7.0" or _core.experiment("simd", 1) != 1:
        raise ValueError("expected 0.7.0 and one M4 worker")
    eps, dtype = (1e-4, "f4") if precision == "f32" else (1e-6, "f8")
    sky = np.random.default_rng(259).normal(size=(1024, 1024)).astype(dtype)
    freq = np.array([299792458.0])
    data = raw.copy()
    data[:, 3:] = data[:, 3:].astype(dtype)
    if (
        not np.isfinite(data).all()
        or not data[:, 3:].any(axis=1).all()
        or len(data) < 8
    ):
        raise ValueError("invalid or empty active data")
    # Query the ordinary flat plan outside all benchmark intervals.
    _, p = candidate.dirty2vis(
        uvw=data[:, :3].copy(),
        freq=freq,
        dirty=sky,
        pixsize_x=args.cell,
        pixsize_y=args.cell,
        epsilon=eps,
        do_wgridding=False,
        return_info=True,
        **(
            {"kernel": (2 if precision == "f32" else 6, 2560, 2560)}
            if args.round4
            else {}
        ),
    )
    if p["nvis"] != len(data) or p["nplanes"] != 1:
        raise ValueError("M4 workload mismatch")
    data = ordered(data, args.cell, p)
    xyz = data[:, :3].copy()
    vis = data[:, 3:].astype(dtype).view("c8" if precision == "f32" else "c16")
    payload = data.astype("<f8", copy=False).tobytes()
    exe = Path("target/release") / ("inner.exe" if os.name == "nt" else "inner")
    native = json.loads(
        subprocess.check_output(
            [
                exe,
                precision,
                str(p["kernel_index"]),
                str(p["nu"]),
                str(args.cell),
                str(args.cpu),
            ],
            input=payload,
        )
    )
    if (
        native["cpu"] != args.cpu
        or native["samples"] != len(data)
        or native["support"] != p["supp"]
    ):
        raise ValueError("native workload mismatch")
    report = {
        "host": platform.node(),
        "system": sys.platform,
        "cpu": args.cpu,
        "synthetic": not args.ms,
        "options": vars(args),
        "wheel": snel.__version__,
        "indicative": True,
        "precision": precision,
        "epsilon": eps,
        "input_sha256": hashlib.sha256(payload).hexdigest(),
        "m4_plan": p,
        "native": native,
    }
    for direction in ("gather", "spread"):
        wheel = external(direction, xyz, vis, sky, freq, eps, args.cell)
        a = median(native[direction][1:]) / len(data)
        b = median(wheel["slopes"])
        local_rate, wheel_rate = p["supp"] ** 2 / a, wheel["plan"][1] ** 2 / b
        report[direction] = {
            "wheel": wheel,
            "ns_vis": [a, b],
            "gcells_s": [local_rate, wheel_rate],
            "ratio": local_rate / wheel_rate,
        }
    print(json.dumps(report, allow_nan=False, default=str), flush=True)


def options():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cpu", type=int, required=True)
    parser.add_argument(
        "--round4",
        action="store_true",
        help="freeze M4 widths and padded lengths at the round 4 test plans",
    )
    parser.add_argument("--cell", type=float, default=2e-5)
    parser.add_argument("--ms", type=Path)
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--stop", type=int)
    parser.add_argument("--tile-rows", type=int, default=1024)
    parser.add_argument("--block", type=int, default=8)
    parser.add_argument("--field", type=int, default=0)
    parser.add_argument("--dd", type=int, default=0)
    parser.add_argument("--column", default="DATA")
    return parser.parse_args()


if __name__ == "__main__":
    args = options()
    pin(args.cpu)
    raw = positions(args)
    for precision in ("f32", "f64"):
        compare(args, raw, precision)
