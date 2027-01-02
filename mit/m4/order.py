# SPDX-License-Identifier: MIT
"""O75 paired scalar runs at the selected plan, before judging any switch."""

import json
import sys
from pathlib import Path
from time import perf_counter

import _core
import core_wgridder as op
import gates
import numpy as np
from products import group, path, products
from reference import weights

ROOT = Path("target/order")


def inventory():
    return [a for name in ("T", "I", "L", "controls") for a in group(name)]


def result(case, mode):
    return ROOT / f"{mode}-{path(case).name}"


def measure(case, mode):
    t = perf_counter()
    _core.experiment(mode)
    with np.load(path(case)) as data:
        small = bool(data["small"])
    arrays, plan, dirty = products(op, case)
    diag = _core.diagnostics()
    # Paired D/P repeat both separate operations, except when B10 changes
    # selection. Repeat the prediction separately in all cases.
    if dirty != plan or np.any((case.z == 0) & (weights(case) != 0)):
        again, plan2, dirty2 = products(op, case)
        assert (plan, dirty) == (plan2, dirty2)
        assert all(gates.bits(x, again[k]) for k, x in arrays.items())
    else:
        assert all(gates.bits(arrays[k], arrays["paired" + k]) for k in "DP")
        assert gates.bits(arrays["V"], op.dirty2vis(**case.kw, dirty=case.sky))
    z = case.z.copy()
    z[(weights(case) == 0) & ~np.isfinite(z)] = 0
    dots = gates.adjoint(case.sky, arrays["pairedD"], arrays["V"], z, plan, small=small)
    meta = {
        "plan": plan,
        "dirty": dirty,
        "correction": diag,
        "dots": dots,
        "seconds": perf_counter() - t,
    }
    np.savez(result(case, mode), **arrays, meta=json.dumps(meta))
    print(
        mode, case.name, case.eps, round(meta["seconds"], 2), dots["passed"], flush=True
    )


def check_fit(exact, fitted):
    # Round 5. The response method and scratch model changed. Keep both
    # readings. O13's convergence limit also bounds the change of extrema.
    for name in ("occupied", "updates", "i", "j", "max_division", "avx2"):
        assert exact[name] == fitted[name], name
    for name in ("min_product", "perimeter_inverse", "field_inverse"):
        assert abs(fitted[name] - exact[name]) <= 1e-11 * abs(exact[name]), name
    for reading in (exact, fitted):
        assert reading["max_relative_change"] <= 1e-11


def freeze(case, *, fitted=False):
    with np.load(result(case, "planned")) as old, np.load(result(case, "order")) as new:
        a, b = (json.loads(str(r["meta"])) for r in (old, new))
        for k in ("plan", "dirty"):
            assert a[k] == b[k]
        if fitted:
            check_fit(a["correction"], b["correction"])
        else:
            assert a["correction"] == b["correction"]
        limits = {}
        for k in ("D", "P", "pairedD", "pairedP", "V"):
            x, y = old[k], new[k]
            # Both repeats of each scalar calculation were verified bytewise
            # by measure. Only one copy is stored.
            metrics = gates.error(x, y, x.dtype)
            metrics["pixel"] = tuple(
                map(int, np.unravel_index(abs(y - x).argmax(), x.shape))
            )
            limits[k] = {
                "metrics": metrics,
                "maxima": [metrics["rms"], metrics["peak"]],
                "hashes": [gates.digest(x), gates.digest(y)],
            }
        return {
            "case": case.name,
            "eps": case.eps,
            "original": a,
            "proposed": b,
            "repeats": 2,
            "limits": limits,
        }


if __name__ == "__main__":
    ROOT.mkdir(exist_ok=True)
    mode = sys.argv[1]
    cases = inventory()
    if mode == "freeze":
        with open("receipts/order.txt", "w", encoding="utf8") as file:
            print("# SPDX-License-Identifier: MIT", file=file)
            for case in cases:
                print(
                    json.dumps(freeze(case), separators=(",", ":"), allow_nan=False),
                    file=file,
                )
    else:
        cases.sort(key=lambda a: (a.name != "widew", a.name != "large", -a.eps))
        shard, count = map(int, sys.argv[2:4])
        if "--small" in sys.argv:
            cases = [c for c in cases if c.name not in ("widew", "large")]
        if "--reverse" in sys.argv:
            cases.reverse()
        for case in cases[shard::count]:
            if not result(case, mode).exists():
                measure(case, mode)
