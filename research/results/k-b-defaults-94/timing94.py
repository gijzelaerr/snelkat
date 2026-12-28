# SPDX-License-Identifier: MIT
"""k_zero_start timing (research/k-b-defaults-94.md section 11). nash only; run by the Python of
the snelkat build it measures, inside one exclusive hold per chain:

    VENV/bin/python timing94.py run OUT avg     # off on on off, and a third pair when needed
    VENV/bin/python timing94.py run OUT full
    VENV/bin/python timing94.py score OUT       # OUT/result.json, with the frozen reading

A finished run is not repeated. It is reused and scored only when its `identity.json` (commit, wheel,
fixture, settings) is this call's; anything else stops the script. `tools/dev_bench.py` makes, times,
hashes and removes each copy.
"""

import hashlib
import json
import math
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
# The memory limit belongs to the chain, so its off and on runs have the same one. `full` solves K on
# a whole scan (`solint: inf`): 148,428 rows x 1,024 channels need 55.1 GiB, above the default 8.
CHAINS = {
    "avg": ["data.memory_limit_gb=8"],
    "full": ["calibrate.average_time=false", "data.memory_limit_gb=64"],
}
ORDER = ["off-1", "on-1", "on-2", "off-2"]
THIRD = ["off-3", "on-3"]
SPREAD, UNDECIDED = 0.02, 0.04
THREADS = 16
EXTRA = []  # further dev_bench arguments; empty on nash
BUILD = Path(sys.prefix) / "BUILD"  # speed.build's record of the wheel in this venv


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def settings(chain, name):
    on = ["calibrate.k_zero_start=true"] if name.startswith("on") else []
    return [*CHAINS[chain], *on]


def inputs():
    """The files dev_bench.py starts from: run D's configuration and the fixture's manifest."""
    sys.path.insert(0, str(BENCH.parent))
    import dev_bench

    return (
        dev_bench.D_CFG / "uhf-dev.yaml",
        dev_bench.FIXTURES / "dev-cal/manifest.json",
    )


def identity(chain, name):
    """What a run's numbers belong to: the build and everything that was set."""
    build, (cfg, manifest) = json.loads(BUILD.read_text()), inputs()
    want = os.environ.get("K94_COMMIT", "")
    if not build["commit"].startswith(want):
        raise SystemExit(f"REFUSED: the build is {build['commit']}, not {want}")
    return {
        **{k: build[k] for k in ("commit", "wheel_sha256", "so_sha256")},
        "config_sha256": sha(cfg), "fixture_sha256": sha(manifest), "bench_sha256": sha(BENCH),
        "chain": chain, "set": settings(chain, name), "threads": THREADS, "binding": BIND,
        "extra": EXTRA,
    }  # fmt: skip


def own(root, chain, name):
    """Stop unless the finished run NAME was made by this build with these settings."""
    p, want = root / chain / name / "identity.json", identity(chain, name)
    got = json.loads(p.read_text()) if p.exists() else {}
    if got != want:
        keys = sorted(k for k in want.keys() | got.keys() if want.get(k) != got.get(k))
        raise SystemExit(f"REFUSED: {p.parent} differs in {', '.join(keys)}")


def bench(root, chain, name):
    p = root / chain / name / "bench.json"
    return json.loads(p.read_text()) if p.exists() else None


def complete(b):
    """A finished bench: dev_bench writes `total_seconds` last."""
    return bool(b) and "total_seconds" in b and b["stages"]["calibrate"]["rc"] == 0


def ratios(benches, key):
    """on over off for every complete pair; nan where a run has no such number."""
    out = []
    for k in "123":
        off, on = benches.get(f"off-{k}"), benches.get(f"on-{k}")
        if off and on:
            a, b = (x["stages"]["calibrate"].get(key) for x in (off, on))
            out.append(b / a if a and b else math.nan)
    return out


def spread(x):
    fine = len(x) > 1 and all(map(math.isfinite, x))
    return max(x) - min(x) if fine else math.inf


def load(root, chain):
    got = {n: bench(root, chain, n) for n in ORDER + THIRD}
    got = {n: b for n, b in got.items() if complete(b)}
    for n in got:
        own(root, chain, n)
    return got


def one(root, chain, name):
    out = root / chain / name
    if complete(bench(root, chain, name)):
        return own(root, chain, name)
    if out.exists():
        out.rename(out.with_name(f"{name}.old-{int(time.time())}"))
    out.parent.mkdir(parents=True, exist_ok=True)
    made = identity(chain, name)
    cmd = [*BIND, sys.executable, str(BENCH), "dev-cal", "--out", str(out), "--threads", str(THREADS),
           "--sync", "--snel-cli", str(Path(sys.executable).with_name("snel")), *EXTRA]  # fmt: skip
    for s in made["set"]:
        cmd += ["--set", s]
    env = dict(
        os.environ, OPENBLAS_NUM_THREADS=str(THREADS), MKL_NUM_THREADS=str(THREADS)
    )
    print(time.strftime("%FT%T%z"), chain, name, flush=True)
    subprocess.run(cmd, check=True, env=env)
    (out / "identity.json").write_text(json.dumps(made, indent=1) + "\n")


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
    """A K table as {(field, time): delays (antenna, parameter)}, flagged ones nan, and the number
    of delays that are not finite though not flagged."""
    from snel import core_ms

    with core_ms.open_table(str(path)) as t:
        v = np.asarray(t.getcol("FPARAM"), float)
        flag = np.asarray(t.getcol("FLAG"), bool)
        bad = int((~np.isfinite(v) & ~flag).sum())
        v = np.where(flag, np.nan, v).reshape(len(v), -1)
        f, when, a = (np.asarray(t.getcol(c)) for c in ("FIELD_ID", "TIME", "ANTENNA1"))
    out = {}
    for field in np.unique(f):
        for x in np.unique(when[f == field]):
            k = np.flatnonzero((f == field) & (when == x))
            out[int(field), float(x)] = v[k[np.argsort(a[k], kind="stable")]]
    return out, bad


def k_changes(off, on, intervals):
    """Changes of one K table: per kept interval the largest change (ns), and the intervals that
    changed without being kept, or that only one run has. `intervals` is {field: kept interval
    numbers}, in time order."""
    listed, other = [], []
    for field in sorted({f for f, _ in off.keys() | on.keys()}):
        times = sorted(t for f, t in off.keys() | on.keys() if f == field)
        for i, t in enumerate(times):
            a, b = off.get((field, t)), on.get((field, t))
            both = a is not None and b is not None and a.shape == b.shape
            if both and i in intervals.get(field, ()):
                d = np.abs(b - a)
                listed.append({"field": field, "interval": i,
                               "flags_changed": bool((np.isnan(a) != np.isnan(b)).any()),
                               "max_change_ns": float(np.nanmax(d)) if np.isfinite(d).any() else None})  # fmt: skip
            elif not both or not np.array_equal(a, b, equal_nan=True):
                other.append({"field": field, "interval": i})
    return listed, other


def check_on(root, chain, got, name):
    """Checks 2 and 3 for the `on` run NAME, against off-1."""
    out = {"differing": differing(got["off-1"], got[name]), "kept": [], "changed_elsewhere": [],
           "not_finite": 0}  # fmt: skip
    d = {n: root / chain / n / "run/calibrate" for n in ("off-1", name)}
    summary = json.loads((d[name] / "summary.json").read_text())
    took = kept(summary)
    out["k_solves_with_the_key"] = len(took)
    tables = {t["name"]: Path(t["path"]).name for t in summary["tables"] if t["type"] == "K"}  # fmt: skip
    for table, rel in tables.items():
        (off, x), (on, y) = (delays(d[n] / rel) for n in ("off-1", name))
        listed, other = k_changes(
            off, on, {f: v for (step, f), v in took.items() if step == table}
        )
        out["kept"] += [{"table": table, **z} for z in listed]
        out["changed_elsewhere"] += [{"table": table, **z} for z in other]
        out["not_finite"] += x + y
    if not took or out["not_finite"] or not {step for step, _ in took} <= set(tables):
        out["ok"] = None
    elif any(took.values()):
        out["ok"] = not out["changed_elsewhere"]
    else:
        out["ok"] = all(f.endswith(".json") for f in out["differing"])
    return out


def check(root, chain, got):
    """Section 11's checks 1 to 3, on every run. `ok`: True, False, or None when a run or a number
    that they need is missing."""
    missing = [n for n in ORDER if n not in got]
    if missing:
        return {"missing": missing, "ok": None}
    out = {"repeats_differ": {n: d for n in got if n[-1] != "1"
                              if (d := differing(got[n[:-1] + "1"], got[n]))},
           "on": {n: check_on(root, chain, got, n) for n in got if n.startswith("on")}}  # fmt: skip
    ok = [x["ok"] for x in out["on"].values()]
    if out["repeats_differ"] or False in ok:
        out["ok"] = False
    else:
        out["ok"] = None if None in ok else True
    return out


def reading(oks, wall, rss):
    """Section 11's rule, its lines in order. `oks`: per chain, what `check` found; `wall` and
    `rss`: per chain, the on/off ratios of its pairs."""
    every = [*wall.values(), *rss.values()]
    if (
        any(set(x) != set(CHAINS) for x in (oks, wall, rss))
        or any(ok is None for ok in oks.values())
        or any(len(x) < 2 for x in every)
        or not all(math.isfinite(v) for x in every for v in x)
    ):
        return "undecided: a run or a value is missing or not finite"
    if not all(oks.values()):
        return "no recommendation: a check fails, find the cause"
    if any(
        spread(x) > SPREAD and len(x) < 3 or spread(x) > UNDECIDED
        for x in wall.values()
    ):
        return "undecided: the pairs disagree"
    w, m = (max(statistics.median(x) for x in r.values()) for r in (wall, rss))
    if w > 1.15:
        return "keep off"
    if w > 1.05 or m > 1.05:
        return "to the owner without a recommendation"
    return "recommend on"


def score(root):
    out, made = root / "result.json", {c: identity(c, "on-1") for c in CHAINS}
    if out.exists() or out.is_symlink():
        try:
            old = json.loads(out.read_text())
        except (OSError, ValueError):
            old = None
        if not isinstance(old, dict) or old.get("identity") != made:
            raise SystemExit(
                f"REFUSED: {out} is not a result of this build and settings"
            )
    got = {c: load(root, c) for c in CHAINS}
    if not any(got.values()):
        raise SystemExit(f"no finished run in {root}: nothing is written")
    checks = {c: check(root, c, g) for c, g in got.items()}
    wall, rss, cpu = ({c: ratios(g, k) for c, g in got.items()}
                      for k in ("seconds", "max_rss_gb", "cpu_seconds"))  # fmt: skip
    keep = ("seconds", "cpu_seconds", "max_rss_gb", "note")
    res = {"runs": {c: {n: {"snel": b.get("snel_version"), "host_load": b.get("host_load"),
                            **{k: b["stages"]["calibrate"].get(k) for k in keep}}
                        for n, b in g.items()} for c, g in got.items()},
           "on_over_off": {"wall": wall, "cpu": cpu, "peak_rss": rss}, "checks": checks,
           "identity": made,
           "reading": reading({c: x["ok"] for c, x in checks.items()}, wall, rss)}  # fmt: skip
    out.write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps({k: res[k] for k in ("on_over_off", "checks", "reading")}))


if __name__ == "__main__":
    if sys.argv[1:2] == ["run"] and len(sys.argv) == 4 and sys.argv[3] in CHAINS:
        run(Path(sys.argv[2]), sys.argv[3])
    elif sys.argv[1:2] == ["score"] and len(sys.argv) == 3:
        score(Path(sys.argv[2]))
    else:
        sys.exit(__doc__)
