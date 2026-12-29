# SPDX-License-Identifier: MIT
"""Check frozen text, compare replays, and audit numerical receipts."""

import json
import sys
from collections import Counter
from pathlib import Path

import core_wgridder as op
from gates import stable_receipt
from products import group, products
from replay import PROBES, load

HEADER = "# SPDX-License-Identifier: MIT"


def verify_probes():
    for name in ("interface", "rounded"):
        supplied = (
            (PROBES / f"{name}-output-glacier-windows.txt")
            .read_text(encoding="utf-8")
            .splitlines()
        )
        fresh = (
            Path(f"target/{name}-fresh.txt")
            .read_text(encoding="utf-8-sig")
            .splitlines()
        )
        new = Path(f"target/{name}-m4.txt").read_text(encoding="utf-8-sig").splitlines()
        if name == "rounded":
            supplied = [
                line
                for i, line in enumerate(supplied)
                if not line.startswith("##") and (line != fresh[0] or i == 1)
            ]
        if fresh != supplied:
            raise AssertionError(f"fresh {name} differs from supplied output")
        print(name, "fresh wheel matches saved", len(fresh), "lines")
        if name == "interface":
            numeric = ("dot miss", "sha256", "edge", "signs", "cancel")
            if [s for s in new[1:] if not s.startswith(numeric)] != [
                s for s in supplied[1:] if not s.startswith(numeric)
            ]:
                raise AssertionError("interface contract changed")
            for line in new:
                if line.startswith("signs"):
                    numbers = list(map(float, line.split()[4:]))
                    assert max(numbers[0:8:2]) <= 1e-9 and max(numbers[1:8:2]) <= 3e-9
                if line.startswith("cancel"):
                    assert float(line.split()[-1]) <= 3e-9
            assert len([s for s in new if s.startswith("edge")]) == 12
        else:
            assert len(new) == len(fresh) == 15
            for current, old in zip(new[1:], fresh[1:], strict=True):
                if " ducc " in old:
                    assert current == old
                else:
                    key, label, *e = current.split()
                    assert key == old.split()[0] and label == "m4"
                    rd, pd, rv, pv = map(float, e)
                    assert max(rd, rv) <= 1 and max(pd, pv) <= 3
        for tag, lines in [("fresh", fresh), ("m4", new)]:
            Path(f"receipts/{name}-{tag}.txt").write_text(
                "\n".join([HEADER, *lines]) + "\n", encoding="utf-8"
            )


def repeat():
    a = next(group("I"))
    probe = load("interface")
    a.kw = {**probe["base"], "wgt": probe["weights"], "mask": probe["mask"]}
    for single in (False, True):
        if single:
            a.sky = a.sky.astype("f4")
            a.z = a.z.astype("c8")
            a.kw.update(epsilon=1e-4, wgt=a.kw["wgt"].astype("f4"))
        arrays, plan, di = products(op, a)
        print(
            stable_receipt(
                arrays,
                {
                    "backend": op.backend(),
                    "actual_scalar_workers": 1,
                    "plan": plan,
                    "dirty_plan": di,
                },
                0,
            )
        )


def audit(rows):
    expected = {
        (a.name, a.eps)
        for group_name in ("I", "T", "L", "controls")
        for a in group(group_name)
    }
    assert (
        len(rows) == len(expected) and {(r["case"], r["eps"]) for r in rows} == expected
    )
    print("cases", len(rows), "references", Counter(r["reference"] for r in rows))
    for name in ("new", "old"):
        print(
            name,
            "paired byte differences",
            [(r["case"], r["eps"]) for r in rows if not all(r["paired_bytes"][name])],
        )
        print(
            name,
            "failed adjoints",
            [(r["case"], r["eps"]) for r in rows if not r["adjoint"][name]["passed"]],
        )
        print(
            name,
            "metamorphic failures",
            [
                (r["case"], r["eps"])
                for r in rows
                if not r["adjoint"][name]["metamorphic"]
            ],
        )
        for lim in (1e-12, 1e-13, 1e-5):
            selected = [
                r["adjoint"][name] for r in rows if r["adjoint"][name]["limit"] == lim
            ]
            print(
                lim,
                len(selected),
                max(d["fraction"] for d in selected) * lim,
                "max relative",
                max(d["relative"] or 0 for d in selected),
            )
        for metric in ("relative_rms", "relative_peak"):
            vals = [
                (m[name][metric] / r["eps"], r["case"], r["eps"], k)
                for r in rows
                if not r["H"] and r["case"] != "cancel"
                for k, m in r["products"].items()
            ]
            print(name, metric, "in epsilon units", max(vals))
    print(
        "new > 2x old",
        [
            (r["case"], r["eps"], k)
            for r in rows
            for k, m in r["products"].items()
            if m["needs_cause"]
        ],
    )
    print(
        "ordinary",
        Counter(
            m["new_gate"][0] for r in rows if not r["H"] for m in r["products"].values()
        ),
    )
    assert all(r["inactive"]["new"] and r["adjoint"]["new"]["passed"] for r in rows)
    assert all(
        m["new_gate"][0] == "passed"
        for r in rows
        if not r["H"]
        for m in r["products"].values()
    )
    # The H subset is recorded independently, never folded into an ordinary pass.
    for r in rows:
        if r["H"]:
            for k, m in r["products"].items():
                print("H", k, m["new_gate"], m["ratios"])


if __name__ == "__main__":
    if sys.argv[1] == "probes":
        verify_probes()
    elif sys.argv[1] == "repeat":
        repeat()
    else:
        rows = []
        for file in sys.argv[2:]:
            rows.extend(
                json.loads(s)
                for s in Path(file).read_text(encoding="utf-8").splitlines()
                if not s.startswith("#")
            )
        audit(rows)
        Path("receipts/gates.txt").write_text(
            HEADER
            + "\n"
            + "".join(
                json.dumps(r, separators=(",", ":"), allow_nan=False) + "\n"
                for r in rows
            ),
            encoding="utf-8",
        )
