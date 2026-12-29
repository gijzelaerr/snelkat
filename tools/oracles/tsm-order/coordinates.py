# SPDX-License-Identifier: MIT
"""Make the #748 tables for test_tsm_order.py with python-casacore 3.8.1.

Run from the checkout with a fresh output directory:

    docker run --rm -v "${PWD}:/work" -w /work rang-ms-reader:local python tools/oracles/tsm-order/coordinates.py tests/data/tsm-order/coords
"""

import sys
from pathlib import Path

import casacore.tables as ct
import numpy as np


def make(path, manager):
    pol = np.array([9, 12], dtype=np.int32)
    chan = np.array([1.0e9, 1.1e9, 1.2e9])
    rows = np.arange(200, dtype=np.float64)
    pixels = np.arange(len(rows) * 6).reshape(-1, 3, 2)
    data = (pixels - 1j * pixels).astype(np.complex64)
    desc = ct.maketabdesc(
        [
            ct.makearrcoldesc("DATA", 0j, shape=[3, 2], valuetype="complex"),
            ct.makearrcoldesc("POL", 0, shape=[2], valuetype="int"),
            ct.makearrcoldesc("CHAN", 0.0, shape=[3]),
            ct.makescacoldesc("ROW", 0.0),
        ]
    )
    coords = ["POL", "CHAN", "ROW"]
    ct.tabledefinehypercolumn(desc, "Visibility", 3, ["DATA"], coords)
    dm = {
        "TYPE": manager,
        "NAME": "Visibility",
        "COLUMNS": ["DATA", *coords],
        "SPEC": {"DEFAULTTILESHAPE": np.array([2, 3, 2], np.int32)},
    }
    with ct.table(str(path), desc, nrow=len(rows), dminfo={"*1": dm}, ack=False) as t:
        for row, cell in enumerate(data):
            t.putcell("DATA", row, cell)
            t.putcell("POL", row, pol)
            t.putcell("CHAN", row, chan)
            t.putcell("ROW", row, rows[row])

    with ct.table(str(path), ack=False) as t:
        (binding,) = t.getdminfo().values()
        assert binding["TYPE"] == manager and binding["NAME"] == dm["NAME"]
        assert set(binding["COLUMNS"]) == set(dm["COLUMNS"])
        np.testing.assert_array_equal(t.getcol("DATA"), data)
        np.testing.assert_array_equal(t.getcol("DATA", 0, 5), data[:5])
        for row, value in enumerate(rows):
            np.testing.assert_array_equal(t.getcell("POL", row), pol)
            np.testing.assert_array_equal(t.getcell("CHAN", row), chan)
            assert t.getcell("ROW", row) == value
    print(path, "readback passed")


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(parents=True)
    for kind in ("TiledColumnStMan", "TiledShapeStMan"):
        make(out / f"{kind}.tab", kind)
