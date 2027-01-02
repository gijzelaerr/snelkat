# SPDX-License-Identifier: MIT
"""Reduce saved calls only. All time columns are indicative on shared glacier."""

import json
import sys
from pathlib import Path
from statistics import mean, median

import numpy as np
from bench.probe6 import COUNT, SETTINGS


def read(name, workers):
    path = Path(f"bench/{name}6-{workers}.txt")
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    repeats = 2 if workers == 1 else 3
    expected = {
        "wheel": 4 * (1 + 9 * repeats),
        "control": 4 * (1 + 5 * 2),
        "support": 6 * (1 + 3 * 2),
        "m4-": 4 * (1 + repeats) * 4,
        "positive": 32,
        "fixed": 32,
        "fixed-positive": 32,
    }
    assert len(rows) == expected[name]
    assert all(
        r["indicative"] and r["host"] == "glacier" and r["workers"] == workers
        for r in rows
    )
    return rows


def table(title, headers, rows):
    print(f"\n## {title}\n")
    print("|", " | ".join(headers.split()), "|")
    print("|" + "---|" * len(headers.split()))
    for row in rows:
        assert len(row) == len(headers.split())
        print(
            "|"
            + "|".join(str(x) if isinstance(x, str) else f"{x:.1f}" for x in row)
            + "|"
        )


def key(row):
    return row["size"], row["bits"]


def fmt(x):
    return f"{min(x):.0f}..{max(x):.0f}"


def detail(row):
    workers = row["workers"]
    wall = row["wall"]
    assert wall["columns"][1] == wall["phase"][1] == row["plan"]["nplanes"]
    assert wall["scan"][1] == (
        1 if row.get("fixed") else (4 if row["bits"] == 32 else 3)
    )
    assert len(row["tasks"]) == workers

    def w(*names):
        return sum(wall.get(k, [0])[0] for k in names) / COUNT

    def a(*names):
        return sum(t.get(k, [0])[0] for k in names for t in row["tasks"]) / (
            workers * COUNT
        )

    data = {
        "in": row["before"] / COUNT + w("checks"),
        "plan": w("geometry", "plan") - w("checks"),
        "cache": w("response"),
        "make": w("records"),
        "sort": w("sort"),
        "bin": w("bins"),
        "stage": w("staging", "flush"),
        "tile": a("packet"),
        "FFT": w("fft_setup") + a("row_fft", "column_fft"),
        "turn": a("load", "store"),
        "phase": a("advance", "restart"),
        "image": a("embed", "accumulate"),
        "finish": w("finish") + row["after"] / COUNT,
        "alloc": w("schedule", "planes", "allocate", "release") - w("fft_setup"),
        "zero": w("zero") + a("padding", "row_zero"),
    }
    gaps = [
        w(parent) - a(*children.split())
        for parent, children in (
            ("dispatch", "packet"),
            ("rows", "row_fft row_zero"),
            ("columns", "load column_fft store"),
            ("phase", "advance restart"),
            ("image", "accumulate embed padding"),
        )
    ]
    assert min(gaps) >= -0.001
    data["gap"] = sum(gaps)
    data["rest"] = row["ns"] / COUNT - sum(data.values())
    assert data["rest"] >= -0.001
    data["all"] = row["ns"] / COUNT
    assert data["rest"] < 0.05 * data["all"], "more than 5% of wall unclassified"
    # A separate grouping by spans, independent of the leaf allocation.
    count = (
        w("geometry", "plan", "records", "sort", "bins", "staging", "flush", "dispatch")
        + row["before"] / COUNT
    )
    plane = w("rows", "columns", "phase", "image")
    extra = [
        w("scan"),
        w("permute"),
        w("dispatch"),
        a("packet"),
        w("rows"),
        w("columns"),
        a("load"),
        a("store"),
        a("restart"),
        a("advance"),
        w("image"),
        w("zero"),
        w("release"),
    ]
    return data, [count, plane], extra, gaps


def occupancy(rows, stages):
    slots, busy = 0, 0
    for r in rows:
        for name in stages:
            n, _, tags = r["samples"].get(name, [0, {}, {}])
            slots += n * r["workers"]
            busy += n * r["workers"] - tags.get("outside", 0)
    return 100 * busy / slots


def avg(rows):
    return [mean(col) for col in zip(*rows, strict=True)]


def fit(rows, op):
    idx = "DV".index(op)
    groups = {}
    for r in rows:
        if r["arm"] == "wheel":
            groups.setdefault(r["case"], []).append(r)

    def time(r):
        return r["ns"][idx] / COUNT

    def times(*labels):
        return [time(r) for label in labels for r in groups[label]]

    def p(case):
        return groups[case][0]["plan"]

    base = p("base")
    assert all(
        r["plan"] == base
        for c in ("end", "base", "force", "positive")
        for r in groups[c]
    )
    for c in (
        "thin",
        "twice",
        "narrow",
        "wide",
        "crop",
        "crop_low",
        "crop_mid",
        "crop_high",
    ):
        assert all(p(c)[k] == base[k] for k in ("supp", "nu", "nv", "kernel_index"))
    assert all(p(c)["nplanes"] == base["nplanes"] for c in ("thin", "twice"))
    for case, rr in groups.items():
        assert all(r["plan"] == p(case) and r["hashes"] == rr[0]["hashes"] for r in rr)

    def slope(labels, field):
        x = np.array([p(c)[field] / base[field] for c in labels])
        y = np.array([times(c) for c in labels])
        # Independent lines per repeat. Report mean slope, preserve the range.
        design = np.column_stack([np.ones(len(x)), x])
        coef = np.linalg.lstsq(design, y, rcond=None)[0]
        return coef[1], np.sqrt(np.mean((design @ coef - y) ** 2))

    b, b_err = slope(["thin", "force", "twice"], "nvis")
    c, c_err = slope(["narrow", "force", "wide"], "nplanes")
    small, _ = slope(["crop_low", "crop_mid", "crop_high"], "nplanes")
    checks = next(r["ns"] for r in rows if r["arm"] == "checks")
    check = median(checks[1:]) / COUNT
    full = median(times("base", "end"))
    forced = mean(times("force"))
    baseline = groups["base"] + groups["end"]
    idle = 100 * (
        1
        - sum(r["cpu"][idx] for r in baseline)
        / (rows[0]["workers"] * sum(r["ns"][idx] for r in baseline))
    )
    control = [
        check,
        mean(times("empty")),
        full - forced,
        mean(times("crop")),
        mean(times("accuracy")),
        mean(times("positive")),
        fmt(times("base", "end")),
        times("warm")[0] - full,
        idle,
    ]
    return [
        full,
        mean(b),
        mean(c),
        full - mean(b) - mean(c),
        fmt(b),
        fmt(c),
        b_err,
        c_err,
        mean(small),
        mean(c) - mean(small),
    ], control


def support_fit(rows, bits, op, width, measured):
    idx = "DV".index(op)
    selected = [r for r in rows if r["bits"] == bits and r["case"] != "auto"]
    widths, slopes = [], []
    for eps in sorted({r["eps"] for r in selected}, reverse=True):
        batch = [r for r in selected if r["eps"] == eps]
        assert len(batch) == 6
        widths.append(batch[0]["plan"]["supp"])
        x = [r["plan"]["nvis"] / COUNT for r in batch]
        y = [r["ns"][idx] / COUNT for r in batch]
        design = np.column_stack([np.ones(len(x)), x])
        slopes.append(np.linalg.lstsq(design, y, rcond=None)[0][1])
    design = np.column_stack([np.ones(len(widths)), np.array(widths) ** 3])
    intercept, rate = np.linalg.lstsq(design, slopes, rcond=None)[0]
    rms = np.sqrt(np.mean((design @ [intercept, rate] - slopes) ** 2))
    tile = rate * width**3
    return [
        "/".join(map(str, widths)),
        "/".join(f"{v:.0f}" for v in slopes),
        str(width),
        intercept,
        tile,
        rms,
        measured - intercept - tile,
    ]


def run():
    sensitivity = []
    fixed = []
    parts, extras, setup, profile, wheel, contrast, compare, signs = (
        [],
        [],
        [],
        [],
        [],
        [],
        [],
        [],
    )
    for workers in (1, 4):
        native = read("m4-", workers)
        external = read("wheel", workers) + read("control", workers)
        supports = read("support", workers)
        positive = read("positive", workers) if workers == 4 else []
        locked = (
            [read(name, 4) for name in ("fixed", "fixed-positive")]
            if workers == 4
            else []
        )
        for size, bits in SETTINGS:
            subset = [r for r in external if key(r) == (size, bits)]
            for op in "DV":
                label = f"{size}/{bits}/{workers}/{op}"
                calls = [r for r in native if key(r) == (size, bits) and r["op"] == op]
                warm = [r for r in calls if r["rep"] and r["arm"] == "clock"]
                off = [r for r in calls if r["rep"] and r["arm"] == "off"]
                cold = next(r for r in calls if not r["rep"] and r["arm"] == "clock")
                assert len(warm) == len(off) >= 2 and all(
                    r["bytes_equal"] for r in calls
                )
                assert all(
                    r["inputs"] == cold["inputs"] and r["digest"] == cold["digest"]
                    for r in calls
                )
                assert all(
                    r["inputs"] == cold["inputs"]
                    for r in subset
                    if r.get("case") == "base"
                )
                stats = [detail(r) for r in warm]
                names = list(stats[0][0])
                values = avg([s[0].values() for s in stats])
                parts.append([label, *values])
                extras.append([label, *avg([s[2] for s in stats])])
                setup.append(
                    [
                        label,
                        cold["pool_ns"] / 1000,
                        cold["wall"]["response"][0] / 1e6,
                        cold["wall"].get("field_alloc", [0])[0] / 1e6,
                        mean(r["wall"]["response"][0] for r in warm) / 1000,
                        mean(r["after"] for r in warm) / 1000,
                        mean(r["ns"] for r in off) / COUNT,
                        fmt([r["ns"] / COUNT for r in off]),
                        fmt([r["ns"] / COUNT for r in warm]),
                    ]
                )
                samples = sum(v[0] for r in warm for v in r["samples"].values())
                visits, _, bound = cold["load"]
                fraction = 100 * visits / (workers * bound)
                idle = 100 * (
                    1
                    - sum(r["cpu"] for r in off) / (workers * sum(r["ns"] for r in off))
                )
                profile.append(
                    [
                        label,
                        str(samples),
                        idle,
                        fraction,
                        *[
                            occupancy(warm, [k])
                            for k in ("dispatch", "rows", "columns", "phase", "image")
                        ],
                        *avg([s[3] for s in stats]),
                    ]
                )
                fitted, controls = fit(subset, op)
                width = next(
                    r["plan"]["supp"] for r in subset if r.get("case") == "base"
                )
                sensitivity.append(
                    [label, *support_fit(supports, bits, op, width, fitted[1])]
                )
                wheel.append([label, *fitted])
                contrast.append([label, *controls])
                count, plane = avg([s[1] for s in stats])
                compare.append(
                    [
                        label,
                        values[-1] - fitted[0],
                        count,
                        fitted[1],
                        count - fitted[1],
                        plane,
                        fitted[2],
                        plane - fitted[2],
                        values[-1] - count - plane - fitted[3],
                    ]
                )
                if workers == 4:
                    test = [
                        r
                        for r in positive
                        if key(r) == (size, bits) and r["op"] == op and r["rep"]
                    ]
                    pos = next(r for r in test if r["arm"] == "clock")
                    old = next(r for r in subset if r.get("case") == "positive")
                    assert all(
                        r["inputs"] == old["inputs"] and r["bytes_equal"] for r in test
                    )
                    trials = [
                        [
                            r
                            for r in group
                            if key(r) == (size, bits) and r["op"] == op and r["rep"]
                        ]
                        for group in locked
                    ]
                    for pairs, ref in zip(trials, (cold, pos), strict=True):
                        assert len(pairs) == 2
                        assert all(
                            r["inputs"] == ref["inputs"]
                            and r["fixed"]
                            and r["bytes_equal"]
                            for r in pairs
                        )
                        assert all(
                            r["plan"][k] == cold["plan"][k]
                            for r in pairs
                            for k in ("supp", "nu", "nv", "kernel_index", "dw")
                        )
                    before, after = [
                        next(r for r in pairs if r["arm"] == "clock")
                        for pairs in trials
                    ]
                    fixed.append(
                        [
                            label,
                            str(before["plan"]["nplanes"]),
                            str(after["plan"]["nplanes"]),
                            *[detail(r)[1][1] for r in (before, after)],
                            *[
                                next(
                                    r["ns"] / COUNT for r in pairs if r["arm"] == "off"
                                )
                                for pairs in trials
                            ],
                            mean(r["wall"]["scan"][0] / COUNT for r in warm),
                            before["wall"]["scan"][0] / COUNT,
                        ]
                    )
                    signs.append(
                        [
                            label,
                            str(cold["plan"]["nplanes"]),
                            str(pos["plan"]["nplanes"]),
                            f"{pos['plan']['supp']}/{pos['plan']['nu']}",
                            str(old["plan"]["nplanes"]),
                            plane,
                            detail(pos)[1][1],
                            mean(r["ns"] for r in off) / COUNT,
                            next(r["ns"] / COUNT for r in test if r["arm"] == "off"),
                            fitted[0],
                            controls[5],
                        ]
                    )

    print("<!-- SPDX-License-Identifier: MIT -->")
    print("# M4 round 6 · indicative measurements on glacier, shared Windows host")
    print(
        "\nEvery number is indicative. See [the protocol and column definitions](round6.md)."
    )
    print(
        "Rows give pixels / bits / workers / D (grid) or V (predict). Times in ns per baseline visibility unless marked."
    )
    table("Round 5 · measured with clocks", "case " + " ".join(names), parts)
    table(
        "Nested detail · overlaps the first table",
        "case scans cycles dispatch packets rows columns load store reset step image clears release",
        extras,
    )
    table(
        "Setup and controls",
        "case pool-µs cold-ms field-zero-ms hit-µs return-µs off off-range clock-range",
        setup,
    )
    table(
        "Profiler and gaps",
        "case samples idle% tile-cap% tile% rows% cols% phase% image% tile-gap row-gap col-gap phase-gap image-gap",
        profile,
    )
    table(
        "0.7.0 · inferred groups",
        "case auto count planes rest count-range plane-range count-RMSE plane-RMSE half-slope increment",
        wheel,
    )
    table(
        "0.7.0 · external controls",
        "case uvw empty auto−forced crop ε-only positive auto-range first−auto idle%",
        contrast,
    )
    table(
        "0.7.0 · support sensitivity only",
        "case widths slopes target intercept cubic RMSE error",
        sensitivity,
    )
    table(
        "Attribution · differences include clock overhead and model error",
        "case Δ M-count W-count Δ-count M-plane W-plane Δ-plane Δ-rest",
        compare,
    )
    table(
        "Sign distribution · w changed to its absolute value",
        "case P P+ width/side+ W-P M-plane M-plane+ M-off M-off+ W W+",
        signs,
    )
    table(
        "M4 · fixed support and grid, signed vs positive",
        "case P P+ plane plane+ off off+ auto-scans fixed-scans",
        fixed,
    )


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    run()
