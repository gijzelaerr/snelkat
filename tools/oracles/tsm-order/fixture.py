# SPDX-License-Identifier: MIT
"""Reproduce tests/data/tsm-order with python-casacore 3.8.1 (#747).

From the checkout, with a fresh output directory:

    docker run --rm -v "${PWD}:/work" -w /work rang-ms-reader:local python tools/oracles/tsm-order/fixture.py outputs/tsm-747

Each table is closed and reopened before the readback check.
Also try adding CORRECTED_DATA to an existing manager, by group and
with explicit dminfo. Report refusals and separate bindings. Only a
successful shared binding belongs in the manifest for test_tsm_order.py.
"""

import json
import sys
from pathlib import Path

import casacore.tables as ct
import numpy as np

TILE = [3, 2, 2]
SHAPE = [3, 2]
NROW = 6
VIS = [("DATA", "complex"), ("MODEL_DATA", "complex"), ("CORRECTED_DATA", "complex")]
CASES = {
    "b_mixed_ABCD": [("A", "int"), ("B", "double"), ("C", "float"), ("D", "complex")],
    "c_same_complex": VIS,
    "c_same_complex_rev": VIS[::-1],
    "d_same_float_named": [(name, "float") for name in "ZAM"],
    "e_flag_weight": [("WEIGHT_SPECTRUM", "float"), ("FLAG", "bool")],
}


def cell(i, row, kind):
    pixel = np.arange(6).reshape(SHAPE)
    if kind == "bool":
        return (pixel + row + i) % 3 == 0
    base = pixel + 100 * row + 10000 * (i + 1)
    if kind == "complex":
        return (base - 1j * base).astype(np.complex64)
    return base.astype({"int": "i4", "float": "f4", "double": "f8"}[kind])


def make(path, manager, columns, order=None, add=None):
    def desc(name, kind):
        return ct.makearrcoldesc(
            name,
            False if kind == "bool" else 0,
            valuetype=kind,
            shape=SHAPE,
            datamanagertype=manager,
            datamanagergroup="G",
            options=4,
        )

    initial = columns if add is None else columns[:-1]
    td = ct.maketabdesc([desc(*col) for col in initial])
    dm = {
        "TYPE": manager,
        "NAME": "G",
        "SPEC": {"DEFAULTTILESHAPE": np.array(TILE, np.int32)},
    }
    names = list(order) if order else [name for name, _ in initial]
    info = {"*1": dict(dm, COLUMNS=np.array(names))}
    with ct.table(str(path), td, nrow=NROW, dminfo=info, ack=False) as t:
        for row in range(NROW):
            for i, (name, kind) in enumerate(initial):
                t.putcell(name, row, cell(i, row, kind))

    if add:
        with ct.table(str(path), readonly=False, ack=False) as t:
            name, kind = columns[-1]
            try:
                t.addcols(
                    ct.maketabdesc([desc(name, kind)]), dm if add == "explicit" else {}
                )
            except RuntimeError as error:
                print(path.name, "addcols refused:", error)
                return None
            for row in range(NROW):
                t.putcell(name, row, cell(len(initial), row, kind))

    with ct.table(str(path), ack=False) as t:
        bindings = [
            (m["TYPE"], m["NAME"], list(m["COLUMNS"])) for m in t.getdminfo().values()
        ]
        print(path.name, "requested", names, "stored", bindings)
        for row in range(NROW):
            for i, (name, kind) in enumerate(columns):
                np.testing.assert_array_equal(t.getcell(name, row), cell(i, row, kind))
        if add and len(bindings) != 1:
            return None
        assert len(bindings) == 1 and bindings[0][:2] == (manager, "G")
        assert set(bindings[0][2]) == {name for name, _ in columns}
    return {"columns": columns, "readback_ok": True, "dminfo": [manager]}


def main(out):
    tables = out / "tables"
    tables.mkdir(parents=True)
    (out / "tables2").mkdir()
    entries = {}
    for manager in ("TiledColumnStMan", "TiledShapeStMan"):
        for case, columns in CASES.items():
            name = f"{case}-{manager}.tab"
            entries[name] = make(tables / name, manager, columns)
        for mode in ("group", "explicit"):
            name = f"add_{mode}-{manager}.tab"
            entry = make(tables / name, manager, VIS, add=mode)
            if entry:
                entries[name] = entry
    manifest = {"nrow": NROW, "shape": SHAPE, "tile": TILE, "tables": entries}
    (tables / "manifest.json").write_text(
        json.dumps(manifest, indent=1), encoding="utf-8"
    )
    for tag, order in [("same", "PQR"), ("reversed", "RQP"), ("rotated", "QRP")]:
        path = out / "tables2" / f"dm_{tag}.tab"
        make(path, "TiledColumnStMan", [(n, "float") for n in "PQR"], order=order)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
