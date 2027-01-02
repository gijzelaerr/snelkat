# SPDX-License-Identifier: MIT
"""Round 5 O75 replay. Preserve round 3 receipts and use a separate raw directory."""

import json
import sys
from pathlib import Path

import gates
import numpy as np
import order
import round3
from products import path

order.ROOT = Path("target/final5")
order.ROOT.mkdir(exist_ok=True)


def calibrate(case, previous):
    if not order.result(case, "order").exists():
        order.measure(case, "order")
    if order.result(case, "planned").exists():
        return
    with np.load(order.result(case, "order")) as f:
        meta = json.loads(str(f["meta"]))
    old = previous[case.name, case.eps]
    if all(meta[k] == old["original"][k] for k in ("plan", "dirty")):
        # The original-order, planned control has already been repeated twice.
        # Reuse only a matching plan and all five archived hashes.
        raw = Path("target/order") / order.result(case, "planned").name
        if raw.exists():
            with np.load(raw) as saved:
                assert all(
                    gates.digest(saved[k]) == item["hashes"][0]
                    for k, item in old["limits"].items()
                )
                metadata = json.loads(str(saved["meta"]))
                # Large 1e-9 was repeated twice in round 3. Elapsed time
                # differs. Require every other field and all output bytes.
                assert metadata.keys() == old["original"].keys()
                assert all(
                    value == old["original"][k]
                    for k, value in metadata.items()
                    if k != "seconds"
                )
            order.result(case, "planned").write_bytes(raw.read_bytes())
            print("verified archived planned", case.name, case.eps, flush=True)
            return
    order.measure(case, "planned")


def run():
    cases = order.inventory()
    if sys.argv[1] == "audit":
        for case in cases:
            stem = path(case).stem
            frozen = (order.ROOT / f"limits-{stem}.txt").read_text()
            assert round3.line(order.freeze(case, fitted=True)) == frozen
            fast = json.loads((order.ROOT / f"fast-{stem}.txt").read_text())
            diag = json.loads(frozen)["proposed"]["correction"]
            assert all(
                fast["diagnostics"][k] == v for k, v in diag.items() if k != "avx2"
            )
        round3.collate(cases, "5")
        return
    previous = {}
    for line in Path("receipts/order.txt").read_text().splitlines():
        if not line.startswith("#"):
            row = json.loads(line)
            previous[row["case"], row["eps"]] = row
    cases.sort(key=lambda a: (a.name != "widew", a.name != "large", a.eps))
    shard, count = map(int, sys.argv[2:4])
    for case in cases[shard::count]:
        output = order.ROOT / ("fast-" + path(case).stem + ".txt")
        if sys.argv[1] == "order":
            calibrate(case, previous)
        elif not output.exists() and order.result(case, "planned").exists():
            row = round3.run(case, int(sys.argv[4]), fitted=True)
            output.write_text(round3.line(row))
            print(case.name, case.eps, row["seconds"], round3.verdict(row), flush=True)


if __name__ == "__main__":
    run()
