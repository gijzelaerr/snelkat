# SPDX-License-Identifier: MIT
"""k_zero_start timing (research/k-b-defaults-94.md section 11). nash only; run by the Python of
the snelkat build it measures, inside one exclusive hold per chain:

    VENV/bin/python timing94.py run OUT avg     # off on on off, and a third pair when needed
    VENV/bin/python timing94.py run OUT full
    VENV/bin/python timing94.py score OUT       # OUT/result.json, with the frozen reading

A finished run is not repeated. `tools/dev_bench.py` makes, times, hashes and removes each copy.
"""

import json
import os
import statistics
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
BENCH = HERE.parents[2] / "tools/dev_bench.py"
BIND = [
    "numactl",
    "--physcpubind=" + ",".join(map(str, range(5, 36, 2))),
    "--membind=1",
]
CHAINS = {"avg": [], "full": ["calibrate.average_time=false"]}
ORDER = ["off-1", "on-1", "on-2", "off-2"]
THIRD = ["off-3", "on-3"]
SPREAD, UNDECIDED = 0.02, 0.04
EXTRA = []  # further dev_bench arguments; empty on nash


def bench(root, chain, name):
    p = root / chain / name / "bench.json"
    return json.loads(p.read_text()) if p.exists() else None


def complete(b):
    """A finished bench: dev_bench writes `total_seconds` last."""
    return bool(b) and "total_seconds" in b and b["stages"]["calibrate"]["rc"] == 0


def ratios(benches, key):
    """on over off for every complete pair."""
    out = []
    for k in "123":
        off, on = benches.get(f"off-{k}"), benches.get(f"on-{k}")
        if off and on:
            a, b = (x["stages"]["calibrate"][key] for x in (off, on))
            if a and b:
                out.append(b / a)
    return out


def spread(x):
    return max(x) - min(x) if len(x) > 1 else float("inf")


def load(root, chain):
    got = {n: bench(root, chain, n) for n in ORDER + THIRD}
    return {n: b for n, b in got.items() if complete(b)}


def one(root, chain, name):
    out = root / chain / name
    if complete(bench(root, chain, name)):
        return
    if out.exists():
        out.rename(out.with_name(f"{name}.old-{int(time.time())}"))
    out.parent.mkdir(parents=True, exist_ok=True)
    sets = [
        *CHAINS[chain],
        *(["calibrate.k_zero_start=true"] if name[:2] == "on" else []),
    ]
    cmd = [*BIND, sys.executable, str(BENCH), "dev-cal", "--out", str(out), "--threads", "16",
           "--sync", "--snel-cli", str(Path(sys.executable).with_name("snel")), *EXTRA]  # fmt: skip
    for s in sets:
        cmd += ["--set", s]
    env = dict(os.environ, OPENBLAS_NUM_THREADS="16", MKL_NUM_THREADS="16")
    print(time.strftime("%FT%T%z"), chain, name, flush=True)
    subprocess.run(cmd, check=True, env=env)


def run(root, chain):
    for name in ORDER:
        one(root, chain, name)
    if spread(ratios(load(root, chain), "seconds")) > SPREAD:
        for name in THIRD:
            one(root, chain, name)


# ---- what changed --------------------------------------------------------------------------------
def hashes(b):
    s = b["stages"]["calibrate"]
    return {(k, f): h for k in ("sha256", "ms_sha256", "flagversions_sha256")
            for f, h in (s.get(k) or {}).items()}  # fmt: skip


def differing(a, b):
    x, y = hashes(a), hashes(b)
    return sorted({f for _, f in x.keys() | y.keys() if x.get((_, f)) != y.get((_, f))})


def kept(summary):
    """{(term, field): intervals the key took from its second run}, and which steps had the key."""
    out = {}
    for step in summary["steps"]:
        for s in step.get("solutions", ()):
            if "zero_start_intervals" in s:
                out[step["name"], s["field_id"]] = s["zero_start_intervals"]
    return out


def delays(path):
    """A K table as {(field, time): delays (antenna, parameter)}, flagged ones nan."""
    from snel import core_ms

    with core_ms.open_table(str(path)) as t:
        v = np.asarray(t.getcol("FPARAM"), float)
        v = np.where(np.asarray(t.getcol("FLAG"), bool), np.nan, v).reshape(len(v), -1)
        f, when, a = (np.asarray(t.getcol(c)) for c in ("FIELD_ID", "TIME", "ANTENNA1"))
    out = {}
    for field in np.unique(f):
        for x in np.unique(when[f == field]):
            k = np.flatnonzero((f == field) & (when == x))
            out[int(field), float(x)] = v[k[np.argsort(a[k], kind="stable")]]
    return out


def k_changes(off, on, intervals):
    """Changes of one K table: per kept interval the largest change (ns), and the intervals that
    changed without being kept. `intervals` is {field: kept interval numbers}, in time order."""
    listed, other = [], []
    for field in sorted({f for f, _ in off}):
        times = sorted(t for f, t in off if f == field)
        for i, t in enumerate(times):
            a, b = off[field, t], on.get((field, t))
            same = b is not None and np.array_equal(a, b, equal_nan=True)
            if i in intervals.get(field, ()):
                d = np.abs(b - a) if b is not None else np.array([np.nan])
                listed.append({"field": field, "interval": i, "flags_changed": b is None or
                               bool((np.isnan(a) != np.isnan(b)).any()),
                               "max_change_ns": float(np.nanmax(d)) if np.isfinite(d).any() else None})  # fmt: skip
            elif not same:
                other.append({"field": field, "interval": i})
    return listed, other


def check(root, chain, got):
    """Section 11's checks 1 to 3."""
    out = {"off_repeats": not differing(got["off-1"], got["off-2"]),
           "differing": differing(got["off-1"], got["on-1"])}  # fmt: skip
    d = {n: root / chain / n / "run/calibrate" for n in ("off-1", "on-1")}
    summary = json.loads((d["on-1"] / "summary.json").read_text())
    took = kept(summary)
    out["k_solves_with_the_key"] = len(took)
    out["kept"], out["changed_elsewhere"] = [], []
    if not any(took.values()):
        out["ok"] = out["off_repeats"] and bool(took) and all(
            f.endswith(".json") for f in out["differing"])  # fmt: skip
        return out
    for t in summary["tables"]:
        if t["type"] != "K":
            continue
        rel = Path(t["path"]).name
        listed, other = k_changes(
            *(delays(d[n] / rel) for n in ("off-1", "on-1")),
            {f: v for (name, f), v in took.items() if name == t["name"]},
        )
        out["kept"] += [{"table": t["name"], **x} for x in listed]
        out["changed_elsewhere"] += [{"table": t["name"], **x} for x in other]
    out["ok"] = out["off_repeats"] and not out["changed_elsewhere"]
    return out


def reading(ok, wall, rss):
    """Section 11's rule. `wall` and `rss`: per chain, the on/off ratios of its pairs."""
    if not ok:
        return "no recommendation: a check fails, find the cause"
    if any(
        spread(x) > SPREAD and len(x) < 3 or spread(x) > UNDECIDED
        for x in wall.values()
    ):
        return "not decided: the pairs disagree"
    if not all(rss.values()):
        return "not decided: no peak memory (/usr/bin/time is missing)"
    w, m = (max(statistics.median(x) for x in r.values()) for r in (wall, rss))
    if w > 1.15:
        return "keep off"
    if w > 1.05 or m > 1.05:
        return "to the owner without a recommendation"
    return "recommend on"


def score(root):
    got = {c: load(root, c) for c in CHAINS}
    checks = {c: check(root, c, g) for c, g in got.items()}
    wall, rss, cpu = ({c: ratios(g, k) for c, g in got.items()}
                      for k in ("seconds", "max_rss_gb", "cpu_seconds"))  # fmt: skip
    keep = ("seconds", "cpu_seconds", "max_rss_gb", "note")
    res = {"runs": {c: {n: {"snel": b["snel_version"], "host_load": b["host_load"],
                            **{k: b["stages"]["calibrate"].get(k) for k in keep}}
                        for n, b in g.items()} for c, g in got.items()},
           "on_over_off": {"wall": wall, "cpu": cpu, "peak_rss": rss}, "checks": checks,
           "reading": reading(all(c["ok"] for c in checks.values()), wall, rss)}  # fmt: skip
    (root / "result.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps({k: res[k] for k in ("on_over_off", "checks", "reading")}))


if __name__ == "__main__":
    if sys.argv[1:2] == ["run"] and len(sys.argv) == 4 and sys.argv[3] in CHAINS:
        run(Path(sys.argv[2]), sys.argv[3])
    elif sys.argv[1:2] == ["score"] and len(sys.argv) == 3:
        score(Path(sys.argv[2]))
    else:
        sys.exit(__doc__)
