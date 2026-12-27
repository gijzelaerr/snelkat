#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Issue #540 step 1 (research/weights-sigma-540.md): how WEIGHT_SPECTRUM and
1/SIGMA_SPECTRUM^2 relate in a Measurement Set. Read only.

    python measure540.py find ROOT [ROOT ...]     MSs that hold both columns
    python measure540.py measure MS [MS ...]      one JSON record per MS

`measure` reads every row (`--rows N`: N rows in blocks spread evenly over
the MS) and forms r = WEIGHT_SPECTRUM * SIGMA_SPECTRUM^2 in float64 on every
cell with a positive weight and a finite positive sigma, flagged or not. It
records the quantiles of r, the extremes per channel, per baseline and per
field, the cells where one column is usable and the other is not, and the
same for WEIGHT against 1/SIGMA^2.
"""

import argparse
import json
import os
import sys
from functools import partial
from pathlib import Path

import numpy as np
from snel import core_ms

COLS = ("WEIGHT_SPECTRUM", "SIGMA_SPECTRUM")
CHUNK = 20000


def find(roots):
    for root in roots:
        for d, subs, files in os.walk(root):
            if "table.dat" not in files:
                continue
            subs[:] = []  # a table: its subtables are not MSs
            try:
                with core_ms.open_table(d) as t:
                    names = set(dict(t.columns))
                    rows = t.nrows
            except Exception as exc:  # noqa: BLE001
                print(f"unreadable\t{d}\t{exc}", file=sys.stderr)
                continue
            if set(COLS) <= names and "DATA" in names:
                print(f"{rows}\t{d}")


def starts(nrow, want):
    """(start, count) blocks: every row, or `want` rows spread evenly."""
    if not want or want >= nrow:
        return [(s, min(CHUNK, nrow - s)) for s in range(0, nrow, CHUNK)]
    size = max(1, min(2000, want))
    n = max(1, want // size)
    return [
        (int(s), size) for s in np.unique(np.linspace(0, nrow - size, n, dtype=int))
    ]


def ratio(w, s):
    """r on usable cells (NaN elsewhere) and the usable masks."""
    w, s = np.asarray(w, np.float64), np.asarray(s, np.float64)
    gw, gs = np.isfinite(w) & (w > 0), np.isfinite(s) & (s > 0)
    with np.errstate(over="ignore", invalid="ignore"):
        r = np.where(gw & gs, w * s * s, np.nan)
    return r, gw, gs


class Extremes:
    """min and max of r per key (channel, baseline, field)."""

    def __init__(self):
        self.d = {}

    def add(self, key, lo, hi):
        a, b = self.d.get(key, (np.inf, -np.inf))
        self.d[key] = (min(a, float(lo)), max(b, float(hi)))

    def worst(self, n=5):
        k = sorted(
            self.d, key=lambda k: -max(abs(self.d[k][0] - 1), abs(self.d[k][1] - 1))
        )
        return [{"key": x, "min": self.d[x][0], "max": self.d[x][1]} for x in k[:n]]

    def off(self, tol):
        return sum(max(abs(a - 1), abs(b - 1)) > tol for a, b in self.d.values())


def measure(ms, want):
    rng = np.random.default_rng(540)
    sample, chan, base, field = [], None, Extremes(), Extremes()
    rec = {
        "ms": str(ms), "cells": 0, "usable": 0, "within_1e-6": 0,
        "weight_only": 0, "sigma_only": 0, "neither": 0,
    }  # fmt: skip
    rowmax = 0.0
    with core_ms.open_table(ms) as t:
        nrow = t.nrows
        blocks = starts(nrow, want)
        for s, n in blocks:
            get = partial(t.getcol, startrow=s, nrow=n)
            r, gw, gs = ratio(get(COLS[0]), get(COLS[1]))
            rr, _, _ = ratio(get("WEIGHT"), get("SIGMA"))
            a1, a2, f = (
                np.asarray(get(c)) for c in ("ANTENNA1", "ANTENNA2", "FIELD_ID")
            )
            rec["cells"] += r.size
            rec["usable"] += int((gw & gs).sum())
            rec["within_1e-6"] += int((np.abs(r - 1) <= 1e-6).sum())
            rec["weight_only"] += int((gw & ~gs).sum())
            rec["sigma_only"] += int((~gw & gs).sum())
            rec["neither"] += int((~gw & ~gs).sum())
            if np.isfinite(rr).any():
                rowmax = max(rowmax, float(np.nanmax(np.abs(rr - 1))))
            lo = np.where(np.isnan(r), np.inf, r)
            hi = np.where(np.isnan(r), -np.inf, r)
            c = np.stack([lo.min((0, 2)), hi.max((0, 2))])
            chan = c if chan is None else np.stack(
                [np.minimum(chan[0], c[0]), np.maximum(chan[1], c[1])]
            )  # fmt: skip
            rlo, rhi = lo.min((1, 2)), hi.max((1, 2))
            for key, ext in ((a1 * 100000 + a2, base), (f, field)):
                for k in np.unique(key):
                    m = key == k
                    if np.isfinite(rlo[m].min()):
                        name = f"{k // 100000}-{k % 100000}" if ext is base else int(k)
                        ext.add(name, rlo[m].min(), rhi[m].max())
            ok = r[np.isfinite(r)]
            sample.append(rng.choice(ok, min(ok.size, 50000), replace=False))
    x = np.concatenate(sample) if sample else np.zeros(0)
    rec["rows"], rec["rows_read"] = nrow, sum(n for _, n in blocks)
    if x.size:
        q = (0, 0.1, 1, 50, 99, 99.9, 100)
        rec["r_percentiles"] = dict(zip(map(str, q), np.percentile(x, q).tolist()))
    cx = Extremes()
    for i in range(0 if chan is None else chan.shape[1]):
        if np.isfinite(chan[0, i]):
            cx.add(i, chan[0, i], chan[1, i])
    for name, ext in (("channel", cx), ("baseline", base), ("field", field)):
        rec[name] = {"n": len(ext.d), "off_1e-6": ext.off(1e-6), "worst": ext.worst()}
    rec["row_weight_max_abs_err"] = rowmax
    return rec


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="do", required=True)
    sub.add_parser("find").add_argument("roots", nargs="+")
    m = sub.add_parser("measure")
    m.add_argument("ms", nargs="+", type=Path)
    m.add_argument("--rows", type=int, default=0, help="0 (default): every row")
    a = p.parse_args(argv)
    if a.do == "find":
        find(a.roots)
    else:
        print(json.dumps([measure(ms, a.rows) for ms in a.ms], indent=1))


if __name__ == "__main__":
    main()
