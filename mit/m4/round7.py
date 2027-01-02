# SPDX-License-Identifier: MIT
"""Rescore every case, preserving the round 5 O75 limits and both raw orders."""

import hashlib
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import _core
import gates
import numpy as np
import order
import round3
import scalar_replay
from products import m4, path, products
from verify import HEADER, audit

order.ROOT = Path("target/final5")
ROOT = Path("target/final7")


def scalar():
    if len(sys.argv) == 3:
        scalar_replay.run(int(sys.argv[2]), 4, suffix="7final")
        return

    def launch(i):
        with Path(f"target/control7final-{i}.log").open("w") as out:
            rc = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-B",
                    "-W",
                    "ignore",
                    "safe.py",
                    "round7.py",
                    "scalar",
                    str(i),
                ],
                stdout=out,
                stderr=subprocess.DEVNULL,
                check=False,
            ).returncode
        if rc:
            raise RuntimeError(f"scalar shard {i} exit {rc}")

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(launch, range(4)))
    print(HEADER)
    scalar_replay.audit_control([f"target/scalar7final-{i}.txt" for i in range(4)])


def record(case):
    return ROOT / ("fast-" + path(case).stem + ".txt")


def run():
    ROOT.mkdir(exist_ok=True)
    for case in order.inventory():
        dest = record(case)
        if dest.exists():
            continue
        # Frozen before round 7. Re-derive the envelope from both archives.
        limits = (order.ROOT / ("limits-" + path(case).stem + ".txt")).read_text()
        assert round3.line(order.freeze(case, fitted=True)) == limits
        frozen = json.loads(limits)
        assert _core.experiment("order", 1) == 1
        arrays, plan, dirty = products(m4, case)
        assert (plan, dirty) == (
            frozen["proposed"]["plan"],
            frozen["proposed"]["dirty"],
        )
        with np.load(order.result(case, "order")) as saved:
            assert all(gates.bits(x, saved[k]) for k, x in arrays.items())
        diag = _core.diagnostics()
        row = round3.run(case, 4, fitted=True)
        assert all(row["diagnostics"][k] == v for k, v in diag.items() if k != "avx2")
        dest.write_text(round3.line(row))
        print(case.name, case.eps, round3.verdict(row), flush=True)


def collate():
    rows = [json.loads(record(c).read_text()) for c in order.inventory()]
    old = {
        (r["case"], r["eps"]): r
        for line in Path("receipts/fast5.txt").read_text().splitlines()
        if not line.startswith("#")
        for r in [json.loads(line)]
    }
    assert len(rows) == len(old) == 178
    with Path("receipts/fast7.txt").open("w") as out:
        print(HEADER, file=out)
        for row in rows:
            previous = old[row["case"], row["eps"]]
            # Verify the entire earlier numerical record and keep the
            # changed fields and hashes only. No updated order tolerances.
            for k, v in row.items():
                if k not in ("seconds", "diagnostics"):
                    assert previous[k] == v, (row["case"], row["eps"], k)
            for k, v in row["diagnostics"].items():
                if k not in ("bytes", "cost"):
                    assert previous["diagnostics"][k] == v, k
            assert round3.verdict(row)
            keys = ("case", "eps", "seconds", "diagnostics", "hashes", "workers")
            print(round3.line({k: row[k] for k in keys}), file=out)
    print(HEADER)
    print("Unchanged round 5 numerical rows including hashes", len(rows))
    for metric in ("epsilon", "serial_bytes", "in_envelope"):
        print(metric, sum(c[metric] for r in rows for c in r["check"].values()))
    audit(rows)


def many_tiles():
    """Force 25 x 23 tiles, periodic seams and the parallel planning scan."""
    workers = int(sys.argv[2])
    rng = np.random.default_rng(7259)
    shape = (386, 362)
    nu, nv = (2 * n for n in shape)
    x, y = np.meshgrid(np.arange(0, nu, 32), np.arange(0, nv, 32))
    # For W=8 and a fractional coordinate of 0.25, ceil(c-4)
    # is exactly the requested tile origin. Repeat for the sorting ties.
    x, y = (np.tile(axis.ravel(), 16) for axis in (x, y))
    dx = 1e-4
    uvw = np.column_stack(
        ((x + 3.25) / (nu * dx), (y + 3.25) / (nv * dx), rng.uniform(-50, 50, len(x)))
    )
    for single in (True, False):
        z = (rng.normal(size=len(x)) + 1j * rng.normal(size=len(x))).astype(
            "c8" if single else "c16"
        )[:, None]
        sky = rng.normal(size=shape).astype("f4" if single else "f8")
        mask = np.ones(z.shape, "u1")
        mask[len(x) // 2 :: 7] = 0
        kw = {
            "uvw": uvw,
            "freq": np.array([299792458.0]),
            "pixsize_x": dx,
            "pixsize_y": dx,
            "epsilon": 1e-4,
            "mask": mask,
            "kernel": (5, nu, nv),
            "return_info": True,
        }
        for mode in ("order", "simd"):
            actual = _core.experiment(mode, workers)
            assert actual == (1 if mode == "order" else workers)
            d, plan = m4.vis2dirty(**kw, vis=z, npix_x=shape[0], npix_y=shape[1])
            v, reverse = m4.dirty2vis(**kw, dirty=sky)
            assert plan == reverse and plan["supp"] == 8
            if mode == "order":
                reference = (d, v, plan)
            else:
                assert gates.bits(d, reference[0]) and gates.bits(v, reference[1])
                assert plan == reference[2]
                print(round3.line([plan, gates.digest(d), gates.digest(v)]))


def threads():
    wide = sys.argv[1] == "batches"
    result = None
    for repeat in range(2):
        for n in range(1, 17):
            job = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-B",
                    "-W",
                    "ignore",
                    "safe.py",
                    *(["round7.py", "many"] if wide else ["thread_replay.py"]),
                    str(n),
                ],
                capture_output=True,
                check=False,
            )
            if job.returncode:
                raise RuntimeError(f"worker {n} exit {job.returncode}")
            if result is None:
                result = job.stdout
            assert result == job.stdout
            print(repeat, n, hashlib.sha256(job.stdout).hexdigest(), flush=True)
    dest = Path("receipts/batches7.txt" if wide else "receipts/threads7.txt")
    dest.write_bytes(
        (
            HEADER
            + "\n# Two fresh processes per count 1 through 16. Identical bytes.\n"
        ).encode()
        + result
    )


if __name__ == "__main__":
    {
        "scalar": scalar,
        "run": run,
        "audit": collate,
        "threads": threads,
        "many": many_tiles,
        "batches": threads,
    }[sys.argv[1]]()
