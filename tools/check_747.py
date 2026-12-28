# SPDX-License-Identifier: MIT
"""List the columns of a Measurement Set or table that snelkat 0.7.0 and earlier read
and wrote swapped (issue #747): columns of equal element size that share one tiled
storage manager (TiledColumnStMan, TiledShapeStMan, TiledCellStMan). Needs
python-casacore. Usage: python tools/check_747.py MS [MS ...]"""

import sys
from collections import Counter

SIZE = {
    "boolean": 1 / 8,
    "uchar": 1,
    "short": 2,
    "ushort": 2,
    "int": 4,
    "uint": 4,
    "float": 4,
    "int64": 8,
    "double": 8,
    "complex": 8,
    "dcomplex": 16,
}


def shared(t):
    """Columns that 0.7.0 swaps: equal-size columns in one tiled manager."""
    out = []
    for d in t.getdminfo().values():
        if d["TYPE"].startswith("Tiled"):
            s = {c: SIZE[t.getcoldesc(c)["valueType"].lower()] for c in d["COLUMNS"]}
            n = Counter(s.values())
            out += [c for c in s if n[s[c]] > 1]
    return out


if __name__ == "__main__":
    from casacore.tables import table

    for p in sys.argv[1:]:
        print(p, shared(table(p, ack=False)) or "not affected")
