# SPDX-License-Identifier: MIT
"""Regenerate both MeerKAT tables and the self-contained interferometer page."""

import csv
import math
import re
from pathlib import Path

from dish_table import DISH_NAMES

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CSV = HERE / "dishes-1752217944.csv"
TABLE = ROOT / "data/meerkat.itrf.txt"
PACKAGE = ROOT / "python/snel/data/meerkat.itrf.txt"
PAGE = ROOT / "docs/_extra/interferometer/index.html"


def render():
    with CSV.open(encoding="ascii", newline="") as stream:
        rows = sorted(csv.DictReader(stream), key=lambda row: row["name"])
    if tuple(row["name"] for row in rows) != DISH_NAMES:
        raise ValueError("Expected each of m000..m063 exactly once")

    lines, positions = [], []
    for row in rows:
        xyz = [float(row[key]) for key in ("x_m", "y_m", "z_m")]
        diameter = float(row["dish_diameter_m"])
        if not all(map(math.isfinite, xyz)) or diameter != 13.5:
            raise ValueError(f"Invalid MeerKAT dish: {row}")
        # The original format rounds to 0.1 mm and drops trailing zeros.
        coords = [str(round(v, 4)) for v in xyz]
        positions.extend(coords)
        fields = [*coords, f"{diameter:.1f}", row["name"].upper(), "ALT-AZ"]
        lines.append("\t".join(fields) + "\n")
    return "".join(lines).encode("ascii"), ",".join(positions).encode("ascii")


def main():
    table, positions = render()
    page, count = re.subn(
        rb"(?m)^var ITRF=\[[^\]]*\];$",
        b"var ITRF=[" + positions + b"];",
        PAGE.read_bytes(),
    )
    if count != 1:
        raise ValueError("Expected one ITRF array in the interferometer page")
    TABLE.write_bytes(table)
    PACKAGE.write_bytes(table)
    PAGE.write_bytes(page)


if __name__ == "__main__":
    main()
