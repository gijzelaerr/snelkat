# SPDX-License-Identifier: MIT
"""#605, with one C and one split. Keep the split and versions clean through both phase Ds."""

import re
import shlex
from pathlib import Path

import arms
import campaign as c
import provenance as prov
import scoring
import search
from casacore.tables import table

P = c.HERE.parent
D = c.O.parent / "uhf-s/ms/1752418159.ms"
FIELDS = ("J1939-6342", "J1609+2641")
CAL = "1:0 2:2 3:0 5:0 6:0 7:2 8:0 10:0"
SMALL = "1:8 2:2 3:0 5:0 6:5 7:2 8:5 10:8"
TARGET = "1:1 2:1 3:1 5:1 6:1 7:0 8:1 10:1"
SMOKE = c.ROOT / "smoke605"
T = c.ROWS
POST = T / "post"
K = T / "K"
R = T / "R"
BASE = K / "target-flagged.ms"
UROOT = T / "U"
IDENT = "1752418159"


def tool(root, action, *args, allowed=(0,)):
    rc = c.run(
        c.A / "bin/python",
        "-IB",
        P / "rows605.py",
        action,
        *args,
        env={"ROWS605_T": str(root)},
        allowed=allowed,
    )
    outputs = {"solutions": -1, "calrows": 2, "antennas": 1, "flags": -1}
    if action == "score" or action in outputs:
        path = root / "result.json" if action == "score" else args[outputs[action]]
        c.receipt(path, **c.read(path))
    return rc


def part(root, name, smoke=False):
    c.require(
        c.fair.tree_sha(T / "cfg") == c.load(T / "build.json")["config"],
        "changed R configuration",
    )
    c.run(
        "bash",
        P / "r605.sh",
        name,
        root,
        c.A,
        "X0" if smoke else "R1",
        T / "cfg",
        log=root / f"R-{name}.log",
    )
    for path in (root / "R/out").glob("flags-*.json"):
        c.receipt(path, **c.read(path))


def saved():
    c.budget(T, 1)
    (T / "S").mkdir()
    (T / "cfg").mkdir()
    (strategy,) = (c.K / "venv").rglob("firstpass_UHF.yaml")
    dest = T / "cfg" / strategy.name
    c.copy(strategy, dest)
    tool(T, "configs", T / "cfg", dest)
    c.receipt(
        T / "build.json",
        source=prov.verify(),
        strategy=strategy,
        config=c.fair.tree_sha(T / "cfg"),
    )
    tool(T, "preflight", "S")
    r2 = c.O / "20261216-caracal-compare-R2/runs"
    tool(
        T,
        "solutions",
        r2 / "K/output/caltables",
        r2 / "R/run/calibrate",
        T / "S/solutions.json",
    )
    tool(T, "score")


def cut(dst, picks):
    c.real(D)
    path = (
        dst.parent / f"{dst.stem}-cut-{len(list(dst.parent.glob('*-cut-*.json')))}.json"
    )
    c.run(
        c.PY,
        c.H / "cut.py",
        D,
        dst,
        *picks.split(),
        log=path,
    )
    c.receipt(path, **c.read(path))
    c.real(dst)


def versions(ms):
    return Path(str(ms) + ".flagversions")


def calibration_record(root, ms):
    post = root / "post"
    with table(str(ms / "ANTENNA"), ack=False) as ant:
        names = list(ant.getcol("NAME"))
    c.require(len(names) == 63 and names[0] == "m000", "unexpected antenna mapping")
    steps = {}
    for p in [*sorted(versions(ms).glob("flags.*")), ms]:
        with table(str(p), ack=False) as f:
            count = 0
            for start in range(0, f.nrows(), 4096):
                count += int(
                    f.getcol("FLAG", start, min(4096, f.nrows() - start)).sum()
                )
            steps[p.name] = {"rows": f.nrows(), "flagged": count}
    delays = {}
    for term in ("primary.K0", "primary.K1", "secondary.K0", "secondary.K1"):
        (p,) = (root / "K/output/caltables").glob("*_" + term)
        with table(str(p), ack=False) as tab:
            ant = tab.getcol("ANTENNA1")
            flags = tab.getcol("FLAG")
            delays[term] = {
                "table": p,
                "valid": {
                    name: int((~flags[ant == i]).sum()) for i, name in enumerate(names)
                },
            }
    logs = "\n".join(
        (root / f"K/out/phase-{phase}.log").read_text(errors="replace")
        for phase in "AB"
    )
    refs = re.findall(r"(?im)^.*refant.*$", logs)
    c.require(
        any(
            re.search(r"refant\s*[:=]\s*['\x22]?(0\b|m000)", line, re.IGNORECASE)
            for line in refs
        ),
        "no resolved refant 0",
    )
    c.receipt(
        post / "calibration.json",
        reference=names[0],
        lines=refs,
        flags=steps,
        delays=delays,
        worker_evidence=[
            x
            for x in logs.splitlines()
            if re.search(
                "firstpass_QUV|tfcrop|growfreq|crystalball|7830", x, re.IGNORECASE
            )
        ],
    )


def calibration(smoke=False):
    root, row, ident = (SMOKE, "X0", "d-cut") if smoke else (T, "R1", IDENT)
    c.budget(root, 100 if smoke else 450)
    prov.verify()
    tool(root, "preflight", "smoke" if smoke else "C")
    k, r, post = root / "K", root / "R", root / "post"
    msdir = k / "msdir"
    for p in (msdir, r, post):
        p.mkdir(parents=True)
    raw = msdir / f"{ident}.ms"
    cal = msdir / f"{ident}-cal.ms"
    cut(raw, SMALL if smoke else CAL)
    c.copy(raw, r / "cal.ms")
    c.run(
        "bash",
        c.H / "k.sh",
        row,
        root,
        env={"CLEARCAL": "1", "K_STOP": "B"},
        log=root / "crosscal.log",
    )
    c.require(
        (k / "out/config.sha256").read_text().split()[0] == prov.SAMPLE,
        "C defaults changed",
    )
    config = k / "out/kconfig.json"
    c.receipt(config, **c.read(config))
    rc = tool(root, "antennas", cal, post / "antennas.json", *FIELDS, allowed=(0, 6))
    if not smoke:
        calibration_record(root, cal)
    part(root, "cal", smoke)
    tool(
        root,
        "solutions",
        k / "output/caltables",
        r / "run/calibrate",
        post / "solutions.json",
    )
    tool(root, "calrows", cal, r / "cal.ms", post / "calrows.json", *FIELDS)
    (before_crop,) = versions(cal).glob("flags.*_flag_after")
    tool(
        root,
        "save-flags",
        cal,
        post / "K-flags-cal.npz",
        *FIELDS,
        "--table",
        before_crop,
    )
    c.drop_ms(r / "cal.ms")
    c.drop_ms(raw)
    tool(root, "score")
    if not smoke:
        c.require(
            rc == 0 and c.load(post / "antennas.json")["enough"],
            "C reported. Fewer than 50 antennas on a calibrator. Stop T and F.",
        )
    else:
        split(True)
        transfer(root, raw, True)
        c.drop_ms(r / "target.ms")
        c.drop_ms(k / "target-flagged.ms")
        c.drop_ms(msdir / f"{ident}-{arms.TARGET}-corr.ms")


def split(smoke=False):
    root, row, ident = (SMOKE, "X0", "d-cut") if smoke else (T, "R1", IDENT)
    if not smoke:
        c.budget(T, 266)
        c.require(c.load(POST / "antennas.json")["enough"], "antenna stop")
    k = root / "K"
    msdir = k / "msdir"
    raw = msdir / f"{ident}.ms"
    cut(raw, TARGET.replace("7:0", "7:40") if smoke else TARGET)
    c.run(
        "bash",
        c.H / "k.sh",
        row,
        root,
        env={"K_PREP": "1", "CLEARCAL": "1"},
        log=root / "split.log",
    )
    config = k / "out/kconfig.json"
    c.receipt(config, **c.read(config))
    c.drop_ms(msdir / f"{ident}-cal.ms")
    if smoke:
        return
    live = msdir / f"{ident}-{arms.TARGET}-corr.ms"
    c.copy(versions(live), versions(BASE))
    c.receipt(
        POST / "split.json",
        ms=c.fair.tree_sha(c.real(BASE)),
        versions=c.fair.tree_sha(c.real(versions(BASE))),
        raw=raw,
    )
    # The phase A-C and heldout receipts describe actual work shared with U.
    # Copy them before K writes phase D. Never copy a phase D success marker.
    uk = UROOT / "K"
    c.copy(k / "out/steps.tsv", uk / "out/steps.tsv")
    c.require("phase-D" not in (uk / "out/steps.tsv").read_text(), "stale T steps")
    (uk / "msdir").mkdir()
    c.copy(BASE, uk / "msdir" / live.name)
    c.copy(versions(BASE), versions(uk / "msdir" / live.name))
    for p in msdir.iterdir():
        if p.is_file() and not p.is_symlink():
            c.copy(p, uk / "msdir" / p.name)
    c.run(c.PY, c.H / "heldout.py", uk / "msdir" / live.name)
    c.require(
        c.fair.tree_sha(live) == c.fair.tree_sha(uk / "msdir" / live.name),
        "T heldout copies differ",
    )
    return live


def phase(arm):
    prov.verify()
    if arm == "K":
        live = split()
        root, settings = T, arms.STOCK
    else:
        c.continue_budget(T)
        root, settings = UROOT, search.frozen()
        live = root / f"K/msdir/{IDENT}-{arms.TARGET}-corr.ms"
        # obsconf needs the real raw cut on each call. Move it serially,
        # together with the clean snapshot used by k.sh to skip re-snapshotting.
        for src in (K / f"msdir/{IDENT}.ms", BASE):
            src.rename(root / "K" / src.relative_to(K))
    with c.scratch(settings[-1]) as tmp:
        env = arms.environment(root, arm, "R1", settings, tmp=tmp)
        result = arms.phase_d(
            root, arm, "R1", settings, env, live, tmp, exclusive=False
        )
    c.receipt(root / "K/result.json", **result)
    c.drop_ms(live)
    if arm == "U":
        (root / "K" / BASE.name).rename(BASE)
        for name, src in (("ms", BASE), ("versions", versions(BASE))):
            c.require(
                c.fair.tree_sha(src) == c.load(POST / "split.json")[name],
                "T snapshot changed",
            )


def transfer(root, raw, smoke=False):
    r = root / "R"
    raw.rename(r / "raw.ms")
    part(root, "target", smoke)
    part(root, "k-flags", smoke)
    c.drop_ms(r / "raw.ms")


def quartical():
    q = T / "Q"
    q.mkdir()
    c.run(c.PY, c.S65 / "prep.py", "arm", BASE, q / "run.ms")
    c.require(c.sha(c.Q38) == c.SIF_SHA, "wrong 3.8 build")
    cache = c.ROOT / "numba-cache"
    c.require(
        c.digest(c.fair.tree_sha(cache)) == c.load(c.ROOT / "build.json")["cache"],
        "cache changed",
    )
    env = {
        "SIF": str(c.Q38),
        "GRIDDER": "wgridder",
        "PG": "3",
        "DT": "2",
        "ST": "8",
        "AMN": "12",
        "NC": str(cache),
    }
    for step in ("image-1", "solve-1", "image-2", "solve-2", "image-3"):
        image = step.startswith("image")
        with c.scratch(image) as tmp:
            settings = (
                dict(env, TMPD=str(tmp), APPTAINER_BINDPATH=f"{tmp}:{tmp}")
                if image
                else env
            )
            c.sample(
                q / step,
                ["bash", "-x", c.FAIR / "q-fair.sh", q, step],
                settings,
                160,
                tmp=tmp,
            )
        text = (q / f"out/{step}.log").read_text(errors="replace")
        (line,) = [
            line
            for line in text.splitlines()
            if line.startswith("+") and " apptainer exec " in line
        ]
        argv = shlex.split(line)
        if image:
            final = step == "image-3"
            arms.verify_argv(
                argv,
                {
                    "-temp-dir": tmp,
                    "-gridder": "wgridder",
                    "-j": 16,
                    "-parallel-gridding": 3,
                    "-abs-mem": 100,
                    "-major-iteration-mode": "single",
                    "-auto-threshold": "0.5",
                    "-auto-mask": 10 if step == "image-1" else 6,
                },
            )
            c.require(
                "WSClean version 3.8" in text
                and str(c.Q38) in argv
                and ("-auto-mask-nmiter" in argv) == final
                and ("-no-update-model-required" in argv) == final,
                "Q build or depth",
            )
            if final:
                arms.verify_argv(argv, {"-auto-mask-nmiter": 12})
            stops = re.findall(
                r"(?im)^.*(?:stopped on|stopping|iteration limit|maximum number).*",
                text,
            )
            c.require(stops, "missing Q stop reason")
            c.receipt(
                q / step / "image.json",
                stop=stops[-1],
                major=re.findall(r"(?im)^.*major iteration.*$", text)[-3:],
                argv=argv,
            )
        else:
            c.require(
                {
                    str(c.fair.FMT),
                    "dask.threads=2",
                    "solver.threads=8",
                    "G.time_interval=120",
                    "G.freq_interval=0",
                    "mad_flags.enable=true",
                }
                <= set(argv),
                "Q solve settings",
            )
            c.receipt(q / step / "solve.json", argv=argv)
    c.drop_ms(q / "run.ms")


def target():
    c.continue_budget(T)
    prov.verify()
    transfer(T, UROOT / f"K/msdir/{IDENT}.ms")
    tool(T, "save-flags", BASE, POST / "K-flags-target.npz", arms.TARGET)
    quartical()
    for arm, run in (("K", K), ("Q", T / "Q")):
        pre = scoring.product(POST, arm, arm, run, BASE)
        if arm == "K":
            c.run(
                c.PY,
                c.H / "sources.py",
                POST / "cat-K.json",
                pre,
                POST / "sources.json",
            )
    for arm in ("K", "Q"):
        scoring.q1(POST, arm, POST)
    c.receipt(POST / "sources.json", **c.read(POST / "sources.json"))
    scoring.seal(POST)
    scoring.product(POST, "U", "U", UROOT / "K", BASE)
    scoring.q1(POST, "U", POST)
    uk = scoring.pair(POST, "U", "K", c.read(prov.FLOOR)["bounds"])
    uk["flags"] = arms.flag_diff(UROOT / "K/flags.npz", K / "flags.npz")
    scoring.limits(POST)
    part(T, "selfcal")
    scoring.product(POST, "R", "R", R, R / "target.ms")
    scoring.q1(POST, "R", POST)
    results = {
        arm: scoring.pair(POST, "R", arm, scoring.limits(POST), report_m1=arm != "Q")
        for arm in "KUQ"
    }
    results["U/K"] = uk
    results["equivalent"] = all(x["comparable"] for x in results.values())
    c.receipt(POST / "T.json", **results)
    for ms in (R / "run.ms", R / "target.ms", BASE):
        c.drop_ms(ms)
    combine()


def own():
    prov.verify()
    scoring.limits(POST)
    w = T / "own"
    c.budget(w, 320)
    r = w / "R"
    r.mkdir()
    cut(r / "cal.ms", CAL)
    cut(r / "raw.ms", TARGET)
    part(w, "own-flag")
    tool(T, "save-flags", r / "cal.ms", w / "flags-cal.npz", *FIELDS)
    tool(
        T,
        "flags",
        POST / "K-flags-cal.npz",
        w / "flags-cal.npz",
        w / "flags-calibrators.json",
    )
    part(w, "own-cal")
    c.drop_ms(r / "cal.ms")
    part(w, "target")
    tool(T, "save-flags", r / "target.ms", w / "flags-target.npz", arms.TARGET)
    tool(
        T,
        "flags",
        POST / "K-flags-target.npz",
        w / "flags-target.npz",
        w / "flags-target.json",
    )
    c.drop_ms(r / "raw.ms")
    part(w, "selfcal")
    scoring.product(POST, "F", "R", r, r / "target.ms")
    scoring.q1(POST, "F", POST)
    images = {
        arm: scoring.pair(POST, "F", arm, scoring.limits(POST), report_only=True)
        for arm in "KU"
    }
    c.receipt(w / "images.json", images=images)
    for ms in (r / "run.ms", r / "target.ms"):
        c.drop_ms(ms)
    combine()


def combine():
    tool(T, "score")
    report = c.load(T / "result.json")
    report["T"] = c.load(POST / "T.json")
    report["T"]["bounds"] = c.load(POST / "bounds.json")
    report["reading"]["T"] = (
        "all comparisons within bounds"
        if report["T"]["equivalent"]
        else "miss, withhold equivalence"
    )
    if "F" in report:
        report["F"]["images"] = c.load(T / "own/images.json")["images"]
    c.receipt(T / "result.json", **report)
