# SPDX-License-Identifier: MIT
"""G7 §12. chain.sh launches the coordinator. Only its heavy_lock children do work."""

import json
import logging
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
G7 = Path.cwd() / "research/results/g7-nash"
sys.path[:0] = list(map(str, (HERE.parent / "r0s-080", G7, G7 / "wsc38")))
import g7_nash as g
import tab38
import wheels

SHA = "5bd1022bd85c0f6b6a1acc0cab580a2d39d06e7b"
SIF_SHA = "37924c2608873120824c7a7e74403d76ab5caa7608eaea4b19f045182fee7877"
IDENTITY = {"main_sha": SHA, "declared_version": "0.7.0"}
LOCK = Path.home() / "Github/rang/tools/heavy_lock.py"
OUT = Path.home() / "rang-data/outputs"
PAPER = OUT / "20261230-caracal-tuned" / SHA / "chain.log"
CR = Path(os.environ["CR"])
RECIPE = CR / "src/examples/gemclean_heldout_real.py"
C430 = G7.parent / "caracal-compare-430"
g.SIF = os.environ["SIF38"]
# A and the reference environment B are built once in smoke, verified in each hold.
SHARED = ["--slots", "16", "--mem", "64"]
# Coordinator 2026-12-30: §12's exclusive hold is critical, so rows C, T and F cannot backfill
# past it; LIMITS end a failed or stuck hold so the lock is released and the rows start.
BOOKINGS = {"prepare": SHARED, "rounds": ["--priority", "critical"], "score": SHARED}
LIMITS = {"prepare": 2 * 3600, "rounds": 6 * 3600, "score": 3 * 3600}
ARMS = ("GC", "WM")
THREADS = (16, 1)
logger = logging.getLogger(__name__)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text())


def save(path, **values):
    tmp = path.with_name(path.name + ".part")
    tmp.write_text(
        json.dumps({**values, **IDENTITY}, indent=1, allow_nan=False, default=str)
        + "\n"
    )
    tmp.replace(path)


def need(gb):
    usage = wheels.output("quota", "-w")
    used = next(
        int(line.split()[1].rstrip("*"))
        for line in usage.splitlines()
        if line.startswith("/")
    )
    require(
        used + gb * 1048576 <= g.QUOTA * 1048576, f"quota + {gb} G exceeds {g.QUOTA} G"
    )
    return used


def harness():
    require(
        wheels.check_source(SHA) == IDENTITY["declared_version"],
        "wrong candidate version",
    )
    files = [
        HERE / "chain.sh",
        Path(__file__),
        Path(wheels.__file__),
        LOCK,
        RECIPE,
        RECIPE.with_name("gemclean_bench_simulate.py"),
    ]
    return {str(p): g.sha(p) for p in files}


def schedule(smoke):
    orders = (ARMS,) if smoke else (ARMS, ARMS[::-1], ARMS)
    return {
        f"{arm}-j{j}-r{k}": (arm, j, k)
        for j in THREADS
        for k, order in enumerate(orders, start=1)
        for arm in order
    }


def clearance():
    marker = SMOKE_ROOT / "DONE"
    require(
        marker.is_file() and not SMOKE_ROOT.is_symlink() and not marker.is_symlink(),
        "run chain.sh smoke first, missing or linked smoke clearance",
    )
    done = read(marker)
    summary = read(SMOKE_ROOT / "summary.json")
    require(
        all(done[k] == v for k, v in IDENTITY.items())
        and done["rc"] == 0
        and done["root"] == str(SMOKE_ROOT)
        and summary["complete"] is True
        and summary["commands"] == list(schedule(True))
        and done["bookings"] == BOOKINGS
        and done["harness"] == harness()
        and done["build_sha256"] == g.sha(SMOKE_ROOT / "build.json"),
        "missing, stale or failed smoke",
    )


def paper_end():
    # tuned/driver.py at 6e47a904e prints this *after* subprocess.run returns.
    # A complete line matters: do not accept a partially flushed exit code.
    pattern = re.compile(
        r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d{4} ended rounds (-?\d+)\n", re.MULTILINE
    )
    while True:
        if PAPER.is_file():
            match = pattern.search(PAPER.read_text(errors="replace"))
            if match:
                g.log("paper hold released", match[0].strip())
                save(
                    ROOT / "paper.json",
                    log=PAPER,
                    marker=match[0].strip(),
                    rc=int(match[1]),
                )
                return
        g.log("waiting outside holds for", PAPER)
        time.sleep(60)


def chain():
    require(not os.environ.get("RANG_HEAVY_LOCK_HELD"), "nested coordinator")
    (ROOT / "holds").mkdir()
    scripts = None
    rc = 1
    completed = {}
    try:
        scripts = harness()
        save(ROOT / "start.json", root=ROOT, harness=scripts, smoke=SMOKE)
        # Coordinator 2026-12-31: the tuned chain stopped before its paper hold, so §12
        # runs first and no longer waits for it (order only; paper_end is kept unused).
        for phase, reservation in BOOKINGS.items():
            if not SMOKE:
                clearance()
            cmd = [
                sys.executable,
                LOCK,
                "run",
                *reservation,
                "--",
                "timeout",
                "--kill-after=300",
                str(LIMITS[phase]),
                "nice",
                "-n",
                "19",
                "ionice",
                "-c3",
                sys.executable,
                "-IBu",
                __file__,
                MODE,
                DATE,
                phase,
            ]
            g.log("queue", phase, *cmd)
            p = subprocess.run(cmd, check=False)
            g.log("ended", phase, p.returncode)
            save(ROOT / "holds" / f"{phase}-end.json", argv=cmd, rc=p.returncode)
            p.check_returncode()
            require(
                read(ROOT / "holds" / f"{phase}.json")["finished"],
                f"incomplete {phase}",
            )
            completed[phase] = reservation
        require(harness() == scripts, "runner changed")
        require(read(ROOT / "summary.json")["complete"], "incomplete campaign")
        rc = 0
    finally:
        save(
            ROOT / "DONE",
            root=ROOT,
            rc=rc,
            bookings=completed,
            harness=scripts,
            build_sha256=g.sha(ROOT / "build.json")
            if (ROOT / "build.json").exists()
            else None,
        )
        g.log("CHAIN-END", MODE, rc)


def build_record():
    require(g.sha(g.SIF) == SIF_SHA, "wrong §10.3 SIF")
    return {
        "wheels": wheels.verify(SMOKE_ROOT, SHA),
        "entrypoints": {
            v: g.sha(SMOKE_ROOT / f"venv-{v}/bin/gemclean") for v in ("A", "B")
        },
        "wsclean_sif_sha256": SIF_SHA,
        **IDENTITY,
    }


def verify():
    require(harness() == read(ROOT / "start.json")["harness"], "source or runner drift")
    if not SMOKE:
        clearance()
    require(build_record() == read(ROOT / "build.json"), "installation or SIF drift")


def check_input():
    require(MS.is_dir() and not MS.is_symlink(), "missing or linked MS")
    files = {}
    for p in sorted(MS.rglob("*")):
        require(not p.is_symlink(), f"symlink {p}")
        if p.is_file():
            files[str(p.relative_to(MS))] = g.sha(p)
    if not SMOKE:
        manifest = (G7 / "receipts/cal.ms.sha256").read_text().splitlines()
        expected = {
            path: digest
            for digest, path in (line.split("  ./", 1) for line in manifest)
        }
        require(files == expected, "cal.ms differs from §8")
    return files


def prepare():
    need(60)
    if SMOKE:
        wheels.install(ROOT, SHA, C430 / "R0s/fair", C430 / "rang-selfcal-r0s.yaml")
        save(ROOT / "build.json", **build_record())
    else:
        shutil.copyfile(SMOKE_ROOT / "build.json", ROOT / "build.json")
    verify()
    src = CR / "src"
    require(
        wheels.output("git", "-C", src, "rev-parse", "HEAD")
        == "4eea9dff5846a6ebb42067705c28890e8b44d7ec"
        and not wheels.output(
            "git",
            "-C",
            src,
            "diff",
            "--name-only",
            "HEAD",
            "--",
            "examples/gemclean_heldout_real.py",
            "examples/gemclean_bench_simulate.py",
        ),
        "wrong §2 recipe",
    )
    # The §2 reader clips a padded row chunk to ROW_CHUNK. Smoke restricts
    # it to two 61-antenna dumps (including autos), enough to infer dt.
    recipe = [src / ".venv/bin/python", "-IB", RECIPE]
    if SMOKE:
        recipe = [
            *recipe[:-1],
            "-c",
            """
import sys
sys.path.insert(0, sys.argv.pop(1))
import gemclean_heldout_real as pilot
pilot.ROW_CHUNK = 3782
pilot.row_chunks = lambda root: (pilot.ROW_CHUNK, 1)
pilot.main()
""",
            RECIPE.parent,
        ]
    zarr = CR / "data/eso137-pilot/ESO137/ms1_target.zarr"
    gains = ROOT / "gains.npz"
    MS.parent.mkdir()
    for job, args in (
        ("gainload", [CR / "gains", zarr, gains]),
        ("calibrate", [zarr, gains, MS]),
    ):
        cmd = [*recipe, job, *args]
        g.log(*cmd)
        g.sh(cmd, env=g.env_for(1))
    g.sh(["chmod", "-R", "a-w", MS])
    require(
        read(MS.with_suffix(".ms.json"))["rows"] == (3660 if SMOKE else 823500),
        "wrong number of cross-correlation rows",
    )
    save(
        ROOT / "input.json",
        recipe=recipe,
        source=zarr,
        gains=CR / "gains",
        sha256=check_input(),
    )
    (ROOT / "failed.txt").touch(exist_ok=False)


def t4_sample(path):
    # tune.du conflates failed du with a successful empty directory on tmpfs.
    return int(subprocess.check_output(["du", "-sb", path], text=True).split()[0])


def watch(path, stop, record):
    while not stop.wait(0.05 if SMOKE else 2):
        record["observed_files"] |= any(path.iterdir())
        record["samples"].append(t4_sample(path))


def command(arm, j, d, shm):
    g.V = SMOKE_ROOT / ("venv-B" if arm == "GD" else "venv-A")
    cmd, _ = g.command(arm, j, d, d / "run.ms", size=512 if SMOKE else None)
    if shm:
        # At one thread g.command already sets disk and -parallel-reordering 1.
        cmd[cmd.index("-temp-dir") + 1] = shm
        i = cmd.index("--bind")
        cmd[i:i] = ["--bind", f"{shm}:{shm}"]
    return list(map(str, cmd))


def instrument(measure, time_log):
    return [
        sys.executable,
        "-IB",
        G7 / "measure.py",
        measure,
        "--",
        "/usr/bin/time",
        "-v",
        "-o",
        time_log,
    ]


def image(d, result, shm):
    arm, j = result["arm"], result["j"]
    mask = g.MASK[j]
    ms = d / "run.ms"
    cmd = command(arm, j, d, shm)
    (d / "cmd.txt").write_text(" ".join(cmd) + "\n")
    result.update(cmd=cmd, binding=mask, quota_kib=need(30))
    # g.run would retry a loaded observation and unlink results. Use the
    # same command, environment, masks and instrument once per place.
    g.sh([*mask, "cp", "-a", MS, ms])
    require(ms.is_dir() and not ms.is_symlink() and not ms.samefile(MS), "bad run copy")
    g.sh([*mask, "chmod", "-R", "u+w", ms])
    g.sh([*mask, "sync", "-f", ms])
    g.sh(
        [
            *mask,
            "bash",
            "-o",
            "pipefail",
            "-c",
            'find "$@" -type f -print0 | xargs -0 cat >/dev/null',
            "_",
            ms,
            g.SIF if arm == "WM" else g.V,
        ]
    )
    env = g.env_for(j)
    env.update(MKL_NUM_THREADS=str(j), NUMBA_NUM_THREADS=str(j))
    result.update(
        numastat_before=wheels.output("numastat"),
        lock=wheels.output(sys.executable, LOCK, "status"),
    )
    if result["timed"]:
        cmd = [*instrument(d / "measure.json", d / "time.txt"), *cmd]
    elif SMOKE and arm == "GC":
        # Probe both wrappers under each mask without timing a smoke imager.
        g.sh([*mask, *instrument(os.devnull, os.devnull), "/usr/bin/true"], env=env)

    stop = threading.Event()
    with (d / "log.txt").open("w") as log, ThreadPoolExecutor(1) as pool:
        if shm:
            g.sh(["findmnt", "-n", "-T", shm, "-t", "tmpfs"])
            record = {
                "dir": shm,
                "observed_files": False,
                "samples": [],
                "baseline": t4_sample(shm),
            }
            poll = pool.submit(watch, shm, stop, record)
        try:
            result["rc"] = subprocess.run(
                [*mask, *cmd],
                env=env,
                stdout=log,
                stderr=subprocess.STDOUT,
                check=False,
            ).returncode
        finally:
            stop.set()
            if shm:
                try:
                    poll.result()  # a failed sampler invalidates this place
                finally:
                    save(
                        d / "tmpfs.json",
                        **record,
                        peak_bytes=max(record["samples"], default=0),
                    )
    result["numastat_after"] = wheels.output("numastat")
    if result["timed"]:
        m = read(d / "measure.json")
        save(d / "measure.json", **m)
        result.update(
            {
                k: m[k]
                for k in (
                    "started",
                    "wall_s",
                    "cpu_s",
                    "peak_rss_gb",
                    "neighbour_cores_mean",
                    "neighbour_cores_p95",
                    "affinity",
                )
            }
        )
        require(m["exit_code"] == result["rc"], "instrument exit mismatch")
        require(
            m["affinity"] == list(map(int, mask[1].split("=")[1].split(","))),
            "affinity mismatch",
        )
        require(
            m["samples"]
            and all(
                math.isfinite(m[k]) and m[k] > 0
                for k in ("wall_s", "cpu_s", "peak_rss_gb")
            ),
            "incomplete measurement",
        )
        require(m["neighbour_cores_mean"] <= g.MAX_NEIGHBOUR, "neighbour load")
    require(result["rc"] == 0, f"imager exit {result['rc']}")
    if shm:
        require(record["observed_files"], "no T4 files observed")
    ph = g.phases(arm, d, (d / "log.txt").read_text(errors="replace"))
    require(g.accuracy_ok(arm, ph), "wrong precision or accuracy")
    if result["timed"]:
        result["phases"] = ph
    stem = "w" if arm == "WM" else "g"
    result["sha256"] = {p.name: g.sha(p) for p in d.glob(f"{stem}-*.fits")}
    require(f"{stem}-model.fits" in result["sha256"], "missing model")


def failure(name, exc):
    with (ROOT / "failed.txt").open("a") as f:
        print(SHA, IDENTITY["declared_version"], name, repr(exc), file=f)
    return repr(exc)


def one(arm, j, rep):
    name = f"{arm}-j{j}-r{rep}"
    d = ROOT / name
    d.mkdir()
    (d / "tmp").mkdir()
    g.log("start", name)
    result = {
        "name": name,
        "arm": arm,
        "j": j,
        "rep": rep,
        "timed": not SMOKE and arm != "GD",
        "valid": False,
        "rc": None,
    }
    shm = None
    try:
        if arm == "WM" and j == 16:
            shm = Path(tempfile.mkdtemp(prefix="g7s12-", dir="/dev/shm"))
        image(d, result, shm)
        result["valid"] = True
    except (Exception, SystemExit) as exc:
        logger.exception("Failed %s", name)
        result["error"] = failure(name, exc)
    save(d / "result.json", **result)
    g.log("end", name, result["rc"], result["valid"])
    # Only after the result has landed, and only directories we just created.
    for p in (d / "run.ms", d / "tmp", shm):
        if p is not None and p.exists():
            parent = Path("/dev/shm") if p == shm else ROOT.resolve() / name
            require(p.resolve() == parent / p.name, f"unsafe scratch path {p}")
            shutil.rmtree(p)
    return result


def rounds():
    order = []
    for args in schedule(SMOKE).values():
        require(harness() == read(ROOT / "start.json")["harness"], "source drift")
        order.append(one(*args)["name"])
    save(ROOT / "rounds.json", order=order)


def compare_images():
    # §10.6's GD beam, noise and block check belong to B. Never substitute GC.
    gd = one("GD", 16, 1)
    require(gd["valid"], "GD failed")
    if not SMOKE:
        ref = read(G7 / "receipts/GD-j16-r1/result.json")
        require(
            gd["sha256"]["g-model.fits"] == ref["sha256"]["model"],
            "GD reference changed",
        )
    paths = {}
    for name, label, stem in (
        ("GD", "GD", "g"),
        ("GC", "GC", "g"),
        ("WM", "WM38", "w"),
    ):
        d = ROOT / f"{name}-j16-r1"
        r = read(d / "result.json")
        model = d / f"{stem}-model.fits"
        require(
            r["valid"] and g.sha(model) == r["sha256"][model.name],
            f"unavailable {label}",
        )
        paths[label] = str(model)
    s = ROOT / "scores"
    s.mkdir()
    (s / "paths.json").write_text(json.dumps(paths, indent=1) + "\n")
    py = [SMOKE_ROOT / "venv-B/bin/python", "-IB"]
    scorer = [G7 / "g7_score.py"]
    if SMOKE:
        scorer = [
            "-c",
            "import sys; sys.path.insert(0,sys.argv.pop(1)); import g7_score as s; s.SIZE=512; s.main()",
            G7,
        ]
    env = dict(g.env_for(16), G7_MS=str(MS), G7_EXAMPLES=str(Path.cwd() / "examples"))
    prefix = ROOT / "GD-j16-r1/g"
    g.sh(
        [
            *py,
            *scorer,
            s / "scores.json",
            *(f"{k}={p}" for k, p in paths.items()),
            "--check-dirty",
            f"{prefix}-dirty.fits",
        ],
        env=env,
    )
    g.sh(
        [
            *py,
            G7 / "wsc38/compare38.py",
            s / "scores.json",
            s / "compare.json",
            prefix,
            "WM38-GC",
        ],
        env=env,
    )
    result = read(s / "compare.json")
    save(s / "compare.json", **result)
    save(s / "scores.json", **read(s / "scores.json"))
    require(
        0 <= result["dirty_check"]["linf_over_peak"] <= 1e-5, "dirty block check failed"
    )
    row = result["pairs"]["WM38-GC"]
    require(
        result["sigma_jy"] > 0
        and math.isfinite(result["sigma_jy"])
        and all(math.isfinite(x) for x in row.values()),
        "non-finite comparison",
    )
    return result


def timing(j, rows, matched):
    # tab38 compares triples. Supply no observations in its unused third column.
    names = ("gem", "38", "unused")
    runs = {
        key: [rows[f"{arm}-j{j}-r{k}"] for k in (1, 2, 3)]
        for key, arm in zip(names[:2], ARMS)
    }
    table = tab38.compare({**runs, "unused": [None] * 3}, names)
    del table["versions"]["unused"]
    ratios = table["pairs"]["gem/38"]
    table["pairs"] = {"gem/38": ratios}
    table["rounds"] = table.pop("triples")
    complete = all("gem/38" in pair for pair in table["rounds"])
    words = {
        "first faster": "gem faster",
        "second faster": "38 faster",
        "level": "level",
    }
    ratios["wording"] = words[ratios["wording"]] if complete and matched else "no claim"
    return table


def score():
    need(30)
    rows = {}
    order = read(ROOT / "rounds.json")["order"]
    require(order == list(schedule(SMOKE)), "incomplete or reordered rounds")
    for name in order:
        path = ROOT / name / "result.json"
        run = read(path)
        require(
            run["name"] == name and all(run[k] == v for k, v in IDENTITY.items()),
            "mixed run",
        )
        if run["valid"] and not SMOKE:
            if run["arm"] == "WM" and run["j"] == 16:
                require(
                    read(path.with_name("tmpfs.json"))["observed_files"],
                    "missing T4 evidence",
                )
            rows[name] = tab38.load(path)
        else:
            # Keep failed receipts even if staging failed before any measurements.
            rows[name] = {**run, "ok": False}
    try:
        comparison = compare_images()
        matched = comparison["pairs"]["WM38-GC"]["same_image"]
    except (Exception, SystemExit) as exc:
        logger.exception("Image check unavailable")
        comparison = {"unavailable": failure("image check", exc)}
        matched = False
    complete = (
        all(r["valid"] for r in rows.values()) and "unavailable" not in comparison
    )
    if SMOKE:
        save(ROOT / "summary.json", complete=complete, commands=list(rows))
        return
    tables = {j: timing(j, rows, matched) for j in THREADS}
    save(
        ROOT / "summary.json",
        complete=complete,
        build=read(ROOT / "build.json"),
        runs=rows,
        timings=tables,
        images=comparison,
    )
    with (ROOT / "tab.md").open("w") as out:
        print(
            f"Candidate {SHA} (declares {IDENTITY['declared_version']}) / WSClean 3.8",
            file=out,
        )
        status = (
            "matched accuracy, the same image"
            if matched
            else "matched settings, different products"
        )
        if "unavailable" in comparison:
            status = "unavailable"
        print("\nRound 1 at 16 threads,", status, file=out)
        print(json.dumps(comparison), file=out)
        for j, t in tables.items():
            print(f"\n### -j {j}\n", file=out)
            print(
                "| Arm | Wall s | CPU s | Memory GB | Failed |\n|---|---|---|---|---|",
                file=out,
            )
            for arm, v in t["versions"].items():
                cells = " | ".join(tab38.cell(v, m) for m in tab38.MEAS)
                print(f"| {arm} | {cells} | {v['failed']} |", file=out)
            r = t["pairs"]["gem/38"]
            print(
                "\ngem/38",
                r["wording"],
                "\n\nPaired median [range] and §6 ratio [range]\n",
                file=out,
            )
            for m in tab38.MEAS:
                print("-", m, tab38.fmt(r, m), file=out)


def held(phase):
    grant = os.environ["RANG_HEAVY_LOCK_HELD"]
    expected = (
        "16:64"
        if "--slots" in BOOKINGS[phase]
        else f"{os.environ['RANG_HEAVY_SLOTS']}:{os.environ['RANG_HEAVY_MEM_GB']}"
    )
    require(grant == expected and os.nice(0) == 19, f"wrong hold or priority {grant}")
    require(harness() == read(ROOT / "start.json")["harness"], "runner changed")
    if not SMOKE:
        clearance()
    end = ROOT / "holds" / f"{phase}.json"
    require(not end.exists(), "repeated phase")
    g.log("granted", phase, grant)
    if phase != "prepare":
        verify()
        require(check_input() == read(ROOT / "input.json")["sha256"], "input drift")
    {"prepare": prepare, "rounds": rounds, "score": score}[phase]()
    verify()
    save(end, grant=grant, finished=True)


if __name__ == "__main__":
    MODE, DATE, action = sys.argv[1:]
    require(os.uname().nodename.split(".")[0] == "nash", "nash only")
    require(MODE in ("smoke", "run") and re.fullmatch("[0-9]{8}", DATE), "use chain.sh")
    SMOKE = MODE == "smoke"
    SMOKE_ROOT = OUT / f"{DATE}-g7s12-smoke"
    ROOT = SMOKE_ROOT if SMOKE else OUT / f"{DATE}-g7s12"
    MS = ROOT / "inputs/cal.ms"
    if action == "preflight":
        require(
            not ROOT.exists() and not ROOT.is_symlink(), f"refusing existing {ROOT}"
        )
        harness()
        need(60)
        if not SMOKE:
            clearance()
    elif action == "chain":
        chain()
    else:
        held(action)
