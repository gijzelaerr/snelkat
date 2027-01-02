# SPDX-License-Identifier: MIT
"""Freeze O75 per setting before dispatch. Check every intermediate and final dot."""

import json
import platform
import sys
import time
from pathlib import Path

import _core
import gates
import numpy as np
import order
import snel
from products import m4, path, products
from score import score
from verify import HEADER, audit


def line(obj):
    return json.dumps(obj, separators=(",", ":"), allow_nan=False)


def run(case, workers, *, fitted=False):
    # The two scalar passes are independent. Save the measured order limits
    # to disk before calling either scheduling or SIMD variants for this case.
    frozen = order.ROOT / ("limits-" + path(case).stem + ".txt")
    data = order.freeze(case, fitted=fitted)
    if frozen.exists():
        assert frozen.read_text() == line(data)
    else:
        frozen.write_text(line(data))
    data = json.loads(frozen.read_text())
    with np.load(path(case)) as saved:
        raw = dict(saved)
    assert _core.experiment("simd", workers) == workers
    t = time.perf_counter()
    cpu = time.process_time()
    outputs, plan, di = products(m4, case)
    times = [time.perf_counter() - t, time.process_time() - cpu]
    assert plan == data["original"]["plan"] and di == data["original"]["dirty"]
    diag = _core.diagnostics()
    checks = {}
    with (
        np.load(order.result(case, "planned")) as original,
        np.load(order.result(case, "order")) as proposed,
    ):
        for k, y in outputs.items():
            x = raw["new" + k]
            e = gates.error(x, y, x.dtype)
            limit = data["limits"][k]
            p = di if k == "D" else plan
            checks[k] = {
                "control": e,
                "epsilon": all(
                    e[m] is not None and e[m] <= case.eps
                    for m in ("relative_rms", "relative_peak")
                ),
                "serial_bytes": gates.bits(proposed[k], y),
                "in_envelope": gates.within_envelope(
                    limit | {"plan": p}, original[k], y, p
                ),
            }
            raw["new" + k] = y
    raw.update(newplan=json.dumps(plan), newdirty_plan=json.dumps(di))
    row = score(case, raw)
    row.update(
        workers=workers,
        seconds=times,
        check=checks,
        diagnostics=diag,
        dirty_plan=di,
        host=platform.node(),
        wheel=snel.__version__,
        numpy=np.__version__,
        implementation="m4-tiles-1",
    )
    return row


def verdict(r):
    return (
        r["adjoint"]["new"]["passed"]
        and r["adjoint"]["new"]["metamorphic"]
        and all(
            c["serial_bytes"] and c["in_envelope"] and c["epsilon"]
            for c in r["check"].values()
        )
        and all(m["new_gate"][0] == "passed" or r["H"] for m in r["products"].values())
    )


def collate(cases, suffix=""):
    rows = [
        json.loads((order.ROOT / ("fast-" + path(c).stem + ".txt")).read_text())
        for c in cases
    ]
    records = [
        json.loads((order.ROOT / ("limits-" + path(c).stem + ".txt")).read_text())
        for c in cases
    ]
    for case, row in zip(cases, rows, strict=True):
        kw = case.kw
        inputs = (kw["uvw"], kw["freq"], case.z, kw["wgt"], kw["mask"], case.sky)
        assert [gates.digest(a) for a in inputs] == row["inputs"]
        row["request"] = {
            "precision": str(case.sky.dtype),
            "visibility_shape": case.z.shape,
            "options": m4._options(
                *case.sky.shape,
                kw["pixsize_x"],
                kw["pixsize_y"],
                case.eps,
                {
                    k: v
                    for k, v in kw.items()
                    if k
                    not in (
                        "uvw",
                        "freq",
                        "wgt",
                        "mask",
                        "pixsize_x",
                        "pixsize_y",
                        "epsilon",
                    )
                },
            ),
            "recipe": "cases.signs / interface"
            if case.name.startswith("I")
            else "cases.ledger / 259",
            "budget_bytes": 8 << 30,
        }
    for tag, results in (("order", records), ("fast", rows)):
        with Path(f"receipts/{tag}{suffix}.txt").open("w", encoding="utf8") as out:
            print(HEADER, file=out)
            for record in results:
                print(line(record), file=out)
    for k in ("original", "proposed"):
        dots = [r[k]["dots"] for r in records]
        print(
            k,
            "adjoint",
            sum(d["passed"] for d in dots),
            "metamorphic",
            sum(d["metamorphic"] for d in dots),
        )
    print("misses", [(r["case"], r["eps"]) for r in rows if not verdict(r)])
    for metric in ("epsilon", "serial_bytes", "in_envelope"):
        print(metric, sum(c[metric] for r in rows for c in r["check"].values()))
    audit(rows)
    for row, record in zip(rows, records, strict=True):
        assert (row["case"], row["eps"]) == (record["case"], record["eps"])
        assert all(
            record[k]["dots"][metric]
            for k in ("original", "proposed")
            for metric in ("passed", "metamorphic")
        )
        assert all(
            row["hashes"][k][0] == limit["hashes"][1]
            for k, limit in record["limits"].items()
        )
        assert verdict(row), (row["case"], row["eps"])


if __name__ == "__main__":
    cases = order.inventory()
    if sys.argv[1] == "audit":
        collate(cases)
    else:
        workers = int(sys.argv[1])
        while True:
            pending = [
                c
                for c in cases
                if not (order.ROOT / ("fast-" + path(c).stem + ".txt")).exists()
            ]
            if not pending:
                break
            ready = [
                c
                for c in pending
                if all(
                    order.result(c, m).exists()
                    and time.time() - order.result(c, m).stat().st_mtime > 1
                    for m in ("planned", "order")
                )
            ]
            if not ready:
                if "--wait" not in sys.argv:
                    break
                time.sleep(5)
                continue
            for c in ready:
                row = run(c, workers)
                (order.ROOT / ("fast-" + path(c).stem + ".txt")).write_text(line(row))
                print(
                    c.name, c.eps, round(row["seconds"][0], 2), verdict(row), flush=True
                )
