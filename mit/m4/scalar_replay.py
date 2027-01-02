# SPDX-License-Identifier: MIT
"""Replay the unplanned control against the complete saved direct/wheel ledger."""

import json
import sys
from pathlib import Path

import core_wgridder as op
import numpy as np
from gates import bits, digest
from products import group, path, products
from score import score
from verify import audit


def audit_control(files):
    rows = [
        json.loads(line) for f in files for line in Path(f).read_text().splitlines()
    ]
    saved = [
        json.loads(line)
        for line in Path("receipts/gates.txt").read_text().splitlines()
        if not line.startswith("#")
    ]

    def by_setting(records):
        return {(r["case"], r["eps"]): r for r in records}

    assert by_setting(rows) == by_setting(saved)
    print(
        "Fresh control rows equal saved rows, including ordered inputs and raw hashes"
    )
    audit(rows)


def run(shard, count, suffix=""):
    cases = [a for name in ("L", "I", "T", "controls") for a in group(name)]
    if suffix:
        cases.sort(key=lambda c: (c.name != "large", c.eps))
    with open(f"target/scalar{suffix}-{shard}.txt", "w", encoding="utf-8") as out:
        for case in cases[shard::count]:
            with np.load(path(case)) as data:
                arrays, plan, dirty = products(op, case)
                assert all(bits(data["new" + k], v) for k, v in arrays.items())
                assert plan == json.loads(str(data["newplan"]))
                assert dirty == json.loads(str(data["newdirty_plan"]))
                row = score(case, data)
                assert all(digest(v) == row["hashes"][k][0] for k, v in arrays.items())
                print(
                    json.dumps(row, separators=(",", ":"), allow_nan=False),
                    file=out,
                    flush=True,
                )
                print(case.name, case.eps, flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "audit":
        audit_control(sys.argv[2:])
    elif sys.argv[1] == "final5":
        run(*map(int, sys.argv[2:]), suffix="5")
    else:
        run(*map(int, sys.argv[1:]))
