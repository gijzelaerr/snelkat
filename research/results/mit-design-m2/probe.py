# SPDX-License-Identifier: MIT
"""Compare public reads with fixture oracles. Run at the repo root."""

import json
from pathlib import Path

import numpy as np
from snel import core_ms

ROOT = Path("tests/data")
counts = {}


def expect(case, got, want):
    assert got.shape == want.shape and got.dtype == want.dtype, case
    if want.dtype == object:
        assert [s.encode() for s in got.flat] == [s.encode() for s in want.flat], case
    else:
        assert got.tobytes() == want.tobytes(), case
    counts[case] = counts.get(case, 0) + 1


def array(rec):
    dtype = rec.get("dtype", "str")
    if dtype == "uint8":  # The edge oracle records the Boolean column as 0 and 1.
        assert set(rec["values"]) <= {0, 1}
    kind = {"str": object, "uint8": bool}.get(dtype, dtype)
    return np.asarray(rec["values"], dtype=kind).reshape(rec["shape"])


def cells(table, name, entries):
    for row, rec in enumerate(entries):
        if rec is None:
            try:
                table.getcol(name, row, 1)
            except OSError as exc:
                assert "has no array" in str(exc), (name, row, str(exc))
                counts["refusal"] = counts.get("refusal", 0) + 1
                continue
            raise AssertionError((name, row))
        expect("cell", table.getcol(name, row, 1), array(rec)[None, ...])


def offsets(raw, parts):
    found = [raw.index(part) for part in parts]
    for i, part in zip(found, parts, strict=True):
        assert raw.find(part, i + 1) == -1
    return found


def probe():
    for group in ("msv2-removed-cols", "msv2-edge", "strarray"):
        base = ROOT / group
        doc = json.loads((base / "oracle.json").read_text(encoding="utf-8"))
        for case, oracle in doc.get("tables", {"table": doc}).items():
            path = base / case
            with core_ms.open_table(path) as t:
                assert t.nrows == oracle["nrows"]
                for name, rec in oracle["columns"].items():
                    if isinstance(rec, list):
                        cells(t, name, rec)
                    elif "cells" in rec:
                        cells(t, name, rec["cells"])
                    else:
                        a = array(rec)
                        expect("whole", t.getcol(name), a)
                        expect("range", t.getcol(name, 5, 12), a[5:17])
                        block = t.getcol_rows(name, list(range(5, 17)))
                        expect("list", block, a[5:17])
                        rows = [39, 0, 17, 0, 29]
                        expect("gather", t.getcol_rows(name, rows), a[rows])
                if case == "r0-base":
                    w = array(oracle["columns"]["W"])
                    expect("slice", t.getcol("W", 6, 3, chans=slice(1, 3)), w[6:9, 1:3])
                    raw = (path / "table.f0").read_bytes()
                    parts = [r.tobytes() for r in w.astype("<f4")]
                    print("W row offsets", offsets(raw, parts))
                if case == "t05-tcellsm":
                    a = array(oracle["columns"]["F32"][2])
                    tile = t.getcol("F32", 2, 1, chans=slice(1, 3))
                    expect("slice", tile, a[None, 1:3])
                    raw = (path / "table.f0_TSM0").read_bytes()
                    words = a.astype("<f4").tobytes()
                    parts = [words[i : i + 4] for i in range(0, len(words), 4)]
                    print("F32 row 2 offsets", offsets(raw, parts))
    print(counts)


if __name__ == "__main__":
    probe()
