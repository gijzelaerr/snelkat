# SPDX-License-Identifier: MIT
"""speed-main-vs-070 amendment 1 (research/speed-main-vs-070.md): main 72c1b796 against v0.7.0.

    python3 rerun72.py preflight            # every file that is read exists; changes nothing
    python3 rerun72.py prep | build         # input copy and check, both wheels
    python3 rerun72.py run NAME | done NAME # smoke-V smoke-M V-r1 M-r1 M-r2 V-r2 V-r3 M-r3
    python3 rerun72.py compare [smoke]      # speed.py's table and image differences
    python3 rerun72.py post NAME            # the Q1, gain and PyBDSF files of one run
    python3 rerun72.py to-score             # V-r1 M-r1, and every round that differs from round 1
    python3 rerun72.py score                # the frozen image bounds, against Q(3.8)
    python3 rerun72.py clean                # this root's copies of the input, once scored

    python3 rerun72.py l-prep | l-fingerprint TAG | l-run ARM | l-done ARM | l-post ARM | l-score

UHF: speed.py runs, fast-subminor-depth's fsd.py scores. L band: fast-subminor-r3's r3rf.py runs
and scores. All three are used as they are, with their run roots and builds replaced; both arms
have the row's configuration as it is, so each version runs at its own defaults.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RES = HERE.parent
O = Path("/home/gijs/rang-data/outputs")
T = O / "20261228-speed"
os.environ["SPEED_T"] = os.environ["FSD_T"] = str(T)  # read by both at import
H430 = RES / "caracal-compare-430"
sys.path[:0] = [str(p) for p in (HERE, RES / "fast-subminor-depth", RES / "fast-subminor-r3",
                                 H430, H430 / "R0s/fair", H430 / "R0s/scatter")]  # fmt: skip
import bounds
import fsd
import r3rf
import scatter
import speed

LABEL = "progress figure on a development commit, not for the paper"
MAIN = "72c1b796"
speed.MAIN_PIN = MAIN
speed.KEEP = ("r1", "r2", "r3")  # a round that differs from round 1 is scored as well
RUNS = ["V-r1", "M-r1", "M-r2", "V-r2", "V-r3", "M-r3"]
Q38 = ["q38-1", "q38-2", "q38-3"]
W38 = fsd.W38
INPUTS = [
    speed.A14 / "K",
    W38 / "K",
    O / "20261226-r667/K",
]  # one is enough: the hash decides
BOUNDS = H430 / "R0s/post/bounds.json"

L = T / "l"
OLD_L = O / "20261224-r3rf"
COPIED = ["env/sif", "env/venv-py", "env/venv-bdsf", "ref", "post-base", "arms/Q38", "score-q/post"]  # fmt: skip
r3rf.T = L
r3rf.ENV = L / "env"
r3rf.PY = L / "env/venv-py/bin/python"
r3rf.BPY = L / "env/venv-bdsf/bin/python"
r3rf.TARGET = L / "R/target.ms"
r3rf.IMG, r3rf.COST, r3rf.NAMES = [], [], ["V", "M"]
r3rf.write_cfg = lambda arm, p: Path(p).write_text(r3rf.CFG.read_text())


def final_image(name):
    if name in Q38:
        return W38 / name / "out/img-3-MFS-image.fits"
    return next((T / name / "selfcal/selfcal").glob("*/final/*-MFS-image.fits"))


scatter.prefix = final_image


# ---- before anything runs -----------------------------------------------------------
def needed():
    """What the scoring and the L band read, outside this root."""
    planes = [f"-MFS-{k}.fits" for k in ("image", "residual", "model")]
    want = [
        speed.A14 / "input-check.json",
        speed.fair.SMOKE,
        speed.CFG,
        Path(speed.fair.PY),
    ]
    for q in Q38:
        want += [W38 / q / f"out/img-3{p}" for p in planes]
        want += [W38 / q / "out/image-3.log"]
        want += [W38 / f"post-{q}/post/{k}-Q.json" for k in ("F", "N", "cat")]
    want += [W38 / "q37-1", W38 / "K/output"]  # links in post.sh's layout
    want += [scatter.OLD / f for f in ("cat-K.json", "sources.json", "K.npz")]
    want += [scatter.R_POST / f for f in ("Q.npz", "bounds.json")]
    want += [O / "20261214-caracal-compare-S0/bdsf-venv/bin/python"]
    want += [OLD_L / p for p in ("R/target.ms/table.dat", *COPIED)]
    want += [
        OLD_L / "ref/target-fingerprint-recheck.json",
        OLD_L / "post-base/bounds.json",
    ]
    want += [OLD_L / f"arms/Q38/Q/out/img-3{p}" for p in planes]
    want += [OLD_L / "arms/Q38/Q/out/image-3.log"]
    want += [OLD_L / f"score-q/post/{f}" for f in ("F-Q.json", "cat-Q.json", "sources.json", "Q.npz", "bounds.json")]  # fmt: skip
    return want


def source():
    return next(
        (d for d in INPUTS if (d / "target-flagged.ms/table.dat").exists()), None
    )


def preflight():
    lost = [str(p) for p in needed() if not p.exists()]
    if source() is None:
        lost.append("the R0s input: " + " or ".join(map(str, INPUTS)))
    wrong = [str(p) for p in (BOUNDS, scatter.R_POST / "bounds.json", OLD_L / "post-base/bounds.json",
                       OLD_L / "score-q/post/bounds.json")
             if p.exists() and limits(p) != limits(BOUNDS)]  # fmt: skip
    if r3rf.sha(BOUNDS) != r3rf.BOUNDS_SHA:
        wrong.append(f"{BOUNDS} is not {r3rf.BOUNDS_SHA[:8]}")
    print(
        json.dumps(
            {"checked": len(needed()) + 1, "missing": lost, "wrong": wrong}, indent=1
        )
    )
    sys.exit(1 if lost or wrong else 0)


def limits(p):
    return json.loads(Path(p).read_text())["bounds"]


def prep():
    (T / "K").mkdir(parents=True, exist_ok=True)
    if not (T / "K/copied").exists():
        speed.need(60)
        speed.sh(["cp", "-a", source() / "target-flagged.ms", speed.PRISTINE])
        (T / "K/copied").touch()
    if not (T / "K/output").is_symlink():  # post.sh lists K's images (layout only)
        (T / "K/output").symlink_to(W38 / "K/output")
    speed.prep()  # the tree hash of the copy, the smoke input, and the v0.7.0 wheel


# ---- UHF: image bounds --------------------------------------------------------------
def result(name):
    p = T / name / "result.json"
    return json.loads(p.read_text()) if p.exists() else None


def fits_of(res):
    return {k: v for k, v in res["hashes"].items() if k.endswith(".fits")}


def to_score():
    names = []
    for arm in "VM":
        first = result(f"{arm}-r1")
        for k in (1, 2, 3):
            res = result(f"{arm}-r{k}")
            if (
                res
                and res["rc"] == 0
                and (k == 1 or not first or fits_of(res) != fits_of(first))
            ):
                names.append(f"{arm}-r{k}")
    return names


def t2(P, name, q):
    """fast-subminor-r3's six T2 bounds, on the final image."""
    final = fsd.images(T / name)["final"]
    diff = json.loads((P / f"diff-{name}-{q}.json").read_text())
    return r3rf.t2(final, r3rf.wsc_final(W38 / q), diff)


def score():
    P = T / "pairs"
    P.mkdir(exist_ok=True)
    names = to_score()
    for a in (*names, *Q38):
        where, tag = (W38, "Q") if a in Q38 else (T, "R")
        for k in ("F", "N", "cat"):
            shutil.copyfile(
                where / f"post-{a}/post/{k}-{tag}.json", P / f"{k}-{a}.json"
            )
    frozen = limits(BOUNDS)
    read = {}
    for a in names:
        for q in Q38:
            five = bounds.read_against(scatter.pair(P, a, q), frozen, "Q")
            six = t2(P, a, q)
            read[f"{a}-{q}"] = {"bounds_430": five, "t2": six,
                                "all": five["comparable"] and six["all"]}  # fmt: skip
    ours = None
    if {"V-r1", "M-r1"} <= set(names):
        ours = bounds.read_against(scatter.pair(P, "M-r1", "V-r1"), frozen)
    done = [n for n in RUNS if speed.done(n)]
    met = {arm: bool(own := [v["all"] for k, v in read.items() if k[0] == arm]) and all(own)
           for arm in "VM"}  # fmt: skip
    r = {"label": LABEL, "scored": names, "against_Q38": read, "M_against_V_reported": ours,
         "images": {n: fsd.images(T / n) for n in done}, "valid_runs": done, "bounds_met": met,
         "speed_figure_counts": met["M"] and done == RUNS}  # fmt: skip
    speed.dump(T / "score.json", r)
    print(
        json.dumps(
            {k: r[k] for k in ("label", "scored", "bounds_met", "speed_figure_counts")}
        )
    )
    for k, v in read.items():
        failed = [c for c, ok in v["t2"]["checks"].items() if not ok]
        print(k, {m: x["value"] for m, x in v["bounds_430"]["measures"].items()},
              "missed", v["bounds_430"]["missed"], failed)  # fmt: skip


def clean():
    """This root's own copies of the input, after the scores are saved. Nothing else."""
    if not (T / "score.json").exists() or not (T / "compare.json").exists():
        sys.exit("nothing removed: score.json and compare.json are not both there")
    mine = [T / "K/target-flagged.ms", T / "K/smoke.ms"]
    mine += [d / "run.ms" for d in T.glob("*.failed-*")]
    for p in mine:
        if p.is_symlink() or T not in p.resolve().parents:
            sys.exit(f"{p} is not in this root")
        if p.exists():
            shutil.rmtree(p)
            speed.log("removed", p)


# ---- L band: one pair ---------------------------------------------------------------
def venv(arm):
    v = T / f"venv-{arm}"
    commit = json.loads((v / "BUILD").read_text())["commit"]
    assert commit.startswith({"V": speed.V070, "M": MAIN}[arm]), commit
    return v


def l_prep():
    r3rf.need(275)
    (L / "logs").mkdir(parents=True, exist_ok=True)
    (L / "R").mkdir(exist_ok=True)
    if not r3rf.TARGET.exists():  # hard links, no space; every arm makes its own copy
        r3rf.sh(["cp", "-al", OLD_L / "R/target.ms", r3rf.TARGET])
    for p in COPIED:
        if not (L / p).exists():
            (L / p).parent.mkdir(parents=True, exist_ok=True)
            r3rf.sh(["cp", "-a", OLD_L / p, L / p])
    for v in ("venv-py", "venv-bdsf"):
        r3rf.fix_shebangs(L / "env" / v)
    assert limits(L / "post-base/bounds.json") == limits(BOUNDS)
    for arm in "VM":
        p = L / f"selfcal-{arm}.yaml"
        r3rf.write_cfg(arm, p)
        r3rf.sh([venv(arm) / "bin/snel", "config", "check", p])


def l_fingerprint(tag):
    ref = json.loads((L / "ref/target-fingerprint-recheck.json").read_text())
    out = L / f"ref/target-fingerprint-{tag}.json"
    r3rf.sh([r3rf.PY, r3rf.HERE / "fingerprint.py", r3rf.TARGET, out])
    equal = json.loads(out.read_text()) == ref
    r3rf.log("fingerprint", tag, "equal" if equal else "DIFFERS")
    sys.exit(0 if equal else 4)


def l_run(arm):
    r3rf.V70 = venv(arm)
    r3rf.run(arm)


def l_post(arm):
    """r3rf.post, whose names are its own arms'."""
    s = r3rf.score_root(arm)
    if (s / "post/read-Q.json").exists():
        return
    r3rf.need(260)
    env = dict(os.environ, PY=str(r3rf.PY), BPY=str(r3rf.BPY),
               CASA=str(L / "env/sif/casa.sif"), FMT=str(L / "env/sif/fmt.sif"))  # fmt: skip
    rc = subprocess.run(["bash", H430 / "post.sh", "R3", s, "rq"], env=env, check=False).returncode  # fmt: skip
    r3rf.remove(s / "post/score-R.ms")
    if rc:
        sys.exit(f"post {arm} rc={rc}")


def l_score():
    q = r3rf.wsc_final(L / "arms/Q38/Q")
    r = {"label": LABEL, "pairs": "a single pair: no spread, and no median"}
    for arm in "VM":
        d, post = L / "arms" / arm, L / f"score-{arm}/post"
        res = json.loads((d / "result.json").read_text())
        images = fsd.images(d)
        five = json.loads((post / "read-Q.json").read_text())
        six = r3rf.t2(
            images["final"], q, json.loads((post / "diff-R-Q.json").read_text())
        )
        r[arm] = {"commit": json.loads((venv(arm) / "BUILD").read_text())["commit"],
                  "cost": {k: res.get(k) for k in ("wall_s", "cpu_s", "image_cpu_s", "deconvolution_cpu_s",
                           "peak_rss_gb", "neighbour_mean", "valid")},
                  "images": images, "bounds_430": five, "t2": six,
                  "bounds_met": five["comparable"] and six["all"]}  # fmt: skip
    r["M_over_V"] = {k: r["M"]["cost"][k] / r["V"]["cost"][k]
                     for k in ("wall_s", "cpu_s", "image_cpu_s", "deconvolution_cpu_s", "peak_rss_gb")
                     if r["M"]["cost"][k] and r["V"]["cost"][k]}  # fmt: skip
    r["speed_figure_counts"] = r["M"]["bounds_met"] and all(
        r[a]["cost"]["valid"] for a in "VM"
    )
    r3rf.dump(L / "score.json", r)
    print(
        json.dumps(
            {k: r[k] for k in ("label", "pairs", "M_over_V", "speed_figure_counts")}
        )
    )
    print(
        json.dumps(
            {a: [r[a]["bounds_430"]["missed"], r[a]["t2"]["checks"]] for a in "VM"}
        )
    )


def main(what, *args):
    if what == "done":
        sys.exit(0 if speed.done(args[0]) else 1)
    if what == "l-done":
        sys.exit(0 if r3rf.done(args[0]) else 1)
    if what == "to-score":
        print(" ".join(to_score()))
        return
    {"preflight": preflight, "prep": prep, "build": lambda: speed.build("M", MAIN),
     "run": speed.run, "compare": lambda *a: speed.compare("smoke" in a), "post": fsd.post,
     "score": score, "clean": clean, "l-prep": l_prep, "l-fingerprint": l_fingerprint,
     "l-run": l_run, "l-post": l_post, "l-score": l_score}[what](*args)  # fmt: skip


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(*sys.argv[1:])
