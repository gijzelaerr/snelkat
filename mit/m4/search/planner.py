# SPDX-License-Identifier: MIT
"""O12 training, holdout and disjoint whole-field validation for round 3."""

import itertools
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sweep import RATIOS, field, scan

print("# SPDX-License-Identifier: MIT")
guard = "--guard" in sys.argv
print(
    "# fixed w edge 0.2"
    if guard
    else "scan W sigma beta/W train valid 48-64 64-96 96-192"
)
widths = (5, 7, 9) if "--odd" in sys.argv else (6, 8, 10, 12, 14, 16)
for width, sigma in itertools.product(widths, (1.5, 1.75, 2, 2.5)):
    results = {}
    for ratio in RATIOS:
        row = scan(width, ratio, sigma)
        results[ratio] = row
        if not guard:
            print("scan", width, sigma, ratio / 100, *(f"{v:.12e}" for v in row))
    winner = min(RATIOS, key=lambda r: results[r][0])
    rows = []
    for shape, center, signs, shift in (
        ((24, 24), (0, 0), (1, 1, 1), False),
        ((18, 32), (0.026, -0.011), (-1, 1, -1), True),
        ((34, 14), (-0.017, 0.039), (1, -1, 1), False),
        ((26, 22), (0.013, 0.021), (-1, -1, -1), True),
    ):
        edge = 0.2 if guard else 0.5 / sigma
        row = field(width, winner, sigma, shape, center, signs, shift, edge)
        rows.append(row)
        print(
            "field",
            width,
            sigma,
            winner / 100,
            *shape,
            *center,
            *signs,
            int(shift),
            *(f"{v:.12e}" for v in row),
        )
    assert max(r[-1] for r in rows) <= 1e-11
    assert min(r[3] for r in rows) >= 1e-10
    print(
        "winner",
        width,
        sigma,
        winner / 100,
        *(
            f"{v:.6e}"
            for v in (
                *results[winner][:2],
                max(r[1] for r in rows),
                max(r[2] for r in rows),
                max(r[-1] for r in rows),
            )
        ),
        flush=True,
    )
