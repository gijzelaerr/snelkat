# SPDX-License-Identifier: MIT
"""M27 exports only. Compare an independent, named XYZ survey supplied on stdin."""

import hashlib
import math
import sys
from pathlib import Path

# Numbering and mounts are fixture conventions. See the evidence ledger.
LAYOUT = {
    "meerkat": (64, "M{:03}", 13.5, "ALT-AZ"),
    "kat7": (7, "ANT-{}", 12, "ALT-AZ"),
    "wsrt": (14, "ANT-{}", 25, "EQUATORIAL"),
    "vla-c": (27, "vla-{:02}", 25, "ALT-AZ"),
}


def check(key, action):
    root = Path(__file__).resolve().parents[3]
    count, fmt, diameter, mount = LAYOUT[key]
    names = [fmt.format(i) for i in range(count)]
    data = (root / "data" / f"{key}.itrf.txt").read_bytes()
    records = [line.split() for line in data.decode().splitlines()]
    if len(records) != count:
        raise ValueError("row count")
    old = {}
    for name, (x, y, z, d, label, kind) in zip(names, records):
        if (float(d), label, kind) != (diameter, name, mount):
            raise ValueError(f"metadata at {key} {name}")
        old[name] = tuple(map(float, (x, y, z)))

    if action == "inventory":
        ds = [math.dist(old[a], old[b]) for a in names for b in names if a < b]
        print(key, count, names[0], names[-1], diameter, mount, f"{min(ds):.3f}", f"{max(ds):.3f}",
              hashlib.sha256(data).hexdigest())
        return

    # Normalized survey records are case-sensitive. Never fit, permute or round to the oracle.
    survey = {}
    for line in sys.stdin:
        name, x, y, z = line.split()
        xyz = tuple(map(float, (x, y, z)))
        if name in survey or not all(map(math.isfinite, xyz)):
            raise ValueError(f"invalid or repeated {name}")
        survey[name] = xyz
    if survey.keys() != old.keys():
        raise ValueError(f"check station IDs {sorted(survey.keys() ^ old.keys())}")
    errors = {name: math.dist(survey[name], old[name]) for name in names}
    if action == "compare":
        print(key, "max m", max(errors.values()))
        for name, error in errors.items():
            if error:
                print(name, "new minus old m", *(a - b for a, b in zip(survey[name], old[name])),
                      "norm", error, "pass", error <= 0.001)
    elif action == "emit":
        if max(errors.values()) > 0.001:
            raise ValueError("fails 1 mm gate")
        for name in names:
            print(*survey[name], diameter, name, mount, sep="\t")
    else:
        raise ValueError("use compare or emit with a named array")


if __name__ == "__main__":
    try:
        if len(sys.argv) == 1:
            for array in LAYOUT:
                check(array, "inventory")
        else:
            check(*sys.argv[1:])
    except BaseException as exc:
        print(type(exc).__name__, str(exc))
        sys.exit(1)
