# SPDX-License-Identifier: MIT
"""One R3 selfcal, speed-main-vs-070 amendment 2. Launched only by chain080.sh."""

import json
import math
import os
import re
import shutil
import subprocess
import sys
import tarfile
import time
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
# The runner postdates the candidate. Use the candidate checkout for the December helpers.
sys.path.insert(0, str(Path.cwd() / "research/results/speed-main-vs-070"))
import rerun72 as dec
from rerun72 import bounds
from rerun72 import r3rf as r

SHA = "5bd1022bd85c0f6b6a1acc0cab580a2d39d06e7b"
IDENTITY = {"main_sha": SHA, "declared_version": "0.7.0"}
WHEEL_SHA = "eeddb623242a4cb9f4f1dbf73f7992d38e597c4eb9863b4e7da988bc7675247b"
G7 = dec.O / "20261230-r0s-080"
A = G7 / "venv-A"
OLD = dec.OLD_L
Q = OLD / "score-q/Q"
PY = OLD / "env/venv-py/bin/python"
BPY = OLD / "env/venv-bdsf/bin/python"
CASA = OLD / "env/sif/casa.sif"
REF = r.HERE / "receipts"
TARGET = OLD / "R/target.ms"
POST = ("F-Q.json", "cat-Q.json", "sources.json", "Q.npz", "bounds.json")
WSC = "WSClean version 3.8 (2026-11-10)"
LOCK = Path.home() / "Github/rang/tools/heavy_lock.py"
BOOKINGS = {"prepare": "16:64", "arm": "44:320", "score": "16:64"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def save(path, **data):
    tmp = path.with_name(path.name + ".part")
    tmp.write_text(json.dumps({**data, **IDENTITY}, indent=1, allow_nan=False) + "\n")
    tmp.replace(path)


def output(*cmd):
    return subprocess.check_output(cmd, text=True).strip()


def need(g):
    # Quota reports KiB. Do not round usage down to a whole G at the cap.
    used = next(
        int(line.split()[1].rstrip("*"))
        for line in output("quota", "-w").splitlines()
        if line.startswith("/")
    )
    r.log("quota KiB", used, "allow G", g)
    require(used + g * 1048576 <= 9700 * 1048576, f"quota + {g} G exceeds 9,700 G")


def harness():
    require(
        output("git", "rev-parse", "HEAD") == SHA
        and not output("git", "status", "--porcelain"),
        "need clean candidate",
    )
    return {str(p): r.sha(p) for p in (HERE / "chain080.sh", Path(__file__), LOCK)}


def candidate():
    """Check just A against §11's builder, archived digest and installed files."""
    record = r.jl(G7 / "build.json")
    wheel = record["wheels"]["A"]
    build = G7 / "build"
    digest, rel, size = (build / "sha256.txt").read_text().split()
    path = build / rel
    require(
        all(record[k] == wheel[k] == v for k, v in IDENTITY.items())
        and (build / "source-commit.txt").read_text().strip() == wheel["source"] == SHA
        and not (build / "source-status.txt").read_text().strip()
        and path == Path(wheel["wheel"])
        and path.resolve().parent == (build / "dist").resolve()
        and path.stat().st_size == int(size)
        and r.sha(path) == digest == wheel["wheel_sha256"] == WHEEL_SHA,
        "wrong §11 wheel",
    )
    python = A / "bin/python"
    version, module = output(
        python,
        "-IB",
        "-c",
        "import sys, snel._core as c; from importlib.metadata import version; "
        "assert sys.version_info[:2] == (3, 12); print(version('snelkat')); print(c.__file__)",
    ).splitlines()
    so = Path(module).resolve()
    require(
        version == wheel["version"] == IDENTITY["declared_version"]
        and so.is_relative_to(A.resolve())
        and r.sha(so) == wheel["extension_sha256"]
        and output("uv", "pip", "freeze", "-p", python).splitlines() == wheel["freeze"],
        "wrong §11 installation",
    )
    with zipfile.ZipFile(path) as z:
        z.getinfo(f"snel/{so.name}")
        for name in z.namelist():
            if name.startswith("snel/") and not name.endswith("/"):
                require((so.parent.parent / name).read_bytes() == z.read(name), name)
    r.sh([A / "bin/snel", "config", "check", r.CFG])
    return wheel


def reference():
    """Hash all Q inputs, including those for which December kept no digest."""
    files = [OLD / "score-q/post" / name for name in POST]
    files += [Q / f"out/img-3-MFS-{p}.fits" for p in ("image", "residual", "model")]
    for k in (1, 2, 3):
        log = Q / f"out/image-{k}.log"
        require(WSC in log.read_text(errors="replace"), f"wrong WSClean in {log}")
        files.append(log)
    require(
        r.wsc_final(Q) == r.jl(REF / "score.json")["bounds"]["R"]["t2"]["comparator"],
        "Q cycles differ",
    )
    files += [
        PY,
        BPY,
        CASA,
        A / "bin/snel",
        r.CFG,
        dec.BOUNDS,
        OLD / "ref/target-fingerprint-recheck.json",
        OLD / "ref/target-tree-sha256.json",
    ]
    for p in files:
        require(p.is_file() and p.stat().st_size, f"missing or empty {p}")
    hashes = {str(p): r.sha(p) for p in files}
    require(
        hashes[str(CASA)] == r.jl(REF / "prep.json")["sif casa"]["sha256"],
        "wrong CASA SIF",
    )
    require(
        hashes[str(dec.BOUNDS)]
        == hashes[str(OLD / "score-q/post/bounds.json")]
        == r.BOUNDS_SHA,
        "wrong bounds",
    )
    require(hashes[str(r.CFG)] == r.sha(REF / "selfcal-R.yaml"), "wrong R3 config")
    return hashes


def fingerprint(tag):
    dest = ROOT / f"fingerprint-{tag}.json"
    r.sh([PY, r.HERE / "fingerprint.py", r.TARGET, dest])
    require(
        r.jl(dest)
        == r.jl(OLD / "ref/target-fingerprint-recheck.json")
        == r.jl(REF / "onegc.json")["target_fingerprint"],
        f"target changed ({tag})",
    )


def prepare():
    # The run and scoring MS coexist until the final score is on disk.
    need(1 if SMOKE else 535)
    for name in (
        "numactl",
        "ionice",
        "apptainer",
        "uv",
        "sync",
        "cp",
        "find",
        "xargs",
        "cat",
        "/usr/bin/time",
    ):
        require(shutil.which(name), f"missing {name}")
    for helper in (
        r.CPU / "sampler.py",
        r.HERE / "arm-r.sh",
        r.HERE / "fingerprint.py",
        r.S65 / "prep.py",
        r.S65 / "score.py",
        dec.RES / "flux-gap-65/flux.py",
        dec.RES / "cubical-oracle/imgdiff.py",
        r.H430 / "row.py",
        r.H430 / "rows.json",
        r.H430 / "post.sh",
        r.H430 / "common.sh",
    ):
        require(helper.is_file(), f"missing {helper}")
    wheel = candidate()
    inputs = reference()
    require(
        not TARGET.is_symlink() and not any(p.is_symlink() for p in TARGET.rglob("*")),
        "linked source MS",
    )
    with tarfile.open(REF / "run-20261224-receipts.tar.gz") as archive:
        for name in (
            "ref/target-tree-sha256.json",
            "ref/target-fingerprint-recheck.json",
            "score-q/post/F-Q.json",
            "score-q/post/cat-Q.json",
            "score-q/post/sources.json",
        ):
            require(
                (OLD / name).read_bytes() == archive.extractfile(name).read(),
                f"changed {name}",
            )
    # Link only the data files. Casacore must have private table.lock files.
    tree = r.jl(OLD / "ref/target-tree-sha256.json")
    require(r.tree_sha(TARGET) == tree and "table.dat" in tree, "wrong R3 target")
    for name in tree:
        dst = r.TARGET / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.hardlink_to(TARGET / name)
    # 2026-12-31: the R3 target's SPECTRAL_WINDOW/table.dat still says 0 rows; casacore
    # takes the row count from the table.lock sync record, which the tree leaves out.
    # Give every table a private copy of its source lock (never a link).
    for lock in sorted(TARGET.rglob("table.lock")):
        shutil.copyfile(lock, r.TARGET / lock.relative_to(TARGET))
    rows = output(
        PY,
        "-Ic",
        "import sys, casacore.tables as t; print(t.table(sys.argv[1], ack=False).nrows())",
        r.TARGET / "SPECTRAL_WINDOW",
    )
    require(rows == "1", f"staged SPECTRAL_WINDOW has {rows} rows")
    fingerprint("before")
    save(
        ROOT / "inputs.json",
        harness=harness(),
        wheel=wheel,
        sha256=inputs,
        target=str(TARGET),
    )
    if not SMOKE:
        require(r.jl(ROOT / "inputs.json") == clearance(), "inputs changed after smoke")


def run_m():
    d = ROOT / "R"
    ms = d / "run.ms"
    need(535)
    r.write_cfg("M", d / "selfcal.yaml")  # rerun72 installs the unchanged R3 YAML
    require(r.sha(d / "selfcal.yaml") == r.sha(r.CFG), "configuration drift")
    r.stage(d, ms)
    require(
        ms.is_dir()
        and not ms.is_symlink()
        and not (ms / "table.dat").samefile(TARGET / "table.dat"),
        "not a run copy",
    )
    # R3's column allowance after staging, plus the separate score copy.
    need(130 + 260)
    r.sh(
        [
            *r.MASK,
            "bash",
            "-o",
            "pipefail",
            "-c",
            'find "$@" -type f -print0 | xargs -0 cat >/dev/null',
            "_",
            ms,
            A,
        ]
    )
    cmd = [
        "python3",
        r.CPU / "sampler.py",
        d / "sample",
        "--pin",
        "0",
        "--follow",
        d / "out/selfcal.log",
        "--follow",
        d / "selfcal/selfcal/*/*/snelclean.log",
        "--",
        *r.MASK,
        "bash",
        r.HERE / "arm-r.sh",
        d,
        A,
    ]
    env = {"SNEL_GEMCLEAN_TRACE": "1", "SNEL_WGRIDDER_TIMING": "1"}
    save(
        d / "command.json", argv=list(map(str, cmd)), trace=env, wheel_sha256=WHEEL_SHA
    )
    rc = subprocess.run(cmd, env={**os.environ, **env}, check=False).returncode
    save(d / "result.json", rc=rc, failed=rc != 0)
    require(rc == 0, f"M failed rc={rc}, no retry")


def final_image(d):
    # fsd.images reads gemclean.log. The pinned candidate writes snelclean.log.
    (report,) = (d / "selfcal/selfcal").glob("*/final/image-report.json")
    log = report.with_name("snelclean.log").read_text(errors="replace")
    mask = re.findall(
        r"^auto-mask: (?:threshold reached|mask construction ended) in major iteration (\d+)$",
        log,
        re.MULTILINE,
    )
    return {
        "major_cycles": len(r.jl(report)["run"]["cycles"]),
        "mask_iteration": int(mask[-1]) if mask else None,
    }


def quality(measures, final, q, diff):
    require(
        all(math.isfinite(x) for x in measures.values())
        and all(
            math.isfinite(diff[k])
            for k in ("model_sum_ratio", "peak_ratio", "resid_rrms_ratio")
        ),
        "non-finite quality measure",
    )
    for image in (final, q):
        for key in ("major_cycles", "mask_iteration"):
            require(type(image[key]) is int and image[key] > 0, f"missing {key}")
    require(
        diff["radius_deg"] == 0.95
        and diff["diff_rms_over_resid_b"] == measures["imgdiff"] >= 0,
        "inconsistent imgdiff",
    )
    five = bounds.read_against(measures, dec.limits(dec.BOUNDS), "Q")
    six = r.t2(final, q, diff)
    return {
        "bounds_430": {**five, "comparator": "Q"},
        "t2": six,
        "bounds_met": five["comparable"] and six["all"],
    }


def cleanup(root):
    require(not root.is_symlink() and (root / "score.json").is_file(), "scores missing")
    copies = [root / "R/run.ms", root / "post/score-R.ms"]
    for p in copies:
        require(
            p.is_dir() and p.resolve() == root.resolve() / p.relative_to(root),
            f"unsafe cleanup {p}",
        )
    for p in copies:
        r.log("removing", p)
        shutil.rmtree(p)


def score():
    need(260)
    post = ROOT / "post"
    post.mkdir()
    (ROOT / "Q").symlink_to(Q, target_is_directory=True)
    for name in POST:
        shutil.copyfile(OLD / "score-q/post" / name, post / name)
    r.sh(
        ["bash", r.H430 / "post.sh", "R3", ROOT, "rq"],
        env=dict(os.environ, PY=str(PY), BPY=str(BPY), CASA=str(CASA)),
    )
    fingerprint("scored")
    measures = bounds.measures(post, "R", "Q")
    reading = quality(
        measures, final_image(ROOT / "R"), r.wsc_final(Q), r.jl(post / "diff-R-Q.json")
    )
    require(reading["bounds_430"] == r.jl(post / "read-Q.json"), "post.sh disagrees")
    m = r.jl(ROOT / "R/sample/measure.json")
    require(m["exit_code"] == 0, "failed command")
    cost = {
        k: m[k] for k in ("wall_s", "cpu_s", "peak_rss_bytes", "neighbour_cores_mean")
    }
    cost["peak_rss_gb"] = m["peak_rss_bytes"] / 1e9
    save(
        ROOT / "score.json",
        arm="M",
        reference=str(Q / "out"),
        wheel_sha256=WHEEL_SHA,
        bounds_sha256=r.BOUNDS_SHA,
        information_only=cost,
        **reading,
    )
    r.log("M bounds met", reading["bounds_met"])
    cleanup(ROOT)


def clearance():
    require(
        not SMOKE_ROOT.is_symlink()
        and (SMOKE_ROOT / "DONE").read_text().endswith(" CHAIN-END rc=0\n"),
        "missing or failed smoke",
    )
    record = r.jl(SMOKE_ROOT / "inputs.json")
    require(record["harness"] == harness(), "runner changed after smoke")
    for phase, grant in BOOKINGS.items():
        receipt = r.jl(SMOKE_ROOT / f"hold-{phase}.json")
        require(
            receipt["grant"] == grant
            and receipt["root"] == str(SMOKE_ROOT)
            and receipt["inputs"] == r.sha(SMOKE_ROOT / "inputs.json"),
            f"missing smoke {phase}",
        )
    return record


PAPER = (
    dec.O / "20261230-caracal-tuned/5bd1022bd85c0f6b6a1acc0cab580a2d39d06e7b/chain.log"
)
PAPER_END = re.compile(
    r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d{4} ended rounds (-?\d+)\n", re.MULTILINE
)


def wait_for_paper(root):
    # Coordinator 2026-12-30: prepare during the tuned paper scores, so the critical
    # arm can queue straight behind §12's critical hold (rows C, T, F wait behind both).
    r.log("waiting outside holds for", PAPER)
    while True:
        if PAPER.is_file():
            match = PAPER_END.search(PAPER.read_text(errors="replace"))
            if match:
                save(root / "paper.json", log=str(PAPER), marker=match[0].strip())
                r.log("paper hold released", match[0].strip())
                return
        time.sleep(60)


def wait_for_g7(root, previous):
    # Queue behind §12's critical ticket: wait until §12 has queued its rounds hold,
    # or has ended (pass or fail). heavy_lock serves critical tickets in order.
    log, marker = previous / "chain.log", previous / "DONE"
    r.log("waiting outside holds for §12's rounds ticket", log)
    while True:
        if marker.is_file():
            end = r.jl(marker)
            require(
                not previous.is_symlink()
                and not marker.is_symlink()
                and end["root"] == str(previous)
                and type(end["rc"]) is int,
                "wrong §12 marker",
            )
            save(root / "g7-end.json", source=str(marker), kind="ended", marker=end)
            r.log("§12 ended", end["rc"])
            return
        if log.is_file() and re.search(
            r"^\S+ queue rounds ", log.read_text(errors="replace"), re.MULTILINE
        ):
            time.sleep(60)  # its ticket is taken when heavy_lock starts
            save(root / "g7-end.json", source=str(log), kind="queued")
            r.log("§12 rounds queued")
            return
        time.sleep(30)


def held(phase):
    grant = os.environ["RANG_HEAVY_LOCK_HELD"]
    require(
        grant == BOOKINGS[phase] and os.nice(0) == 19, f"wrong booking or nice: {grant}"
    )
    with (ROOT / f"{phase}.started").open("x") as f:
        print(grant, file=f)
    if not SMOKE:
        # 2026-12-31: the paper wait is gone from chain080.sh (order only), so no
        # paper.json is written; the arm still needs §12's marker.
        if phase != "prepare":
            require((ROOT / "g7-end.json").is_file(), "missing §12 marker")
        cleared = clearance()
    r.PY = PY
    r.TARGET = ROOT / "R/target.ms"
    if phase == "prepare":
        prepare()
    else:
        inputs = r.jl(ROOT / "inputs.json")
        require(SMOKE or inputs == cleared, "inputs differ from smoke")
        require(
            inputs["harness"] == harness() and inputs["wheel"] == candidate(),
            "source or build drift",
        )
        if phase == "arm":
            r.sh([*r.MASK, "true"])
            if not SMOKE:
                try:
                    run_m()
                finally:
                    fingerprint("after")
        else:
            require(inputs["sha256"] == reference(), "reference changed before scoring")
            if SMOKE:
                r.sh(
                    [
                        PY,
                        "-B",
                        "-c",
                        "import casacore.tables, astropy.io.fits, rang.formats.quartical_store",
                    ]
                )
                r.sh([BPY, "-B", "-c", "import bdsf"])
                r.sh(["apptainer", "exec", CASA, "wsclean", "-version"])
            else:
                score()
    save(
        ROOT / f"hold-{phase}.json",
        root=str(ROOT),
        grant=grant,
        inputs=r.sha(ROOT / "inputs.json"),
    )


if __name__ == "__main__":
    mode, date, action = sys.argv[1:]
    require(
        os.uname().nodename.split(".")[0] == "nash"
        and mode in ("smoke", "run")
        and re.fullmatch("[0-9]{8}", date),
        "use chain080.sh on nash",
    )
    SMOKE = mode == "smoke"
    SMOKE_ROOT = dec.O / f"{date}-l080-smoke"
    ROOT = SMOKE_ROOT if SMOKE else dec.O / f"{date}-l080"
    if action == "check":
        require(
            not ROOT.exists() and not ROOT.is_symlink(), f"refusing existing {ROOT}"
        )
        harness()
        if not SMOKE:
            clearance()
    elif action == "wait":
        wait_for_paper(ROOT)
    elif action == "wait12":
        wait_for_g7(ROOT, dec.O / f"{date}-g7s12")
    else:
        held(action)
