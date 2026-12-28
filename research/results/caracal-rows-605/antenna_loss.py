# SPDX-License-Identifier: MIT
"""Read row C smoke flags and native solution flags. Write counts and shares to stdout.

    python antenna_loss.py K/output/caltables post/K-flags-cal.npz [--scans]
    python antenna_loss.py K/output/caltables post/K-flags-cal.npz --groups post/antennas.json

Run with the smoke's snelkat Python. The NPZ uses antenna name suffixes, while
each table uses its own ANTENNA and FIELD indices. A missing scan has no rows.
"""

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

# obsinfo/d-cut-obsinfo.txt:11-18, 1953 cross-baselines per integration.
SCANS = {"J1939-6342": {1: 8, 10: 8}, "J1609+2641": {3: 15, 5: 15, 6: 5, 8: 5}}
# logs-20261228-064504/log-caracal.txt:3932,5981 (In) and 6506,6585 (Out).
SNAPSHOTS = {
    ((178708260, 511967232), (909936240, 1279918080)): "flag_after",
    ((253884796, 511967232), (1254994080, 1279918080)): "crosscal_after",
}
TABLES = (
    "primary.K0",
    "primary.G0",
    "primary.B0",
    "primary.K1",
    "primary.G1",
    "primary.B1",
    "secondary.K0",
    "secondary.G0",
    "secondary.K1",
    "primary_append-0.G1",
    "secondary.F0",
)


def selections(scan):
    yield "all", np.arange(len(scan))
    for number in np.unique(scan):
        yield str(number), np.flatnonzero(scan == number)


def visibility_counts(data, scans=SCANS):
    """Count correlation flags. On m000 links also count dumps above 80% in any-pol flags."""
    a, b, time, field = (data[k] for k in ("a", "b", "t", "f"))
    packed = data["flags"]
    channels, pols = data["shape"]
    width = int(channels * pols)
    cross = a != b
    count = np.empty(len(a), np.int64)
    for start in range(0, len(a), 2048):
        s = slice(start, start + 2048)
        count[s] = np.unpackbits(packed[s], axis=1, count=width).sum(axis=1)
    for q, name in enumerate(data["fields"]):
        rows = np.flatnonzero((field == q) & cross)
        times, index = np.unique(time[rows], return_inverse=True)
        schedule = scans[name]
        if len(times) != sum(schedule.values()):
            raise ValueError(f"{name}: unexpected number of smoke integrations")
        scan = np.repeat(list(schedule), list(schedule.values()))[index]
        for label, sel in selections(scan):
            r = rows[sel]
            yield (name, label, "all", "flag"), (count[r].sum(), len(r) * width)
            for ant in np.union1d(a[r], b[r]):
                key = name, label, f"m{ant:03d}"
                mine = r[(a[r] == ant) | (b[r] == ant)]
                yield (*key, "flag"), (count[mine].sum(), len(mine) * width)
                if ant == 0:
                    continue
                ref = mine[(a[mine] == 0) | (b[mine] == 0)]
                if len(ref):
                    yield (*key, "m000_flag"), (count[ref].sum(), len(ref) * width)
                    flags = np.unpackbits(packed[ref], axis=1, count=width)
                    bad = flags.reshape(len(ref), channels, pols).any(axis=2)
                    over = 5 * bad.sum(axis=1) > 4 * channels
                    yield (*key, "m000_over80"), (over.sum(), len(ref))


def solution_counts(antenna, field, scan, flags):
    """Native FLAG, over the written channels and hands only, including copied primary rows."""
    count = flags.sum(axis=(1, 2))
    width = int(np.prod(flags.shape[1:]))
    for name in np.unique(field):
        rows = np.flatnonzero(field == name)
        for label, sel in selections(scan[rows]):
            r = rows[sel]
            yield (name, label, "all", "flag"), (count[r].sum(), len(r) * width)
            for ant in np.unique(antenna[r]):
                mine = r[antenna[r] == ant]
                yield (name, label, ant, "flag"), (count[mine].sum(), len(mine) * width)


def group_counts(rows, lost):
    """Group both fields by final J1609 loss. Cross-pairs contribute at each endpoint."""
    sums = defaultdict(lambda: (0, 0))
    for (field, scan, ant, metric), (n, total) in rows:
        if ant == "all":
            yield (field, scan, ant, metric), (n, total)
            continue
        group = field, scan, "lost" if ant in lost else "kept"
        key = (*group, metric)
        a, b = sums[key]
        sums[key] = a + n, b + total
        if metric == "flag":
            key = (*group, "fully_flagged")
            a, b = sums[key]
            sums[key] = a + int(n == total), b + 1
    yield from sums.items()


def read_table(path):
    from snel import core_ms

    with core_ms.open_table(path / "ANTENNA") as t:
        ants = t.getcol("NAME")
    with core_ms.open_table(path / "FIELD") as t:
        fields = t.getcol("NAME")
    with core_ms.open_table(path) as t:
        return solution_counts(
            ants[t.getcol("ANTENNA1")],
            fields[t.getcol("FIELD_ID")],
            t.getcol("SCAN_NUMBER"),
            t.getcol("FLAG"),
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("caltables", type=Path)
    parser.add_argument("flags", type=Path)
    parser.add_argument(
        "--scans", action="store_true", help="also emit per-scan counts"
    )
    parser.add_argument(
        "--groups", type=Path, help="group by J1609 loss in antennas.json"
    )
    args = parser.parse_args()
    with np.load(args.flags) as data:
        counts = dict(visibility_counts(data))
    totals = tuple(counts[name, "all", "all", "flag"] for name in SCANS)
    if totals not in SNAPSHOTS:
        raise ValueError(f"FLAG counts {totals} match neither logged snapshot")

    lost = None
    if args.groups:
        outcome = json.loads(args.groups.read_text(encoding="utf-8"))
        lost = set(outcome["fields"]["J1609+2641"]["lost"])
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(
        ("step", "field", "scan", "antenna", "metric", "count", "total", "share")
    )

    def emit(step, rows):
        if lost is not None:
            rows = group_counts(rows, lost)
        for key, (n, total) in rows:
            if args.scans or key[1] == "all":
                out.writerow((step, *key, n, total, f"{n / total:.9f}"))

    emit(SNAPSHOTS[totals], counts.items())
    for suffix in TABLES:
        paths = [p for p in args.caltables.glob(f"*_{suffix}") if p.is_dir()]
        if not paths and suffix == "primary_append-0.G1":
            continue  # Intermediate copy before fluxscale, if retained.
        (path,) = paths
        emit(suffix, read_table(path))


if __name__ == "__main__":
    main()
