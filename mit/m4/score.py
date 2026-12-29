# SPDX-License-Identifier: MIT
"""Score fresh products, including the predeclared O71 and special O70 domains."""

import json
import sys
from pathlib import Path

import gates
import numpy as np
from products import group, path
from reference import extended, weights


def score(case, data):
    h = "hpD" in data
    bounds = json.loads(str(data["bounds"]))
    a = weights(case)
    z = case.z.copy()
    z[(a == 0) & ~np.isfinite(z)] = 0
    row = {
        "case": case.name,
        "eps": case.eps,
        "roundoff": float(data["uncertainty"]),
        "H": h,
        "inputs": [
            gates.digest(arr)
            for arr in (
                case.kw["uvw"],
                case.kw["freq"],
                case.z,
                case.kw["wgt"],
                case.kw["mask"],
                case.sky,
            )
        ],
        "products": {},
        "adjoint": {},
        "inactive": {},
        "plans": {},
        "paired_bytes": {},
        "hashes": {},
    }
    refine = not h and row["roundoff"] >= 0.5 * case.eps
    second = extended(case) if refine else {}
    row["reference"] = (
        "H" if h else ("two-component" if refine else "binary64 compensated")
    )
    row["reference_delta"] = {
        k: gates.norms(v - data["ref" + k]) for k, v in second.items()
    }
    for prefix in ("new", "old"):
        plan = json.loads(str(data[prefix + "plan"]))
        row["plans"][prefix] = plan
        row["adjoint"][prefix] = gates.adjoint(
            case.sky,
            data[prefix + "pairedD"],
            data[prefix + "V"],
            z,
            plan,
            small=bool(data["small"]),
        )
        row["inactive"][prefix] = gates.empty(data[prefix + "V"], a == 0)
        row["paired_bytes"][prefix] = [
            gates.bits(data[prefix + k], data[prefix + "paired" + k]) for k in "DP"
        ]
    for product in ("D", "P", "pairedD", "pairedP", "V"):
        key = product[-1]
        ref = second.get(key, data["ref" + key])
        y, old = data["new" + product], data["old" + product]
        row["hashes"][product] = [gates.digest(y), gates.digest(old)]
        dtype = case.z.dtype if key == "V" else case.sky.dtype
        if h:
            index = tuple(data["idx" + key])
            x, y, old = data["hp" + key], y[index], old[index]
        else:
            x = ref
        row["products"][product] = gates.compare(
            x,
            y,
            old,
            case.eps,
            dtype,
            normal=ref,
            bound=bounds[key] if key in case.cancel else None,
            uncertainty=0 if h or refine else row["roundoff"],
        )
    return row


def report(rows):
    print(len(rows), "settings")
    for key in ("new", "old"):
        for h in (False, True):
            selected = [r for r in rows if r["H"] == h]
            if not selected:
                continue
            entries = [
                (r["case"], r["eps"], p, metrics[key + "_gate"])
                for r in selected
                for p, metrics in r["products"].items()
            ]
            print(
                key,
                "H" if h else "ordinary",
                len(entries),
                "worst",
                max(entries, key=lambda t: t[-1][1] or 0),
            )
            print(
                "non-pass",
                [(n, e, p, v) for n, e, p, v in entries if v[0] != "passed"][:30],
            )
        for limit in (1e-5, 1e-12, 1e-13):
            dots = [
                (r["adjoint"][key]["fraction"], r["case"], r["eps"])
                for r in rows
                if r["adjoint"][key]["limit"] == limit
            ]
            if dots:
                print(key, "adjoint", limit, len(dots), "worst fraction", max(dots))
        print(key, "inactive failures", sum(not r["inactive"][key] for r in rows))
    for r in rows:
        if r["H"]:
            for p in "DPV":
                m = r["products"][p]
                print(
                    "H",
                    p,
                    [
                        (m[k]["relative_rms"] / 1e-12, m[k]["relative_peak"] / 1e-12)
                        for k in ("new", "old")
                    ],
                    m["ratios"],
                )
    print(
        "needs cause",
        [
            (r["case"], r["eps"], p)
            for r in rows
            for p, m in r["products"].items()
            if m["needs_cause"]
        ][:25],
    )


if __name__ == "__main__":
    out = Path(sys.argv[1])
    rows = []
    missing = []
    for name in sys.argv[2:]:
        for case in group(name):
            if not path(case).is_file():
                missing.append(path(case).name)
                continue
            with np.load(path(case)) as data:
                rows.append(score(case, data))
    print("missing", len(missing), missing[:10])
    report(rows)
    out.write_text(
        "# SPDX-License-Identifier: MIT\n"
        + "".join(
            json.dumps(r, separators=(",", ":"), allow_nan=False) + "\n" for r in rows
        ),
        encoding="utf-8",
    )
