# SPDX-License-Identifier: MIT
"""major-single-596 (research/major-single-596.md): `single` against the default `dual` major
cycles, both with the fast Högbom loop that is now the default. nash only.

    python3 ms596.py prep              # shared hold: input check, configurations, build check
    python3 ms596.py run NAME          # exclusive hold: S-1 D-1 D-2 S-2 (S-3 D-3 if `third` says so)
    python3 ms596.py done NAME         # exit 0 when NAME has a valid result
    python3 ms596.py third             # exit 0 when a third pair is needed (rule in the note, 5)
    python3 ms596.py post NAME         # shared hold: post.sh R0s r for one run
    python3 ms596.py plant             # shared hold: planted sources in S-1's calibrated data
    python3 ms596.py pairs             # images of S and D against WSClean 3.8, and D against S
    python3 ms596.py l-prep | l-run | l-post   # L band (#430 R3): the missing dual arm
    python3 ms596.py score             # result.json, with the frozen reading

Arm S is #430 R0s's configuration as committed (it sets `-major-iteration-mode single`). Arm D is
the same file without that option, so it runs what an unset option gives. Staging, bounds, posts and
sampling are fast-subminor-depth's and fast-subminor-r3's own functions.
"""

import json
import os
import shutil
import statistics
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
RES = HERE.parent
O = Path("/home/gijs/rang-data/outputs")
T = Path(os.environ.get("MS596_T", O / "20261228-ms596"))
os.environ["FSD_T"] = str(T)  # fsd.py reads it at import
sys.path[:0] = [str(RES / "fast-subminor-depth"), str(RES / "fast-subminor-r3")]
import fsd
import r3rf

V = T / "venv-M596"  # speed.build("M596", COMMIT), made by chain.sh
K_FROM = [O / "20261226-fsd674/K", O / "20261226-r3m/uhf/K", O / "20261223-wsc38/q/K"]
L_FROM = O / "20261226-r3m/l"  # the L-band row whose RF arm is `single` + fast
L_VENV = O / "20261226-r3m/venv-M9a7"
POSITIONS = RES / "caracal-compare-430/R0s/plant-positions.json"
PLANT = RES / "caracal-compare-430/plant.py"
FLUX = RES / "flux-gap-65/flux.py"
S0 = O / "20261214-caracal-compare-S0"
PY, BPY = S0 / "venv/bin/python", S0 / "bdsf-venv/bin/python"
MODE = ["-major-iteration-mode", "single"]
ORDER = ["S-1", "D-1", "D-2", "S-2"]
THIRD = ["S-3", "D-3"]
SPREAD = 0.02  # a third pair when the two S/D wall ratios differ by more than this
jl, dump, log, need = fsd.jl, fsd.dump, fsd.log, fsd.need


def without_mode(args):
    """`image.extra_args` without the mode option; refuses a list that has it not exactly once."""
    at = [i for i in range(len(args) - 1) if args[i : i + 2] == MODE]
    if len(at) != 1 or args.count(MODE[0]) != 1:
        raise SystemExit(f"expected one {' '.join(MODE)} in {args}")
    return args[: at[0]] + args[at[0] + 2 :]


def finals(d):
    (img,) = (d / "selfcal/selfcal").glob("*/final/*-MFS-image.fits")
    return img


def remove(p):
    """Delete one of this harness's own temporary Measurement Sets, only inside T."""
    p = Path(p)
    names = ("run.ms", "run.ms.flagversions", "score-R.ms", "planted.ms")
    assert p.is_absolute() and T in p.parents and p.name in names, p
    if p.exists() and not p.is_symlink():
        shutil.rmtree(p)


# ---- UHF: prep and runs --------------------------------------------------------------------
def prep():
    import yaml

    need(5)
    T.mkdir(parents=True, exist_ok=True)
    if not (T / "K").exists():
        src = next(k for k in K_FROM if (k / "target-flagged.ms/table.dat").exists())
        (T / "K").symlink_to(src)  # read only: each run stages its own copy
    ref = jl(fsd.A14 / "input-check.json")["sha256"]
    got = fsd.fair.tree_sha(T / "K/target-flagged.ms")
    differ = sorted(k for k in set(ref) | set(got) if ref.get(k) != got.get(k))
    dump(T / "input-check.json", {"equal": not differ, "from": str((T / "K").resolve()),
                                  "differ": differ})  # fmt: skip
    if differ:
        sys.exit(4)
    cfg = yaml.safe_load(fsd.fair.CFG.read_text())
    assert not any(
        "fast-subminor" in a or "nmiter" in a for a in cfg["image"]["extra_args"]
    )
    (T / "cfg-S.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False))
    cfg["image"]["extra_args"] = without_mode(cfg["image"]["extra_args"])
    (T / "cfg-D.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False))
    for a in "SD":
        fsd.sh([V / "bin/snel", "config", "check", T / f"cfg-{a}.yaml"])
    b = jl(V / "BUILD")
    want = os.environ["MS596_COMMIT"]
    assert b["commit"].startswith(want), (b["commit"], want)
    # The fast loop must be this build's default, or the arms measure something else.
    text = fsd.out([V / "bin/python", "-m", "snel.gemclean", "-help"])
    assert "default 12 with fast" in text, (
        "the fast Högbom loop is not this build's default"
    )
    for p in (POSITIONS, PLANT, FLUX, PY, BPY, fsd.W38 / "pairs.json"):
        assert Path(p).exists(), p
    dump(T / "build.json", b)
    log("prep ok", b["commit"])


def run(name):
    assert name in ORDER + THIRD, name
    arm, d = name[0], T / name
    if d.exists():
        shutil.move(str(d), str(T / f"{name}.old-{int(time.time())}"))
    need(120)  # one run's copy beside S-1's, which stays until the planted test
    fsd.fair.stage(T / "K/target-flagged.ms", d, "fsd")
    fsd.fair.preread("fsd", d / "run.ms", V)
    m = fsd.fair.MASK["fsd"]
    cmd = ["bash", fsd.CPU / "r-cpu.sh", d, V, T / f"cfg-{arm}.yaml", "16"]
    env = {"SNEL_GEMCLEAN_TRACE": "1", "SNEL_WGRIDDER_TIMING": "1"}
    follow = ["--follow", f"{d}/out/selfcal.log",
              "--follow", f"{d}/selfcal/selfcal/*/*/gemclean.log"]  # fmt: skip
    prov = {"name": name, "binding": m, "env": env, "cmd": [str(c) for c in cmd],
            "build": jl(V / "BUILD")["commit"], "uptime": fsd.out(["uptime"]).strip(),
            "harness": fsd.out(["git", "-C", HERE, "rev-parse", "HEAD"]).strip()}  # fmt: skip
    log("start", name)
    wd = subprocess.Popen(
        ["bash", str(fsd.HERE / "watchdog.sh"), str(d), str(fsd.WATCH_S)]
    )
    rc = subprocess.run([str(x) for x in ["python3", fsd.CPU / "sampler.py", d / "sample", "--pin",
                         "0", *follow, "--", *m, *cmd]], env=dict(os.environ, **env),
                        check=False).returncode  # fmt: skip
    wd.terminate()
    wd.wait()
    dump(d / "provenance.json", {**prov, "rc": rc})
    s = jl(d / "sample/measure.json")
    r = {"name": name, "arm": arm, "rc": rc, "started": s["started"], "wall_s": s["wall_s"],
         "cpu_s": s["cpu_s"], "peak_rss_gb": s["peak_rss_gb"],
         "neighbour_mean": s["neighbour_cores_mean"], "hang": (d / "hang.txt").exists()}  # fmt: skip
    try:
        import attrib

        rows = {x["component"]: x["cpu_s"] for x in attrib.attribute(d)["rows"]}
        r["image_cpu_s"] = round(
            sum(v for k, v in rows.items() if k.startswith("gemclean")), 1
        )
        r["deconvolution_cpu_s"] = rows.get(
            "gemclean: deconvolution (minor+resync)", 0.0
        )
    except Exception as e:  # noqa: BLE001  recorded; the run's own measures stand
        r["attrib_error"] = repr(e)
    if rc == 0:
        r["images"] = fsd.images(d)
        r["fits"] = {str(p.relative_to(d / "selfcal/selfcal")): fsd.sha(p)
                     for p in sorted((d / "selfcal/selfcal").rglob("*.fits"))}  # fmt: skip
        first = T / f"{arm}-1/result.json"
        if name[-1] != "1" and first.exists():
            r["fits_equal_first"] = jl(first).get("fits") == r["fits"]
    r["valid"] = rc == 0 and s["neighbour_cores_mean"] <= fsd.MAX_NEIGHBOUR
    dump(d / "result.json", r)
    log("end", json.dumps({k: v for k, v in r.items() if k not in ("fits", "images")}))
    if name != "S-1" or not r["valid"]:
        remove(d / "run.ms")
        remove(d / "run.ms.flagversions")
    if r.get("fits_equal_first"):
        for p in sorted((d / "selfcal/selfcal").glob("*/*/*.fits")):
            p.unlink()
    if rc:
        sys.exit(f"{name} rc={rc}")
    if not r["valid"]:
        sys.exit(5)


def done(name):
    p = T / name / "result.json"
    return p.exists() and bool(jl(p).get("valid"))


def ratios(key):
    """S over D for every complete pair."""
    out = []
    for k in "123":
        if done(f"S-{k}") and done(f"D-{k}"):
            s, d = (jl(T / f"{a}-{k}/result.json").get(key) for a in "SD")
            if s and d:
                out.append(s / d)
    return out


def third_needed(w):
    return len(w) < 2 or max(w) - min(w) > SPREAD


# ---- UHF: images against WSClean 3.8 ---------------------------------------------------------
def post(name):
    root = T / f"post-{name}"
    if (root / "post/read-Q.json").exists():
        return
    need(40)
    rc = subprocess.run(
        ["bash", str(fsd.HERE / "post-fsd.sh"), str(T), name], check=False
    ).returncode
    remove(root / "post/score-R.ms")
    if rc:
        sys.exit(f"post {name} rc={rc}")


def pairs():
    P = T / "pairs"
    P.mkdir(exist_ok=True)
    for q in fsd.GATED:
        for k in ("F", "N", "cat"):
            shutil.copy2(fsd.W38 / f"post-{q}/post/{k}-Q.json", P / f"{k}-{q}.json")
    for a in ("S-1", "D-1"):
        for k in ("F", "N", "cat"):
            shutil.copy2(T / f"post-{a}/post/{k}-R.json", P / f"{k}-{a}.json")
    fsd.scatter.prefix = lambda a: (
        fsd.W38 / a / "out/img-3-MFS-image.fits" if a.startswith("q") else finals(T / a)
    )
    todo = [(a, q) for a in ("S-1", "D-1") for q in fsd.GATED] + [("D-1", "S-1")]
    res = {f"{a}/{b}": fsd.scatter.pair(P, a, b) for a, b in todo}
    frozen = jl(fsd.scatter.R_POST / "bounds.json")["bounds"]
    assert frozen == jl(fsd.W38 / "pairs.json")["bounds"], frozen
    dump(T / "pairs.json", {"pairs": res, "bounds": frozen, "within_bounds": {
        k: fsd.bounds.read_against(v, frozen) for k, v in res.items()}})  # fmt: skip


# ---- UHF: planted sources --------------------------------------------------------------------
def imaging_args(argv, name, ms, column, single):
    """S-1's own final-image arguments, on another MS, column and mode."""
    a = [str(x) for x in argv]
    if "-apply-diagonal-gains" in a:  # the column already holds the corrected data
        i = a.index("-apply-diagonal-gains")
        del a[i : i + 2]
    a = without_mode(a)
    a[a.index("-name") + 1] = str(name)
    a[a.index("-data-column") + 1] = column
    return [*a[:-1], *(MODE if single else []), str(ms)]


def plant():
    P, src = T / "plant", T / "S-1/run.ms"
    P.mkdir(exist_ok=True)
    copy = P / "planted.ms"
    need(60)
    if not (P / "inject.json").exists():
        remove(copy)
        fsd.sh(
            [
                PY,
                PLANT,
                "inject",
                src,
                copy,
                POSITIONS,
                P / "inject.json",
                "--threads",
                "16",
            ]
        )
    argv = jl(finals(T / "S-1").parent / "image-report.json")["argv"]
    dirty = imaging_args(argv, P / "dirty", copy, "DATA", False)
    for flag, n in (("-auto-mask", 2), ("-auto-threshold", 2)):
        i = dirty.index(flag)
        del dirty[i : i + n]
    dirty[dirty.index("-niter") + 1] = "0"
    jobs = {"dirty": dirty}
    for arm in "SD":
        for tag, ms, col in (("u", src, "CORRECTED_DATA"), ("p", copy, "DATA")):
            jobs[f"{arm}-{tag}"] = imaging_args(
                argv, P / f"{arm}-{tag}", ms, col, arm == "S"
            )
    dump(P / "argv.json", jobs)
    for name, a in jobs.items():
        if (P / f"{name}.ok").exists():
            continue
        with open(P / f"{name}.log", "w") as f:
            fsd.sh([V / "bin/python", "-m", "snel.gemclean", *a], stdout=f, stderr=f)
        (P / f"{name}.ok").touch()
        if (
            name == "dirty"
        ):  # nothing is cleaned when the sources stand at the wrong places
            img = next(
                p
                for p in (P / "dirty-MFS-dirty.fits", P / "dirty-dirty.fits")
                if p.exists()
            )
            fsd.sh([PY, PLANT, "signcheck", img, POSITIONS, P / "signcheck.json"])
    for arm in "SD":
        cat, m = P / f"{arm}-cat.json", P / f"{arm}-measure.json"
        fsd.sh([BPY, FLUX, "bdsf", P / f"{arm}-p", cat])
        fsd.sh(
            [PY, PLANT, "measure", P / f"{arm}-p", P / f"{arm}-u", cat, POSITIONS, m]
        )
        fsd.sh([PY, PLANT, "read", m, P / f"{arm}-read.json"])
    fsd.sh([PY, PLANT, "discriminate", P / "D-measure.json", P / "S-measure.json",
            P / "discriminate.json"])  # fmt: skip
    fsd.sh(
        [
            PY,
            RES / "cubical-oracle/imgdiff.py",
            P / "D-u",
            P / "S-u",
            P / "diff-D-S.json",
        ]
    )
    own = str(finals(T / "S-1")).removesuffix(
        "-MFS-image.fits"
    )  # reported: the rebuilt command
    fsd.sh(
        [PY, RES / "cubical-oracle/imgdiff.py", P / "S-u", own, P / "diff-S-own.json"]
    )
    remove(copy)
    remove(src)
    remove(T / "S-1/run.ms.flagversions")


# ---- L band ------------------------------------------------------------------------------------
def l_setup():
    r3rf.T = T / "l"
    r3rf.ENV = r3rf.T / "env"
    r3rf.PY = r3rf.ENV / "venv-py/bin/python"
    r3rf.BPY = r3rf.ENV / "venv-bdsf/bin/python"
    r3rf.V70 = L_VENV
    r3rf.TARGET = r3rf.T / "R/target.ms"
    r3rf.NAMES = ["D-img"]
    r3rf.write_cfg = l_config
    r3rf.remove = l_remove


def l_remove(p):
    p = Path(p)
    assert T / "l" in p.parents, p
    assert p.name in ("run.ms", "run.ms.flagversions", "score-R.ms"), p
    if p.name == "run.ms":
        r = p.parent / "result.json"
        if r.exists() and jl(r)["rc"] == 0 and (gone := l_missing(p.parent)):
            sys.exit(f"{p} kept: the run's saved results lack {', '.join(gone)}")
    if p.exists() and not p.is_symlink():
        shutil.rmtree(p)


def l_missing(d):
    """What post.sh reads of a finished run and does not find in `d`: the final images, one model
    and residual per channel, the last round's gains, and the summary the cost row reads."""
    final = "selfcal/selfcal/*/final"
    want = {
        **{f"final MFS {k}": f"{final}/*-MFS-{k}.fits" for k in ("image", "model", "residual")},
        **{f"channel {c} {k}": f"{final}/*-{c:04d}-{k}.fits"
           for c in range(3) for k in ("model", "residual")},
        "round 2's gains": "selfcal/selfcal/*/round-2/gains.qc/**/*",
    }  # fmt: skip
    gone = [k for k, g in want.items()
            if not any(f.is_file() and f.stat().st_size for f in d.glob(g))]  # fmt: skip
    r = jl(d / "result.json")
    return gone + [
        k for k in ("wall_s", "cpu_s", "peak_rss_gb", "images") if not r.get(k)
    ]


def l_config(arm, p):
    """The RF arm's own file, with only the mode option removed; the limit of 12 is today's default."""
    import yaml

    assert arm == "D"
    c = yaml.safe_load((L_FROM / "selfcal-RF.yaml").read_text())
    x = without_mode(c["image"]["extra_args"])
    assert "-fast-subminor" in x and "-auto-mask-nmiter" not in x, x
    c["image"]["extra_args"] = [*x, "-auto-mask-nmiter", "12"]
    Path(p).write_text(yaml.safe_dump(c, sort_keys=False))


def l_prep():
    L = r3rf.T
    (L / "R").mkdir(parents=True, exist_ok=True)
    (L / "logs").mkdir(exist_ok=True)
    (L / "arms").mkdir(exist_ok=True)
    for p in ("env", "ref", "post-base", "score-q", "arms/Q38", "arms/RF-img"):
        assert (L_FROM / p).exists(), p
        if not (L / p).is_symlink():
            (L / p).symlink_to(L_FROM / p)
    if not r3rf.TARGET.exists():  # hard links: no space; every arm stages its own copy
        fsd.sh(["cp", "-al", L_FROM / "R/target.ms", r3rf.TARGET])
    assert jl(L_VENV / "BUILD")["commit"].startswith("9a7c0288")
    out = L / "target-fingerprint.json"
    fsd.sh([r3rf.PY, r3rf.HERE / "fingerprint.py", r3rf.TARGET, out])
    if jl(out) != jl(L_FROM / "ref/target-fingerprint-recheck.json"):
        sys.exit(4)
    l_config("D", L / "selfcal-D.yaml")
    fsd.sh([L_VENV / "bin/snel", "config", "check", L / "selfcal-D.yaml"])


def l_post():
    L, s = r3rf.T, r3rf.score_root("D-img")
    env = dict(os.environ, PY=str(r3rf.PY), BPY=str(r3rf.BPY), CASA=str(r3rf.ENV / "sif/casa.sif"),
               FMT=str(r3rf.ENV / "sif/fmt.sif"))  # fmt: skip
    need(260)
    if not (s / "post/read-Q.json").exists():
        rc = subprocess.run(["bash", str(r3rf.H430 / "post.sh"), "R3", str(s), "rq"], env=env,
                            check=False).returncode  # fmt: skip
        l_remove(s / "post/score-R.ms")
        if rc:
            sys.exit(f"l-post rc={rc}")
    p = (
        L / "score-DS/post"
    )  # D against the archived `single` arm, by rfr.sh (names R and Q only)
    p.mkdir(parents=True, exist_ok=True)
    a, b = s / "post", L_FROM / "score-RF-img/post"
    for frm, to in ((a / "F-R.json", "F-R.json"), (b / "F-R.json", "F-Q.json"),
                    (a / "cat-R.json", "cat-R.json"), (b / "cat-R.json", "cat-Q.json"),
                    (L_FROM / "score-q/post/sources.json", "sources.json"),
                    (L / "post-base/bounds.json", "bounds.json")):  # fmt: skip
        shutil.copy2(frm, p / to)
    pre = [
        r3rf.final_prefix(x / "arms" / n) for x, n in ((L, "D-img"), (L_FROM, "RF-img"))
    ]
    fsd.sh(["bash", r3rf.HERE / "rfr.sh", *pre, p], env=env)


# ---- reading --------------------------------------------------------------------------------------
def reading(s_plant, d_plant, disc, s_missed):
    """Section 5's rule. S's reading decides; D's is reported."""
    if not s_plant["recovers"]:
        return "no recommendation: `single` does not recover the planted sources; find the cause"
    if any(s_missed):
        return "no recommendation: `single` misses a bound against WSClean 3.8; find the cause"
    if not disc["discriminates"]:
        return "keep `dual`: the two modes recover the planted flux equally"
    if d_plant["recovers"]:
        return "gain at the faint end only: put to the owner without a recommendation"
    return "recommend `single` for Högbom CLEAN with an automatic mask"


def score():
    names = [n for n in ORDER + THIRD if done(n)]
    runs = {
        n: {k: v for k, v in jl(T / n / "result.json").items() if k != "fits"}
        for n in names
    }
    cost = {}
    for k in ("wall_s", "cpu_s", "image_cpu_s", "deconvolution_cpu_s", "peak_rss_gb"):
        if x := ratios(k):
            cost[k] = {"S_over_D": x, "median": statistics.median(x)}
    stops = {
        n: {i: v["last_cycle_stop"] for i, v in r["images"].items()}
        for n, r in runs.items()
    }
    P, wb = T / "plant", jl(T / "pairs.json")["within_bounds"]
    s, d, disc = (
        jl(P / f) for f in ("S-read.json", "D-read.json", "discriminate.json")
    )
    missed = {a: {q: wb[f"{a}-1/{q}"]["missed"] for q in fsd.GATED} for a in "SD"}
    genuine = all(v == "Threshold" for x in stops.values() for v in x.values())
    res = {
        "build": jl(T / "build.json")["commit"], "runs": runs, "cost": cost,
        "stops_at_threshold": genuine, "missed_against_wsclean38": missed,
        "D_against_S": wb["D-1/S-1"],
        "planted": {"S": jl(P / "S-measure.json"), "D": jl(P / "D-measure.json"),
                    "S_read": s, "D_read": d, "discriminate": disc},
        "same_data_D_against_S": jl(P / "diff-D-S.json"),
        "rebuilt_command_against_S1": jl(P / "diff-S-own.json"),
        "reading": reading(s, d, disc, missed["S"].values())
        if genuine and len(ratios("wall_s")) >= 2
        else "not decided: under two valid pairs, or an image that did not stop at its threshold",
    }  # fmt: skip
    L = T / "l"
    if (L / "score-DS/post/read-Q.json").exists():
        ref = [jl(L_FROM / f"arms/RF-c{k}/result.json") for k in (1, 2, 3)]
        got = jl(L / "arms/D-img/result.json")
        res["l_band"] = {
            "D_against_wsclean38": jl(L / "score-D-img/post/read-Q.json"),
            "S_against_wsclean38": jl(L_FROM / "score-RF-img/post/read-Q.json"),
            "D_against_S": jl(L / "score-DS/post/read-Q.json"),
            "D_run": {
                k: got.get(k) for k in ("wall_s", "cpu_s", "peak_rss_gb", "images")
            },
            "S_runs_20261226": {
                k: [x[k] for x in ref] for k in ("wall_s", "cpu_s", "peak_rss_gb")
            },
        }
    dump(T / "result.json", res)
    log("score", json.dumps({k: res[k] for k in ("cost", "reading")}))


if __name__ == "__main__":
    what, args = sys.argv[1] if len(sys.argv) > 1 else "", sys.argv[2:]
    fns = {"prep": prep, "plant": plant, "pairs": pairs, "score": score, "l-prep": l_prep,
           "l-post": l_post}  # fmt: skip
    l_setup()
    if what in ("run", "post"):
        {"run": run, "post": post}[what](args[0])
    elif what == "done":
        ok = r3rf.done("D-img") if args[0] == "L" else done(args[0])
        sys.exit(0 if ok else 1)
    elif what == "third":
        sys.exit(0 if third_needed(ratios("wall_s")) else 1)
    elif what == "l-run":
        r3rf.run("D-img")
    elif what in fns:
        fns[what]()
    else:
        sys.exit(__doc__)
