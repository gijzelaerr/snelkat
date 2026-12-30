# SPDX-License-Identifier: MIT
"""Stage each observation independently. Check actual jobs, including the untimed cabs."""

import re
import shlex
import time
from pathlib import Path

import campaign as c
import numpy as np
import provenance as prov
import yaml
from casacore.tables import table

# chunk, maximum chunks, solver threads, image threads, parallel grids, tmpfs
STOCK = (120, 1, 1, 16, 1, False)
CONTROL = (240, 4, 15, 16, 1, False)
CANDIDATES = {
    "U0": CONTROL,
    "B2": (120, 2, 7, *CONTROL[3:]),
    "B1": (120, 1, 15, *CONTROL[3:]),
    "W3": (*CONTROL[:3], 16, 3, False),
    "W8": (*CONTROL[:3], 8, 1, False),
    "T4": (*CONTROL[:5], True),
}
TARGET = "ILTJ153010"


def flags(ms, out):
    with table(str(ms), ack=False) as t:
        rows = t.nrows()
        bits = np.empty((rows, (t.getcell("FLAG", 0).size + 7) // 8), dtype=np.uint8)
        for i in range(0, rows, 10000):
            a = t.getcol("FLAG", i, min(10000, rows - i))
            bits[i : i + len(a)] = np.packbits(a.reshape(len(a), -1), axis=1)
        np.savez(out, flag=bits, row=t.getcol("FLAG_ROW"))
    return {"rows": rows, "sha256": c.sha(out)}


def flag_diff(a, b):
    with np.load(a) as x, np.load(b) as y:
        xa, xb = x["flag"], y["flag"]
        c.require(xa.shape == xb.shape, "flag shape")
        return {
            "cells_differ": int(np.unpackbits(xa ^ xb).sum()),
            "rows_differ": int((x["row"] != y["row"]).sum()),
        }


def check_input(base, live, out, *, strict=False):
    expected = c.read(c.FAIR / "input-check.json")["sha256"]
    actual = c.fair.tree_sha(c.real(base))
    c.real(live)
    # HISTORY varies after flag__2. Compare FLAG and FLAG_ROW cellwise,
    # including the actual working copy after setting the holdout.
    bad = [k for k in set(expected) | set(actual) if actual.get(k) != expected.get(k)]
    with (
        table(str(base), ack=False) as t,
        table(str(c.PRISTINE), ack=False) as ref,
        table(str(live), ack=False) as w,
    ):
        c.require(
            t.nrows() == ref.nrows() == w.nrows() == 439425
            and len(np.unique(t.getcol("TIME"))) == 225,
            "wrong scan 4 input",
        )
        for col in (
            "UVW",
            "WEIGHT",
            "SIGMA",
            "FLAG_ROW",
            "ANTENNA1",
            "ANTENNA2",
            "TIME",
            "SCAN_NUMBER",
            "FIELD_ID",
            "DATA_DESC_ID",
        ):
            c.require(
                np.array_equal(t.getcol(col), ref.getcol(col))
                and np.array_equal(t.getcol(col), w.getcol(col)),
                col,
            )
        diff = held = 0
        for i in range(0, t.nrows(), 10000):
            n = min(10000, t.nrows() - i)
            v = ref.getcol("FLAG", i, n)
            diff += int(np.count_nonzero(t.getcol("FLAG", i, n) != v))
            v[:, np.isin(np.arange(1024) % 8, [3, 4, 5, 6]), :] = True
            held += int(np.count_nonzero(w.getcol("FLAG", i, n) != v))
    c.receipt(out, sha256=actual, differ=bad, flag_diff=diff, heldout_diff=held)
    c.require(
        not diff
        and not held
        and all(
            not strict and (k.startswith("HISTORY/") or k == "table.f14_TSM0")
            for k in bad
        ),
        "R0s input mismatch",
    )


def environment(root, arm, row, settings, trial=False, tmp=None):
    """k.sh supports H for a row table. Only the table is local to this attempt."""
    install = c.K if arm == "K" else c.U
    env = {
        "CARACAL": str(install),
        "CARACAL_IMAGES": str(install / "images"),
        "CLEARCAL": "1",
        "H": str(c.H),
    }
    if arm == "U" or c.SMOKE:
        folder = root / "recipe"
        folder.mkdir()
        for f in ("row.py", "kconfig.py", "heldout.py", "fixms.sh", "fixms.py"):
            (folder / f).symlink_to(c.H / f)
        env["H"] = str(folder)
        rows = c.read(c.H / "rows.json")
        chunk, maxc, threads, j, pg, t4 = settings
        cal = {
            "cal_timeslots_chunk": chunk,
            "cal_cubical.dist_max_chunks": maxc,
            "cal_cubical.dist_nthread": threads,
            "cal_cubical.dist_pin": "",
            "image.ncpu_img": j,
            "image.nr_parallel_grid": pg,
            "image.absmem": 100.0,
        }
        if arm == "K":
            # S0 already specifies the stock chunking. 1.2.2 has no dist_nthread.
            cal = {}
        if trial or c.SMOKE:
            cal["cal_niter"] = 1
        if t4:
            key = c.load(c.ROOT / "build.json")["installation"]["schema"]["key"]
            cal["image." + key] = str(tmp)
            env["APPTAINER_BINDPATH"] = f"{tmp}:{tmp}"
        for key, value in cal.items():
            rows[row]["deviations"]["selfcal." + key] = [
                value,
                "U tuning: disable CubiCal worker pinning"
                if key == "cal_cubical.dist_pin"
                else "frozen tuned CARACal search",
            ]
        c.atomic(folder / "rows.json", rows)
    return env


def verify_argv(argv, opts):
    for flag, value in opts.items():
        c.require(
            argv.count(flag) == 1 and argv[argv.index(flag) + 1] == str(value),
            f"expected {flag} {value}: {argv}",
        )


def evidence(k, rec, settings, n, smoke, tmp):
    log = (k / "out/phase-D.log").read_text(errors="replace")
    chunk, maxc, threads, j, pg, t4 = settings
    c.guard(str(rec["env"]["CARACAL_IMAGES"]) in log, "wrong SIF directory")
    images = re.findall(r"running WSClean: (wsclean .*)", log)
    solves = re.findall(r"Running (gocubical .*)", log)
    logs = sorted((k / "output/continuum/selfcal_products").glob("*_cubical.log"))
    c.guard(
        len(images) == log.count("WSClean version 3.6 (2025-02-07)") == n + 1
        and len(solves) == len(logs) == n,
        "missing cab invocation",
    )
    stops = []
    executable = c.load(c.ROOT / "build.json")["installation"]["executables"][
        "stock" if threads == 1 else "native"
    ]
    for i, line in enumerate(images):
        argv = shlex.split(line)
        actual = [x for x in rec["execs"] if x["binary"] and x["argv"][1:] == argv[1:]]
        c.guard(
            actual and all(x["binary"] == executable for x in actual),
            f"wrong or unobserved WSClean executable, image {i + 1}",
        )
        verify_argv(
            argv,
            {
                "-j": j,
                "-parallel-gridding": pg,
                "-abs-mem": "100.0",
                "-data-column": "CORRECTED_DATA" if i else "DATA",
                "-auto-mask": "6.0" if i else "10.0",
                "-auto-threshold": "0.5",
                "-padding": "1.3",
                "-channels-out": 3,
                "-fit-spectral-pol": 2,
                "-niter": 1000000,
                "-gain": "0.1",
                "-mgain": "0.9",
                "-pol": "I",
                "-wstack-nwlayers-factor": 3,
                "-weight": "briggs",
                "-scale": "6.0asec" if smoke else "2.0asec",
            },
        )
        size = "1024" if smoke else "4096"
        c.require(
            argv[argv.index("-size") + 1 : argv.index("-size") + 3] == [size, size]
            and "-join-channels" in argv
            and "-no-mf-weighting" in argv
            and "-save-source-list" in argv
            and argv[argv.index("-weight") + 2] == "0.0"
            and "-no-update-model-required" not in argv,
            "wrong image or prediction",
        )
        c.require(("-temp-dir" in argv) == bool(t4), "unexpected scratch")
        if t4:
            verify_argv(argv, {"-temp-dir": tmp})
        section = log.split("running WSClean: ")[i + 1].split("job complete at")[0]
        reason = re.findall(
            r"(?im)^.*(?:stopped on|stopping|maximum number|iteration limit).*", section
        )
        c.require(reason, "missing CLEAN stop reason")
        stops.append(reason[-1])
        prov.last_k(k, i + 1)
    workers = []
    for line, path in zip(solves, logs, strict=True):
        argv = shlex.split(line)
        verify_argv(
            argv,
            {
                "--dist-ncpu": 16,
                "--data-time-chunk": chunk,
                "--dist-max-chunks": maxc,
                "--g-time-int": 16 if smoke else 120,
                "--g-freq-int": 0,
                "--data-freq-chunk": 0,
                "--g-type": "f-slope",
                "--g-update-type": "phase-diag",
                "--weight-column": "WEIGHT",
                "--data-column": "DATA",
                "--g-clip-low": "0.5",
                "--g-clip-high": "2.0",
                "--madmax-plot": 1,
                "--model-list": "MODEL_DATA",
                "--madmax-enable": 1,
                "--madmax-threshold": "0,10",
                "--out-plots": 1,
                "--sol-term-iters": 50,
                "--out-mode": "sc",
            },
        )
        text = path.read_text(errors="replace")
        c.require(
            "started /opt/venv/bin/" + line in text,
            f"cab and CubiCal log disagree {path}",
        )
        if threads != 1:
            verify_argv(argv, {"--dist-nthread": threads})
            if not c.SMOKE:
                verify_argv(argv, {"--dist-pin": "None"})
            c.require("Cannot use TBB" not in text + log, "TBB fallback")
        count = 2 if maxc == 2 else 1
        c.require(
            re.search(
                rf"multi-process mode: {count}\+1 workers, --dist-nthread {threads}\b",
                text,
            ),
            f"wrong worker layout {path}",
        )
        workers.append(
            {
                "log": path,
                "sha256": c.sha(path),
                "workers": count,
                "threads": threads,
                "flags_and_stops": [
                    x
                    for x in text.splitlines()
                    if re.search(
                        "MadMax|new data flags|converg|iters,|stall|terminated",
                        x,
                        re.IGNORECASE,
                    )
                ],
            }
        )
    times = c.cab_times(log)
    expected = [
        item
        for i in range(1, n + 1)
        for item in (f"image-field0-iter{i}", f"calibrate-cubical-field0-iter{i}")
    ] + [f"image-field0-iter{n + 1}"]
    c.require(
        [x[0] for x in times[1:-1]] == expected
        and "_selfcal_before" in times[0][0]
        and "_selfcal_after" in times[-1][0],
        "missing or reordered jobs",
    )
    if c.SMOKE:
        c.require(
            any((k / "output").rglob("*g-delay-gains-1-*.parmdb")),
            "missing first CubiCal gains",
        )
        return {
            "images": images,
            "solves": solves,
            "workers": workers,
            "cubical": rec["cubical"],
        }
    cabs = {}
    for name, a, b in times:
        s = [v for v in rec["samples"] if a <= rec["start_epoch"] + v[0] <= b]
        c.require(s and b > a, name)
        cores = np.array([v[3] for v in s])
        cabs[name] = {
            "wall_s": b - a,
            "mean": float(cores.mean()),
            "p95": float(np.percentile(cores, 95)),
            "above2": float((cores > 2).mean()),
            "above8": float((cores > 8).mean()),
            "peak_rss_gb": max(v[1] for v in s) / 1e9,
            "cpu_s": float(cores.mean() * (b - a)),
        }
        if t4 and name.startswith("image"):
            c.require(any(v[4] > 4096 for v in s), "no private T4 evidence")
    pair_load = [
        max(0, h - own)
        for t, _, h, own, _ in rec["samples"]
        if times[1][1] <= rec["start_epoch"] + t <= times[2][2]
    ]
    return {
        "pair_neighbour_mean": sum(pair_load) / len(pair_load),
        "images": images,
        "solves": solves,
        "workers": workers,
        "stops": stops,
        "cabs": cabs,
        "pair_s": times[2][2] - times[1][1],
        "image_s": times[1][2] - times[1][1],
        "solve_s": times[2][2] - times[2][1],
    }


def phase_d(
    root, arm, row, settings, env, live, tmp, *, trial=False, compare_times=True
):
    k = root / "K"
    smoke = row in ("S0", "S0-kt")
    if not smoke:
        c.require(c.free_shm() >= 37e9, "insufficient CubiCal shared memory")
    c.run("sync", "-f", live)
    imgs = Path(env["CARACAL_IMAGES"])
    c.fair.preread(
        "k0",
        live,
        Path(env["CARACAL"]) / "venv/lib",
        *(
            p.resolve()
            for p in imgs.glob("*.sif")
            if re.search("casa_|cubical|wsclean", p.name)
        ),
    )
    cmd = ["bash", c.H / "k.sh", row, root]
    ready = time.monotonic()
    rec = c.sample(
        k,
        cmd,
        env,
        64 if smoke else (160 if arm == "K" else c.PEAK_GB),
        arm=arm,
        tmp=tmp,
        allow_failure=trial,
    )
    if rec["rc"]:
        return {"valid": False, "reason": f"rc {rec['rc']}", "ready": ready}
    config = k / "out/kconfig.json"
    c.receipt(config, **c.read(config))
    try:
        ev = evidence(k, rec, settings, 1 if trial or c.SMOKE else 2, smoke, tmp)
    except (ValueError, IndexError, FileNotFoundError) as exc:
        if not trial:
            raise
        return {"valid": False, "reason": repr(exc), "ready": ready}
    c.receipt(k / "evidence.json", **ev)
    c.require(
        (k / "out/config.sha256").read_text().split()[0] == prov.SAMPLE, "stock config"
    )
    if c.SMOKE:
        return {"ready": ready, "arm": arm, "passed": True}
    return dict(
        **ev,
        ready=ready,
        compare_times=compare_times,
        valid=not compare_times
        or (ev["pair_neighbour_mean"] if trial else rec["neighbour_mean"]) <= 4,
        config=c.sha(k / "run.yml"),
        delta=c.sha(k / "run.yml.diff"),
        flags=flags(live, k / "flags.npz"),
        **cost(rec),
    )


def cost(rec):
    return {
        key: rec[key]
        for key in (
            "wall_s",
            "cpu_s",
            "peak_rss_gb",
            "tmpfs_gb",
            "peak_gb",
            "neighbour_mean",
        )
    }


def observation(root, arm, settings, *, trial=False, smoke=False):
    start = time.monotonic()
    root.mkdir(parents=True)
    k = root / "K"
    row = ("S0" if arm == "K" else "S0-kt") if smoke else "R0s"
    c.receipt(root / "attempt.json", arm=arm, settings=settings, build=prov.verify())
    with c.scratch(settings[-1]) as tmp:
        env = environment(root, arm, row, settings, trial, tmp)
        src = c.real(Path(c.read(c.H / "rows.json")[row]["source_ms"]))
        if smoke:
            with table(str(src), ack=False) as cut:
                c.require(
                    cut.nrows() == 74214 and cut.getcell("FLAG", 0).shape == (1024, 4),
                    "wrong S0 smoke input",
                )
        if not smoke:
            # #65's manifest predates FLAG_CATEGORY. Check the frozen managers
            # and the whole copy against the live source before shaping it.
            staged = k / "msdir" / f"{src.stem}-{TARGET}-corr.ms"
            staged.parent.mkdir(parents=True)
            c.run(*c.binding(arm), "cp", "-a", src, staged)
            check = k / "base-check.json"
            c.run(
                *c.binding(arm),
                c.PY,
                c.RES / "flux-gap-65/verify_base.py",
                c.fair.BASE_MAN,
                staged,
                src,
                log=check,
            )
            c.receipt(check, **c.read(check))
        c.run(
            *c.binding(arm),
            "bash",
            c.H / "k.sh",
            row,
            root,
            env={**env, "K_PREP": "1"},
            log=root / "prep.log",
        )
        config = k / "out/kconfig.json"
        c.receipt(config, **c.read(config))
        (live,) = (k / "msdir").glob("*-corr.ms")
        base = k / "target-flagged.ms"
        if not smoke:
            check_input(base, live, k / "input-check.json")
        result = phase_d(
            root,
            arm,
            row,
            settings,
            env,
            live,
            tmp,
            trial=trial,
            compare_times=not smoke,
        )
    if c.SMOKE:
        c.require(result["passed"], arm)
        c.drop_ms(live)
        if arm != "K":
            c.drop_ms(base)
        return
    result.update(
        prep_s=result.pop("ready") - start,
        arm=arm,
        settings=settings,
    )
    c.receipt(root / "result.json", **result)
    if not trial or result.get("reason"):
        c.drop_ms(live)
    if smoke or trial:
        c.drop_ms(base)
    return result


def candidate(root):
    start = time.monotonic()
    root.mkdir(parents=True)
    c.receipt(root / "attempt.json", arm="A", build=prov.verify())
    ms = root / "run.ms"
    source = c.real(c.SMOKE_MS if c.SMOKE else c.PRISTINE)
    c.run(*c.binding("A"), "cp", "-a", source, ms)
    c.run("chmod", "-R", "u+w", ms)
    if not c.SMOKE:
        c.require(
            c.fair.tree_sha(c.real(ms))
            == c.read(c.FAIR / "input-check.json")["sha256"],
            "A copy",
        )
    c.run(*c.binding("A"), c.PY, c.H / "heldout.py", ms)
    cfg = root / "selfcal.yaml"
    if c.SMOKE:
        recipe = yaml.safe_load(prov.CFG.read_text())
        recipe["image"].update(size=[1024, 1024], scale="6asec")
        recipe["selfcal"].update(rounds=1, terms=[{"type": "Sd", "solint": 16}])
        cfg.write_text(yaml.safe_dump(recipe, sort_keys=False))
    else:
        c.copy(prov.CFG, cfg)
        c.require(c.sha(cfg) == c.sha(prov.CFG), "changed A YAML")
        check_input(c.PRISTINE, ms, root / "input-check.json", strict=True)
    c.run("sync", "-f", ms)
    c.fair.preread("node0", ms, c.A / "lib", root / "selfcal.yaml")
    prep = time.monotonic() - start
    rec = c.sample(
        root,
        [
            c.A / "bin/snel",
            "selfcal",
            "--run-dir",
            root / "selfcal",
            root / "selfcal.yaml",
            ms,
        ],
        {},
        48,
        arm="A",
    )
    if c.SMOKE:
        (gains,) = (root / "selfcal/selfcal").glob("*/round-1/gains.qc")
        c.require(gains.is_dir() and any(gains.iterdir()), "A skipped round 1")
        c.drop_ms(ms)
        return
    result = dict(
        arm="A",
        valid=rec["neighbour_mean"] <= 4,
        prep_s=prep,
        flags=flags(ms, root / "flags.npz"),
        **cost(rec),
    )
    c.receipt(root / "result.json", **result)
    c.drop_ms(ms)
    return result
