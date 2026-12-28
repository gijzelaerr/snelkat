# SPDX-License-Identifier: MIT
"""Replay each CASA g0 table through the wheel. Input is casa_probe.py stdout."""
import json
import sys

import numpy as np
from snel import cal_bandpass as b

sys.tracebacklimit = 0
TRIALS = {
    "normal-n0-d0": (1, 2, 3, 4, 99),
    "normal-n1-d0": (3,),
    "normal-n0-d1": (3,),
    "zero-n0-d0": (1,),
    "nan-n0-d0": (1,),
}


def decode(spec):
    flags, words = json.loads(spec)
    z = np.array(words, "<u4").view("<c8").reshape(6, 24, 2)
    m = np.array(flags, bool).reshape(z.shape)
    return z.transpose(1, 0, 2)[None], m.transpose(1, 0, 2)[None]


def compare(label, k, base, actual):
    raw, f = base
    z, m = actual
    g, y = b.fill_gaps(raw.copy(), f.copy(), k)
    shared = ~y & ~m
    new = f & shared
    with np.errstate(invalid="ignore"):
        err = np.abs(z.astype(complex) - g)
    print("M13 replay", label, "flag differences [channel,antenna,hand]",
          np.argwhere((y != m)[0]).tolist(), "shared fills", int(new.sum()))
    for part, mask in (("fill", new), ("kept", shared & ~f), ("flagged", y & m)):
        if not mask.any():
            print("M13", part, label, "empty")
            continue
        finite = mask & np.isfinite(z) & np.isfinite(g)
        print("M13", part, label, "cells", int(mask.sum()),
              "nonfinite either", np.argwhere((mask & ~finite)[0]).tolist(),
              "max finite error", float(err[finite].max()) if finite.any() else None,
              "equal bytes", z[mask].tobytes() == g[mask].tobytes())
    print("M13 values", label, "1X [channel,CASA,wheel]",
          [(int(i), complex(z[0, i, 1, 0]), complex(g[0, i, 1, 0]))
           for i in np.flatnonzero(new[0, :, 1, 0])])


def main():
    tables = {}
    for line in sys.stdin:
        if line.startswith("M13 vector "):
            _, _, label, spec = line.split(maxsplit=3)
            if label in tables:
                raise SystemExit("Duplicate table " + label)
            tables[label] = decode(spec)
    if not tables:
        raise SystemExit("No g0 vector")
    missing = []
    for group, limits in TRIALS.items():
        base = tables.get(group + "-g0.B")
        if base is None:
            missing.append(group + "-g0.B")
        for k in limits:
            label = f"{group}-g{k}.B"
            if label not in tables:
                missing.append(label)
            elif base is not None:
                compare(label, k, base, tables[label])
    if missing:
        raise SystemExit("Missing tables: " + ", ".join(missing))


if __name__ == "__main__":
    main()
