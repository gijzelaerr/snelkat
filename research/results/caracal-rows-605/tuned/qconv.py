# SPDX-License-Identifier: MIT
"""G7 §11 Q-conv, using the candidate checkout's helpers and this hold's sampler."""

import itertools
import math
import re
import shlex
import subprocess
import sys
import time

import arms
import campaign as c
import provenance as prov
import scoring

# The same by-path imports as r0s-080/r0s.py. q38 sets historical run roots
# on import. Confine its check to this campaign and keep the real input pinned.
sys.path.insert(0, str(c.RES / "g7-nash/wsc38"))
import q38
import tab38
from q38 import scatter

q38.T = scatter.T = c.PAPER
c.fair.PRISTINE = c.PRISTINE
SCRIPT = c.FAIR / "q-fair.sh"
SCORE_ERRORS = (
    OSError,
    ValueError,
    LookupError,
    ArithmeticError,
    subprocess.CalledProcessError,
)


def settings(cache):
    winner = c.read(c.FAIR / "search.json")["winner"]
    env = c.fair.q_env(winner["settings"], winner["layout"])
    env.update(SIF=q38.SIF38, NC=str(cache), AMN=scatter.LIMIT)
    c.require(
        winner["mask"] == "node1"
        and env
        == {
            "SIF": str(c.Q38),
            "NC": str(cache),
            "GRIDDER": "wgridder",
            "PG": "3",
            "DT": "2",
            "ST": "8",
            "AMN": "12",
        }
        and c.sha(c.Q38) == c.SIF_SHA,
        "wrong §11 settings or WSClean build",
    )
    return env


def verify_step(q, step, tmp):
    image = step.startswith("image")
    if image:
        c.require((q / f"out/img-{step[-1]}-MFS-image.fits").is_file(), step)
    else:
        gains = q / f"out/gains-{step[-1]}.qc"
        c.require(gains.is_dir() and any(gains.iterdir()), step)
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


def observe(root):
    start = time.monotonic()
    build = prov.verify()
    src = c.real(c.SMOKE_MS if c.SMOKE else c.PRISTINE)
    c.fair.stage(src, root, "node0")
    ms = root / "run.ms"
    if not c.SMOKE:
        arms.check_input(src, ms, root / "input-check.json", strict=True)
    cache = root / "numba-cache"
    c.copy(c.ROOT / "numba-cache", cache)
    c.require(
        c.digest(c.fair.tree_sha(cache)) == c.load(c.ROOT / "build.json")["cache"],
        "warm QuartiCal cache changed",
    )
    env = settings(cache)
    steps = scatter.STEPS[:2] if c.SMOKE else scatter.STEPS
    c.receipt(root / "attempt.json", arm="Q", build=build, steps=steps, settings=env)
    c.fair.preread("node0", ms, c.Q38, c.fair.FMT, cache)
    with c.scratch(True) as tmp:
        env.update(TMPD=str(tmp), APPTAINER_BINDPATH=f"{tmp}:{tmp}")
        prep = time.monotonic() - start
        rec = c.sample(
            root, ["bash", "-x", SCRIPT, root, *steps], env, 160, arm="Q", tmp=tmp
        )
        rows = [
            line.split("\t")
            for line in (root / "out/steps.tsv").read_text().splitlines()
        ]
        c.require(
            [name for name, _, _, rc in rows if rc == "0"] == steps
            and len(rows) == len(steps),
            "incomplete Q sequence",
        )
        for step in steps:
            verify_step(root, step, tmp)
    c.drop_ms(ms)
    if c.SMOKE:
        return
    end = q38.ended(root)
    c.require(
        end["major_iterations"] and (end["threshold"] or end["limit"]),
        "unknown Q image 3 stop",
    )
    end["converged"] = end["threshold"] and not end["limit"]
    result = dict(
        arm="Q",
        valid=rec["neighbour_mean"] <= 4,
        prep_s=prep,
        steps={name: float(b) - float(a) for name, a, b, _ in rows},
        image3_end=end,
        **arms.cost(rec),
    )
    c.receipt(root / "result.json", **result)
    return result


def check():
    """§11.3, before any new pair, including the finite check after scatter.check."""
    try:
        q38.check()
    except SystemExit as status:
        c.require(status.code == 0, "amendment 14 R/Q replay failed")
    reference = q38.bounds.measures(c.PAPER / "check", "R", "r1")
    c.require(all(math.isfinite(x) for x in reference.values()), "invalid R/Q replay")
    post = c.PAPER / "post-qconv"
    c.receipt(post / "check.json", measures=reference, tolerance=1e-9)
    c.copy(scatter.OLD / "sources.json", post / "sources.json")
    c.copy(scatter.OLD / "K.npz", post / "mask/K.npz")
    c.copy(scatter.R_POST / "Q.npz", post / "mask/Q.npz")
    return post


def product(post, name, arm, run):
    """§11's post.sh layout. Q generates its own mask, A uses r1-Q."""
    root = post / name
    p = root / "post"
    p.mkdir(parents=True)
    tag = "R" if arm == "A" else "Q"
    (root / "K").symlink_to(c.PRISTINE.parent)
    (root / tag).symlink_to(run)
    for file in ("cat-K.json", "sources.json", "bounds.json"):
        c.copy(c.H / "R0s/post" / file, p / file)
    c.copy(post / "mask/K.npz", p / "K.npz")
    if tag == "R":
        c.copy(post / "mask/Q.npz", p / "Q.npz")
        stage, skip = "r", ("pair-R-K", "pair-R-Q", "read-K", "read-Q")
    else:
        stage, skip = (
            "kq",
            ("cat-K", "sources", "gains-K", "q1-K", "pair-Q-K", "freeze"),
        )
    # post.sh resumes from steps.tsv. Run exactly this arm's catalogue, gains and Q1.
    (p / "steps.tsv").write_text("".join(f"{s}\t0\t0\t0\n" for s in skip))
    try:
        c.run("bash", c.H / "post.sh", "R0s", root, stage)
    finally:
        c.drop_ms(p / f"score-{tag}.ms")
    for key in ("F", "N"):
        rms = c.read(p / f"{key}-{tag}.json")
        c.require(
            rms["pixels"] > 0 and rms["robust"] > 0, f"invalid Q1 {key} for {name}"
        )
        c.receipt(post / f"{key}-{name}.json", **rms)
    gains = post / f"{name}.npz"
    cat = post / f"cat-{name}.json"
    c.copy(p / f"cat-{tag}.json", cat)
    c.copy(p / f"{tag}.npz", gains)
    c.receipt(
        post / f"product-{name}.json",
        prefix=scoring.prefix(arm, run),
        base=c.PRISTINE,
        gains=c.sha(gains),
        catalogue=c.sha(cat),
    )


def copy_product(source, dest, name):
    """Share the mask-independent products only. Q1 is computed in each protocol."""
    for path in (f"product-{name}.json", f"cat-{name}.json", f"{name}.npz"):
        c.copy(source / path, dest / path)


def host_check(records):
    wheel = c.load(c.ROOT / "build.json")["candidate"]["wheel"]
    rows = []
    for i in range(1, 4):
        name = f"rWA-{i}"
        old = c.load(c.G7 / name / "result.json")
        c.require(
            old["name"] == name and old["arm"] == "A" and old["artifact"] == wheel,
            "§11 A identity mismatch",
        )
        new = records[f"A{i}"]
        rows.append(
            {
                "triple": i,
                "section11_node": 1,
                "paper_node": 0,
                "section11_wall_s": old.get("wall_s"),
                "section11_valid": old["valid"],
                "paper_wall_s": new["wall_s"],
                "paper_valid": new["valid"],
            }
        )
    return rows


def readings(post, records, floor, errors):
    """Keep Q claims independent of each other, repeat scatter and the CARACal gates."""
    names = ("A", "U", "Q")
    runs = {arm: [f"{arm}{i}" for i in range(1, 4)] for arm in names}

    def time_row(name):
        r = records[name]
        return {
            "ok": r["valid"],
            "m": {"wall": r["wall_s"], "cpu": r["cpu_s"], "mem": r["peak_gb"]},
        }

    table = tab38.compare({a: list(map(time_row, runs[a])) for a in names}, names)
    # U/A retains its original orientation and paired CARACal rule in paper.summary.
    del table["pairs"]["A/U"]
    for triple in table["triples"]:
        triple.pop("A/U", None)
    results = {}

    def pair(a, b):
        c.quota(2)
        try:
            c.require(a not in errors and b not in errors, "missing Q1 or product")
            row = q38.bounds.read_against(scoring.measure_pair(post, a, b), floor)
            row["status"] = "pass" if row["comparable"] else "fail"
        except SCORE_ERRORS as exc:
            row = {"status": "unavailable", "error": repr(exc)}
        results[f"{a}/{b}"] = row
        return row["status"] == "pass"

    for arm in names:
        for earlier, later in itertools.combinations(runs[arm], 2):
            pair(later, earlier)
        if arm == "Q":
            continue
        passed = [pair(a, q) for a, q in itertools.product(runs[arm], runs["Q"])]
        row = table["pairs"][f"{arm}/Q"]
        row["matched"] = len(passed) == 9 and all(passed)
        row["valid_pairs"] = sum(f"{arm}/Q" in triple for triple in table["triples"])
        if row["valid_pairs"] != 3 or not row["matched"]:
            row["wording"] = "no claim"
    result = {
        "timings": table,
        "pairs": results,
        "errors": errors,
        "bounds": floor,
        "image3_end": {q: records[q]["image3_end"] for q in runs["Q"]},
    }
    c.receipt(post / "summary.json", **result)
    return result
