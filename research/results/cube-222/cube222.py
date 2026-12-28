# SPDX-License-Identifier: MIT
"""#222: line-cube throughput of snelkat against WSClean 3.8 (research/cube-throughput-222.md).

    python3 cube222.py setup    # make the input again and hash it (shared hold)
    python3 cube222.py smoke    # 4 channels, every setting once, not timed (shared hold)
    python3 cube222.py all      # search, choose, rounds, score, table (ONE exclusive hold)

`all` is `search`, `choose`, `rounds`, `score`, `table` in that order; each can be called alone, and
a finished run is not repeated. The host's paths and the run root come from the environment, with
nash's as defaults. Standard library only, except `score` (NumPy, astropy: run it with SNEL's python).
"""

import hashlib
import itertools
import json
import math
import os
import resource
import shutil
import statistics
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
E = os.environ.get
HOME = Path(E("HOME222", "/home/gijs"))
R = Path(E("ROOT222", HOME / "rang-data/outputs/cube-222"))
# The MS to cut the input from: the ESO 137-006 showcase MS after self-calibration (73 GB, 512
# channels, with CORRECTED_DATA and MODEL_DATA).
SOURCE = Path(
    E("SOURCE222", HOME / "rang-data/outputs/dev-img-eso-src/eso137-lband-B.ms")
)
SNEL = Path(E("SNEL222", R / "venv/bin/python"))
SIF = E(
    "SIF222",
    str(
        HOME
        / "rang-data/oracles/wsclean-native-nash-3.8/rang-wsclean-native-nash_3.8.sif"
    ),
)
WSCLEAN = E("WSCLEAN222")  # a program instead of the SIF (container smoke test)
FIELD, CHANNELS = E("FIELD222", "1"), int(E("CHANNELS222", "94"))
SIDE = E("SIDE222", "1800")
JMAX = int(E("JMAX222", "16"))
PIN = {JMAX: ",".join(map(str, range(5, 36, 2))), 1: "35"}  # g7-nash section 5
QUOTA, NEED = 9500, 15  # G; one run's own products
TOTAL = 60  # G, the whole plan's peak
MAX_NEIGHBOUR = 4.0
MEASURE = HERE.parent / "g7-nash/measure.py"
MS = R / "input/line.ms"

COMMON = [
    "-size", SIDE, SIDE, "-scale", "2asec", "-padding", "1.2", "-weight", "briggs", "0",
    "-pol", "I", "-field", FIELD, "-data-column", "DATA", "-no-update-model-required",
]  # fmt: skip
JOBS = {
    # D: the dirty cube and its PSFs, both tools at the accuracy of gate L-1's row L8.
    "D": {
        "both": ["-niter", "0", "-wgridder-accuracy", "1e-6"],
        "wsclean": ["-no-min-grid-resolution", "-make-psf"],
    },
    # C: the pipeline's line cube (`line.cube` defaults, CARACal 1.2.2's), own default accuracy.
    "C": {
        "both": ["-niter", "1000000", "-gain", "0.1", "-mgain", "1",
                 "-auto-mask", "10", "-auto-threshold", "0.5"],
        "wsclean": [],
    },
}  # fmt: skip
SETTINGS = {
    "snelkat": {"b16": 16, "b4": 4, "b47": 47, "b94": 94},
    "wsclean": {
        "T0": [],
        "T4": ["@shm"],
        "T4m": ["@shm", "-in-memory"],
        "T3": ["-no-reorder"],
        "T1": ["-parallel-reordering", "16"],
        "T2": ["-parallel-gridding", "4"],
    },
}
# The planes that the scoring needs; the PSFs tell which channels are empty.
KEEP = {
    "search": {"D": ("dirty", "psf"), "C": ("residual", "psf")},
    "rounds": {"D": ("dirty", "psf"), "C": ("residual", "psf", "image")},
}
PAIRS = 3  # of every job at every -j; the verdict needs them all
SMALL = 0.02  # a setting replaces the default only if it is this much faster


def log(*a):
    print(time.strftime("%Y-%m-%dT%H:%M:%S%z"), *a, flush=True)


def out(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, check=False).stdout
    except FileNotFoundError:
        return ""


def quota_g():
    for line in out(["quota", "-w"]).splitlines():
        if line.startswith("/"):
            return int(line.split()[1].rstrip("*")) // 1048576
    return 0


def hashes(ms):
    r = {}
    for p in sorted(x for x in ms.rglob("*") if x.is_file() and x.name != "table.lock"):
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for b in iter(lambda: f.read(1 << 24), b""):
                h.update(b)
        r[str(p.relative_to(ms))] = h.hexdigest()
    return r


def command(tool, job, setting, j, d, channels):
    """The argument list and the tmpfs directory it uses, if any."""
    opts = [*COMMON, *JOBS[job]["both"], "-j", str(j)]
    if tool == "snelkat":
        batch = SETTINGS[tool][setting]
        return [str(SNEL), "-m", "snel.core_cli", "line", "image", str(MS), "--name", str(d / "s"),
                "--batch", str(batch), "--channels", f"0~{channels - 1}", "--", *opts], None  # fmt: skip
    extra = list(SETTINGS[tool][setting])
    shm = None
    if "@shm" in extra:
        extra.remove("@shm")
        shm = Path(f"/dev/shm/cube222-{d.name}")
    if j == 1:  # one thread: no setting may start more
        for option in ("-parallel-reordering", "-parallel-gridding"):
            if option in extra:
                i = extra.index(option)
                del extra[i : i + 2]
        extra += ["-parallel-reordering", "1"]
    tmp = shm or d / "tmp"
    head = [WSCLEAN] if WSCLEAN else [
        "apptainer", "exec", "--cleanenv", "--env", f"OMP_NUM_THREADS={j}", "--env",
        "OPENBLAS_NUM_THREADS=1", "--bind", f"{R}:{R}", "--bind", f"{tmp}:{tmp}", SIF, "wsclean",
    ]  # fmt: skip
    return [*head, "-gridder", "wgridder", *opts, *JOBS[job]["wsclean"], *extra,
            "-channel-range", "0", str(channels), "-channels-out", str(channels),
            "-temp-dir", str(tmp), "-name", str(d / "w"), str(MS)], shm  # fmt: skip


def du(p):
    total = 0
    for base, _, files in os.walk(p):
        for f in files:
            try:
                total += os.stat(os.path.join(base, f)).st_blocks * 512
            except OSError:
                pass
    return total


def child(argv):
    """Run a command; write its wall time and the CPU time of all its processes, however short."""
    start = time.monotonic()
    rc = subprocess.run(argv[1:], check=False).returncode
    wall = time.monotonic() - start
    u = resource.getrusage(resource.RUSAGE_CHILDREN)
    Path(argv[0]).write_text(
        json.dumps({"wall_s": wall, "user_s": u.ru_utime, "sys_s": u.ru_stime})
    )
    return rc


def run(group, tool, job, setting, j, rep=1, channels=CHANNELS):
    """One run; an invalid one (a busy host) is kept and repeated, at most twice."""
    name = f"{tool}-{job}-{setting}-j{j}-r{rep}"
    for attempt in range(3):
        d = R / group / (name + (f"-again{attempt}" if attempt else ""))
        if (d / "result.json").exists():
            r = json.loads((d / "result.json").read_text())
            if r["valid"] or r["rc"]:
                return r
            continue
        if quota_g() + NEED > QUOTA:
            sys.exit(f"quota {quota_g()} G + {NEED} G is over {QUOTA} G")
        shutil.rmtree(d, ignore_errors=True)
        (d / "tmp").mkdir(parents=True)
        cmd, shm = command(tool, job, setting, j, d, channels)
        if shm:
            shutil.rmtree(shm, ignore_errors=True)
            shm.mkdir()
        pin = []
        if shutil.which("numactl") and not E("NOPIN222"):
            pin = ["numactl", f"--physcpubind={PIN[j]}", "--membind=1"]
        # The input and the program are read whole first, so both tools find them cached.
        for p in (MS, SNEL.parents[1] if tool == "snelkat" else (WSCLEAN or SIF)):
            read = 'find -L "$1" -type f -print0 | xargs -0 cat > /dev/null'
            subprocess.run([*pin, "bash", "-c", read, "_", str(p)], check=False)
        (d / "cmd.txt").write_text(" ".join(cmd) + "\n")
        env = {
            k: v for k, v in os.environ.items() if not k.startswith(("RANG_", "SNEL_"))
        }
        env.update(
            OMP_NUM_THREADS=str(j), RAYON_NUM_THREADS=str(j), OPENBLAS_NUM_THREADS="1"
        )
        peak, stop = [0], threading.Event()

        def poll(shm=shm, peak=peak, stop=stop):
            while not stop.wait(1.0):
                peak[0] = max(peak[0], du(shm))

        if shm:
            threading.Thread(target=poll, daemon=True).start()
        log("start", group, d.name)
        with open(d / "log.txt", "w") as f:
            rc = subprocess.run(
                [*pin, sys.executable, str(MEASURE), str(d / "measure.json"), "--",
                 sys.executable, str(HERE / "cube222.py"), "_child", str(d / "cpu.json"), *cmd],
                env=env, stdout=f, stderr=subprocess.STDOUT, check=False,
            ).returncode  # fmt: skip
        stop.set()
        if shm:
            shutil.rmtree(shm, ignore_errors=True)
        shutil.rmtree(d / "tmp", ignore_errors=True)
        m = json.loads((d / "measure.json").read_text())
        cpu = json.loads((d / "cpu.json").read_text())
        planes = len(list(d.glob("[sw]-[0-9]*-dirty.fits")))
        near = m["neighbour_cores_mean"]
        r = {
            "group": group, "tool": tool, "job": job, "setting": setting, "j": j, "rep": rep,
            "dir": str(d), "rc": rc, "planes": planes, "wall_s": round(cpu["wall_s"], 2),
            "cpu_s": round(cpu["user_s"] + cpu["sys_s"], 1),
            "memory_gb": round((m["peak_rss_bytes"] + peak[0]) / 1e9, 3),
            "tmpfs_gb": round(peak[0] / 1e9, 3), "neighbour_cores": near,
            "channels_per_core_hour": round(3600 * planes / (cpu["wall_s"] * j), 2),
            "valid": rc == 0 and planes == channels and near is not None and near <= MAX_NEIGHBOUR,
        }  # fmt: skip
        (d / "result.json").write_text(json.dumps(r, indent=1) + "\n")
        log(
            "end",
            json.dumps(
                {k: r[k] for k in ("rc", "wall_s", "cpu_s", "memory_gb", "valid")}
            ),
        )
        if r["valid"] or rc or planes != channels:
            return r
    return r


def drop_planes(d, keep=()):
    for p in Path(d).glob("*.fits"):
        if not p.name.endswith(tuple(f"-{k}.fits" for k in keep)):
            p.unlink()


def recipe():
    """Gate L-1's input of 14 December (results/l1-line-gate/run.sh and rerun.sh), from SOURCE.

    The one change: CASA's mstransform cut the 96 channels then; here `line regrid` picks them, in
    the MS's own frame and grid.
    """
    if not SOURCE.is_dir():
        sys.exit(f"{SOURCE} does not exist")
    width = E("WIDTH222", "1.671875MHz")
    grids = [
        ["--outframe", "TOPO", "--nchan", E("CUT222", "96"), "--start",
         E("CUTSTART222", "1351.6064453125MHz"), "--width", width, "--datacolumn", "all"],
        ["--outframe", "BARY", "--nchan", str(CHANNELS), "--start",
         E("START222", "1353.2783203125MHz"), "--width", width, "--datacolumn", "corrected"],
    ]  # fmt: skip
    cut, line = R / "input/cut.ms", [str(SNEL), "-m", "snel.core_cli", "line"]
    fit = ["--fitspw", E("FITSPW222", "0:0~36;46~95"), "--fitorder", "1"]
    steps = [
        [
            *line,
            "regrid",
            str(SOURCE),
            str(cut),
            *grids[0],
            "--interpolation",
            "nearest",
        ],
        [*line, "subtract", str(cut)],
        [*line, "uvcontsub", str(cut), *fit],
        [*line, "regrid", str(cut), str(MS), *grids[1], "--interpolation", "nearest"],
    ]
    return cut, steps


def setup():
    if quota_g() + TOTAL > QUOTA:
        sys.exit(f"quota {quota_g()} G + {TOTAL} G is over {QUOTA} G")
    if not MS.exists():
        MS.parent.mkdir(parents=True, exist_ok=True)
        cut, steps = recipe()
        for cmd in steps:
            log(" ".join(cmd))
            subprocess.run(cmd, check=True)
        shutil.rmtree(cut)
        shutil.rmtree(f"{cut}.flagversions", ignore_errors=True)
        (R / "source.txt").write_text(f"{SOURCE}\n")
    (R / "input.json").write_text(json.dumps(hashes(MS), indent=1) + "\n")
    log("input", MS, du(MS) / 1e9, "GB")


def smoke():
    bad = 0
    for job in JOBS:
        for tool, settings in SETTINGS.items():
            for s in settings:
                r = run("smoke", tool, job, s, JMAX, channels=4)
                drop_planes(r["dir"])
                bad += r["rc"] != 0 or r["planes"] != 4
    log("SMOKE", "FAILED" if bad else "OK")
    return bad


def search():
    for job in JOBS:
        names = {t: list(s) for t, s in SETTINGS.items()}
        for i in range(max(map(len, names.values()))):
            for tool in (
                ("snelkat", "wsclean") if i % 2 == 0 else ("wsclean", "snelkat")
            ):
                if i < len(names[tool]):
                    r = run("search", tool, job, names[tool][i], JMAX)
                    drop_planes(r["dir"], KEEP["search"][job])


def planes_of(r, kind):
    from astropy.io import fits

    for p in sorted(Path(r["dir"]).glob(f"[sw]-[0-9]*-{kind}.fits")):
        with fits.open(p, memmap=False) as h:
            yield h[0].data.squeeze().astype(float), h[0].header.copy()


class Undecided(Exception):
    """The products cannot be compared: something is missing or not finite."""


def frequencies():
    """The input's channel frequencies in Hz, ascending: both tools image the first CHANNELS of them."""
    from snel import core_ms

    with core_ms.open_table(MS / "SPECTRAL_WINDOW") as t:
        return sorted(float(f) for f in t.getcol("CHAN_FREQ")[0])


def raw_pairs(a, b, kind):
    """Each channel's plane of two runs. A plane belongs to the channel of its header's frequency, so
    every file's must be the input's own for its place, within 1 % of a channel."""
    counts = [
        len(list(Path(r["dir"]).glob(f"[sw]-[0-9]*-{kind}.fits"))) for r in (a, b)
    ]
    if counts != [CHANNELS, CHANNELS]:
        raise Undecided(f"{counts} {kind} planes, expected {CHANNELS} of each")
    grid = frequencies()
    if len(grid) < CHANNELS:
        raise Undecided(f"the input has {len(grid)} channels, expected {CHANNELS}")
    near = 0.01 * min((q - p for p, q in itertools.pairwise(grid)), default=0)
    planes = zip(planes_of(a, kind), planes_of(b, kind), strict=True)
    for k, ((x, hx), (y, hy)) in enumerate(planes):
        for r, h in ((a, hx), (b, hy)):
            f = h.get("CRVAL3")
            if h.get("CTYPE3") != "FREQ" or not isinstance(f, int | float):
                raise Undecided(f"{r['tool']}: {kind} of channel {k} has no frequency")
            if not abs(f - grid[k]) <= near:
                raise Undecided(f"{r['tool']}: {kind} {k} is at {f} Hz, channel {k} at {grid[k]} Hz")  # fmt: skip
        if x.shape != y.shape:
            raise Undecided(f"{kind} of channel {k}: shapes {x.shape} and {y.shape}")
        yield x, y


def empty_channels(a, b):
    """The channels without data in each run: their PSF is zero."""
    empty = (set(), set())
    for k, planes in enumerate(raw_pairs(a, b, "psf")):
        for found, x in zip(empty, planes, strict=True):
            if not x.any():
                found.add(k)
    return empty


def pairs_of(a, b, kind, empty):
    """The planes of every channel with data; refuses a non-finite one. A channel in `empty` must
    hold nothing: zeros, or the NaN that WSClean writes there."""
    import numpy as np

    for k, (x, y) in enumerate(raw_pairs(a, b, kind)):
        if k in empty:
            for r, z in ((a, x), (b, y)):
                if z.any() and not (r["tool"] == "wsclean" and np.isnan(z).all()):
                    raise Undecided(f"{r['tool']}: {kind} of channel {k} is not empty, its PSF is")  # fmt: skip
            continue
        if not (np.isfinite(x).all() and np.isfinite(y).all()):
            raise Undecided(f"{kind} of channel {k} is not finite")
        yield x, y


def largest_gap(a, b, kind, empty):
    """The largest difference over the largest value, per channel."""
    import numpy as np

    gaps = []
    for x, y in pairs_of(a, b, kind, empty):
        top, gap = np.abs(y).max(), np.abs(x - y).max()
        gaps.append(float(gap / top) if top else math.inf if gap else 0.0)
    return gaps


def rms(x):
    """The root of the mean square: an offset counts, unlike in the standard deviation."""
    import numpy as np

    return float(np.sqrt(np.mean(np.square(x))))


def same(a, b, job):
    """Section 4: are the products of two runs equal in the sense of the plan? None is undecided."""
    try:
        empty, other = empty_channels(a, b)
        rec = {"empty": sorted(empty)}
        if empty != other:
            return False, {**rec, "why": f"empty in one only: {sorted(empty ^ other)}"}
        if len(empty) == CHANNELS:
            raise Undecided("every channel is empty")
        if job == "D":
            gaps = {k: max(largest_gap(a, b, k, empty)) for k in ("dirty", "psf")}
            return max(gaps.values()) <= 3e-7, {**rec, **gaps}
        both = [(rms(x), rms(y)) for x, y in pairs_of(a, b, "residual", empty)]
        if not all(p and q for p, q in both):
            raise Undecided("a channel with data has a zero residual")
    except Undecided as e:
        return None, {"why": str(e)}
    ratios = [p / q for p, q in both]
    rec |= {"rms_ratio_min": min(ratios), "rms_ratio_max": max(ratios),
            "rms_ratio_median": statistics.median(ratios)}  # fmt: skip
    return 0.98 <= min(ratios) and max(ratios) <= 1.02, rec


def choose():
    """The fastest valid setting per tool and job, if 2 % faster than the default and equal to it."""
    won = {}
    for job in JOBS:
        for tool, settings in SETTINGS.items():
            runs = {s: run("search", tool, job, s, JMAX) for s in settings}
            default = next(iter(settings))
            base = runs[default]
            if not base["valid"]:
                sys.exit(f"{tool} {job}: the default setting has no valid run")
            pick, checks = default, {}
            for s, r in sorted(runs.items(), key=lambda kv: kv[1]["wall_s"]):
                if (
                    s == default
                    or not r["valid"]
                    or r["wall_s"] > (1 - SMALL) * base["wall_s"]
                ):
                    continue
                ok, checks[s] = same(r, base, job)
                if ok:
                    pick = s
                    break
            won[f"{tool}-{job}"] = {"setting": pick, "checks": checks}
            for r in runs.values():
                drop_planes(r["dir"])
    (R / "choice.json").write_text(json.dumps(won, indent=1) + "\n")
    log("choice", json.dumps({k: v["setting"] for k, v in won.items()}))


def rounds():
    won = {
        k: v["setting"] for k, v in json.loads((R / "choice.json").read_text()).items()
    }
    for j, job in ((JMAX, "D"), (JMAX, "C"), (1, "C"), (1, "D")):
        for rep in range(1, PAIRS + 1):
            for tool in ("snelkat", "wsclean") if rep % 2 else ("wsclean", "snelkat"):
                r = run("rounds", tool, job, won[f"{tool}-{job}"], j, rep)
                keep = ()
                if rep == 1:
                    keep = KEEP["rounds"][job]
                drop_planes(r["dir"], keep)


def results():
    return [json.loads(p.read_text()) for p in sorted(R.glob("rounds/*/result.json"))]


def image_difference(a, b, empty):
    """The rms of the restored images' difference over the residual rms, per channel: not gated."""
    diffs = []
    images, residuals = (pairs_of(a, b, k, empty) for k in ("image", "residual"))
    for (x, y), (_, residual) in zip(images, residuals, strict=True):
        if sigma := rms(residual):
            diffs.append(rms(x - y) / sigma)
    return diffs


def score():
    rec = {}
    for j in (JMAX, 1):
        for job in JOBS:
            pair = {r["tool"]: r for r in results()
                    if r["job"] == job and r["j"] == j and r["rep"] == 1 and r["valid"]}  # fmt: skip
            if len(pair) < 2:
                rec[f"{job}-j{j}"] = {"same": None, "why": "no valid first pair"}
                continue
            ok, r = same(pair["snelkat"], pair["wsclean"], job)
            if job == "C" and "rms_ratio_min" in r:
                try:
                    diffs = image_difference(
                        pair["snelkat"], pair["wsclean"], r["empty"]
                    )
                    r["image_difference_over_rms_median"] = statistics.median(diffs)
                    r["image_difference_over_rms_max"] = max(diffs)
                except Undecided as e:
                    ok, r["why"] = None, str(e)
            rec[f"{job}-j{j}"] = {"same": ok, **r}
    before = R / "input.json"
    rec["input_unchanged"] = (
        hashes(MS) == json.loads(before.read_text())
        if before.exists() and MS.exists()
        else None
    )
    (R / "score.json").write_text(json.dumps(rec, indent=1) + "\n")
    log("score", json.dumps(rec))


MEASURES = ("channels_per_core_hour", "wall_s", "cpu_s", "memory_gb")


def verdict(scored, job, j, runs):
    """Section 5's reading of one job at one -j. Whatever is missing, changed or not finite leaves
    it undecided."""
    if scored.get("input_unchanged") is not True:
        return "undecided: the input changed or was not checked"
    products = scored.get(f"{job}-j{j}", {})
    if products.get("same") is not True:
        why = products.get("why", "not equal" if products.get("same") is False else "not scored")  # fmt: skip
        return f"undecided: products: {why}"
    want = set(range(1, PAIRS + 1))
    missing = sorted(want - (set(runs["snelkat"]) & set(runs["wsclean"])))
    if missing:
        return f"undecided: no valid pair {', '.join(map(str, missing))}"
    values = [runs[t][k].get(m) for t in SETTINGS for k in want for m in MEASURES]
    if not all(isinstance(v, int | float) and math.isfinite(v) and v > 0 for v in values):  # fmt: skip
        return "undecided: a measure is missing or not finite"
    a, b = ([runs[t][k]["wall_s"] for k in want] for t in ("snelkat", "wsclean"))
    if max(a) < min(b):
        return "snelkat faster"
    return "WSClean faster" if max(b) < min(a) else "level"


def table():
    path = R / "score.json"
    scored = json.loads(path.read_text()) if path.exists() else {}
    lines = [
        "| job | -j | wall | measure | snelkat | WSClean | snelkat/WSClean, per pair |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    found = []
    for j in (JMAX, 1):
        for job in JOBS:
            runs = {t: {r["rep"]: r for r in results() if r["valid"] and
                        (r["tool"], r["job"], r["j"]) == (t, job, j)} for t in SETTINGS}  # fmt: skip
            found.append(verdict(scored, job, j, runs))
            reps = sorted(set(runs["snelkat"]) & set(runs["wsclean"]))
            if not reps:
                lines.append(f"| {job} | {j} | {found[-1]} | - | - | - | - |")
                continue
            for key in MEASURES:
                x, y = ([runs[t][k].get(key) for k in reps] for t in ("snelkat", "wsclean"))  # fmt: skip
                x, y = ([math.nan if v is None else v for v in z] for z in (x, y))
                q = [p / o if o else math.nan for p, o in zip(x, y, strict=True)]
                lines.append(
                    f"| {job} | {j} | {found[-1]} | {key} | {statistics.median(x):.2f} | "
                    f"{statistics.median(y):.2f} | "
                    f"{statistics.median(q):.3f} [{min(q):.3f}-{max(q):.3f}] |"
                )
    if all(v == "snelkat faster" for v in found):
        s2 = "a gain: snelkat is faster in both jobs at both -j, with equal products"
    elif any(v.startswith("undecided") for v in found):
        s2 = "undecided"
    else:
        s2 = "not a gain"
    text = "\n".join([*lines, "", f"S2: {s2}"]) + "\n"
    (R / "table.md").write_text(text)
    print(text)


def everything():
    search()
    choose()
    rounds()
    score()
    table()
    (R / "DONE").write_text(time.strftime("%Y-%m-%dT%H:%M:%S%z") + "\n")


if __name__ == "__main__":
    if sys.argv[1:2] == ["_child"]:
        sys.exit(child(sys.argv[2:]))
    steps = {"all": everything} | {
        f.__name__: f for f in (setup, smoke, search, choose, rounds, score, table)
    }
    if len(sys.argv) != 2 or sys.argv[1] not in steps:
        sys.exit(__doc__)
    sys.exit(steps[sys.argv[1]]() or 0)
