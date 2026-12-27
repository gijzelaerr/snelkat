# SPDX-License-Identifier: MIT
"""Issue #524, lead (d): the share of `cal::apply` spent before its row loop.

The same tables and (antenna, time) pairs with every baseline, and with 30
baselines per time that use each antenna once: the second needs the whole
table set-up and 1/59 of the rows. Run from the repository's root."""

import statistics as st
import sys
import time

import numpy as np

sys.path.insert(0, "tests")
import test_cal_apply as T
from snel import cal_apply

T.NANT, T.NTIME, T.NCHAN = 60, 9, 1024
rng = np.random.default_rng(1)
data, flag, tm, a1, a2 = T.chunk(rng)
tabs = T.tables(rng, tm)
few = np.flatnonzero((a1 % 2 == 0) & (a2 == a1 + 1))
print("rows", len(tm), "few", len(few))
f = T.freqs(1024)


def t(rows, names, th):
    x = [v[rows] for v in (data, flag, tm, a1, a2)]
    out = []
    for _ in range(15):
        s = time.perf_counter()
        cal_apply.apply(*x, f, [tabs[n] for n in names], threads=0, nant=60)
        out.append(time.perf_counter() - s)
    return 1e3 * st.median(out)


allr = slice(None)
for names in (["K", "G", "B"], ["K"], ["G"], ["B"]):
    A, B, Z = t(allr, names, 0), t(few, names, 0), t(few[:1], names, 0)
    print(
        names,
        f"all {A:.1f} ms, few rows (same table set-up) {B:.1f} ms, share {B / A:.1%}, one row {Z:.2f}",
    )
