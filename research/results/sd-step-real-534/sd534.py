# SPDX-License-Identifier: MIT
"""sd-step-real-534 (research/sd-step-real-534.md): the least-squares Sd step from phase starts
against the default Sd step on #430's R0s. nash only.

    python3 sd534.py prep         # shared hold: input check, the six configurations, build check
    python3 sd534.py run NAME     # D-1 B-1 B-2 D-2 (D-3 B-3): exclusive hold, timed;
                                  # L-1 D8-1 B8-1 L8-1: shared hold, not timed
    python3 sd534.py done NAME    # exit 0 when NAME has a valid result
                                  # 10: it has none; 6: it has one of another build or setting
    python3 sd534.py third        # exit 0 when a third timed pair is needed (the note, section 4),
                                  # 10 when not
    python3 sd534.py scored       # the runs that need their own scores, one per line
    python3 sd534.py gains        # shared hold: their gains, and the one mask they share
    python3 sd534.py post NAME    # shared hold: catalogue and held-out residual of one run
    python3 sd534.py pairs        # shared hold: B and L against D, per schedule and repeat
    python3 sd534.py score        # result.json, with the frozen reading

A repeat with the bytes of an earlier run of its arm shares that run's scores; any other is scored
itself. Every result names the build, settings and runs it was made from, and one that does not
match stops the script (exit 6): nothing is reused, moved or deleted.
Staging, sampling and scorers are #430's and fast-subminor-depth's own functions.
"""

import hashlib
import json
import math
import os
import shutil
import statistics
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
RES = HERE.parent
O = Path("/home/gijs/rang-data/outputs")
T = Path(os.environ.get("SD534_T", O / "20261228-sd534"))
os.environ["FSD_T"] = str(T)  # fsd.py reads it at import
sys.path[:0] = [str(RES / "fast-subminor-depth")]
import fsd

V = T / "venv-SD534"  # speed.build("SD534", COMMIT), made by chain.sh
K_FROM = [O / "20261226-fsd674/K", O / "20261226-r3m/uhf/K", O / "20261223-wsc38/q/K"]
OLD = O / "20261216-caracal-compare-R0s/runs"
Q_NPZ = O / "20261221-fair-430/post-W/post/Q.npz"
S0 = O / "20261214-caracal-compare-S0"
PY, BPY = S0 / "venv/bin/python", S0 / "bdsf-venv/bin/python"
SCORE = RES / "selfcal-caracal-65/score.py"
PREP65 = RES / "selfcal-caracal-65/prep.py"
STEP = {
    "D": {},
    "B": {"start": "phase", "solver_step": "least_squares"},
    "L": {"solver_step": "least_squares"},
}
ARMS = {a + s: (a, n) for s, n in (("", 120), ("8", 8)) for a in STEP}
TIMED = ["D-1", "B-1", "B-2", "D-2", "D-3", "B-3"]
UNTIMED = ["L-1", "D8-1", "B8-1", "L8-1"]
SPREAD = 0.02
ROUNDS = (1, 2)
THREADS = "16"
REFUSED, NO = 6, 10  # exit codes
# What a run executes besides the wheel.
RUNNER = [fsd.CPU / "r-cpu.sh", fsd.CPU / "sampler.py", fsd.H430 / "heldout.py",
          fsd.H430 / "R0s/fair/fair.py"]  # fmt: skip
jl, dump, log, need = fsd.jl, fsd.dump, fsd.log, fsd.need
# An untimed run may share the machine, so it is not bound to node 1's cores.
fsd.fair.MASK["loose"] = ["env"]


def remove(p):
    """Delete one of this harness's own temporary Measurement Sets, only inside T."""
    p = Path(p)
    names = ("run.ms", "run.ms.flagversions", "score-R.ms")
    assert p.is_absolute() and T in p.parents and p.name in names, p
    if p.exists() and not p.is_symlink():
        shutil.rmtree(p)


def refuse(what):
    print(f"REFUSED: {what}", file=sys.stderr, flush=True)
    sys.exit(REFUSED)


def arm_of(name):
    return name.split("-")[0]


def mask_of(name):
    return "fsd" if name in TIMED else "loose"


def digest(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True).encode()).hexdigest()


def identity(name):
    """What a run's numbers belong to: the build, the input and everything that was set."""
    build, want = jl(V / "BUILD"), os.environ.get("SD534_COMMIT", "")
    if not build["commit"].startswith(want):
        refuse(f"the build is {build['commit']}, not {want}")
    return {
        **{k: build[k] for k in ("commit", "wheel_sha256", "so_sha256")},
        "input": jl(T / "input-check.json")["digest"],
        "config_sha256": fsd.sha(T / f"cfg-{arm_of(name)}.yaml"),
        "runner": {p.name: fsd.sha(p) for p in RUNNER},
        "threads": THREADS, "binding": fsd.fair.MASK[mask_of(name)],
    }  # fmt: skip


def claim(d, made_from):
    """Take directory D for products made from MADE_FROM. One with anything else in it is refused."""
    f = d / "made-from.json"
    if f.exists():
        old = jl(f)
        if old != made_from:
            keys = [k for k in made_from.keys() | old.keys() if made_from.get(k) != old.get(k)]  # fmt: skip
            refuse(f"{d} was made from other {', '.join(sorted(keys))}")
    elif d.is_symlink() or d.exists() and any(d.iterdir()):
        refuse(f"{d} exists and does not say what it was made from")
    else:
        d.mkdir(parents=True, exist_ok=True)
        dump(f, made_from)


def config(base, arm):
    """#430's R0s configuration with ARM's Sd settings and solution interval."""
    step, solint = ARMS[arm]
    c = json.loads(json.dumps(base))
    terms = c["selfcal"]["terms"]
    if terms != [{"type": "Sd", "solint": 120}] * 2:
        raise SystemExit(f"unexpected selfcal terms {terms}")
    c["selfcal"]["terms"] = [
        {"type": "Sd", "solint": solint, **STEP[step]} for _ in terms
    ]
    return c


def keep(p, text):
    """Write P once. A file that is there already has to be exactly what would be written."""
    if p.is_symlink() or p.exists():
        if p.is_symlink() or not p.is_file() or p.read_bytes() != text.encode():
            refuse(f"{p} is not what prep writes for this build; it is left as it is")
        return
    p.write_bytes(text.encode())


def prep():
    import yaml

    need(5)
    T.mkdir(parents=True, exist_ok=True)
    b = jl(V / "BUILD")
    want = os.environ["SD534_COMMIT"]
    assert b["commit"].startswith(want), (b["commit"], want)
    as_json = lambda d: json.dumps(d, indent=1, sort_keys=True) + "\n"
    keep(T / "build.json", as_json(b))
    base = yaml.safe_load(fsd.fair.CFG.read_text())
    for arm in ARMS:
        p = T / f"cfg-{arm}.yaml"
        keep(p, yaml.safe_dump(config(base, arm), sort_keys=False))
        fsd.sh([V / "bin/snel", "config", "check", p])
    if not (T / "K").exists():
        src = next(k for k in K_FROM if (k / "target-flagged.ms/table.dat").exists())
        (T / "K").symlink_to(src)  # read only: each run stages its own copy
    ref = jl(fsd.A14 / "input-check.json")["sha256"]
    got = fsd.fair.tree_sha(T / "K/target-flagged.ms")
    differ = sorted(k for k in set(ref) | set(got) if ref.get(k) != got.get(k))
    if differ:
        log("the input is not #430's; these files differ:", json.dumps(differ))
        sys.exit(4)
    keep(T / "input-check.json", as_json(
        {"equal": True, "from": str((T / "K").resolve()), "digest": digest(got)}))  # fmt: skip
    for p in (PY, BPY, SCORE, OLD / "post/K.npz", OLD / "post/cat-K.json", OLD / "post/sources.json",
              Q_NPZ, fsd.W38 / "q37-1", T / "K/output/continuum", fsd.scatter.R_POST / "bounds.json"):  # fmt: skip
        assert Path(p).exists(), p
    log("prep ok", b["commit"])


def solves(summary):
    """Per round, what the Sd solve reports."""
    out = []
    for r in summary["fields"][0]["rounds"]:
        s = r["solve"]
        out.append({k: s[k] for k in ("iterations", "converged_fraction", "flagged_fraction",
                                      "time_bins", "wall_seconds")}
                   | {k: r["term"].get(k) for k in ("solint", "solver_step", "start")})  # fmt: skip
    return out


def products(d):
    """The hashes of what a run in D is scored on: its images, and each round's gains."""
    s = d / "selfcal/selfcal"
    sha = lambda ps: {str(p.relative_to(s)): fsd.sha(p) for p in sorted(ps)}
    gains = [
        p for g in s.glob("*/round-*/gains.qc") for p in g.rglob("*") if p.is_file()
    ]
    return {"fits": sha(s.rglob("*.fits")),
            "gains": sha([*gains, *s.glob("*/round-*/gains.qc.delays.npz")])}  # fmt: skip


def same_as(name, made):
    """The earlier valid run of NAME's arm that keeps the same images and gains, if any."""
    for n in TIMED + UNTIMED:
        if n != name and arm_of(n) == arm_of(name) and done(n):
            r = jl(T / n / "result.json")
            if "same_as" not in r and all(r[k] == made[k] for k in ("fits", "gains")):
                return n
    return None


def run(name):
    timed = name in TIMED
    assert timed or name in UNTIMED, name
    arm, d = arm_of(name), T / name
    if done(name):
        return
    me = identity(name)
    if d.exists():
        shutil.move(str(d), str(T / f"{name}.old-{int(time.time())}"))
    need(60)
    mask = mask_of(name)
    fsd.fair.stage(T / "K/target-flagged.ms", d, mask)
    fsd.fair.preread(mask, d / "run.ms", V)
    m = fsd.fair.MASK[mask]
    cmd = ["bash", fsd.CPU / "r-cpu.sh", d, V, T / f"cfg-{arm}.yaml", THREADS]
    follow = ["--follow", f"{d}/out/selfcal.log",
              "--follow", f"{d}/selfcal/selfcal/*/*/gemclean.log"]  # fmt: skip
    prov = {"name": name, "timed": timed, "binding": m, "cmd": [str(c) for c in cmd],
            "identity": me, "uptime": fsd.out(["uptime"]).strip(),
            "harness": fsd.out(["git", "-C", HERE, "rev-parse", "HEAD"]).strip()}  # fmt: skip
    log("start", name)
    wd = subprocess.Popen(
        ["bash", str(fsd.HERE / "watchdog.sh"), str(d), str(fsd.WATCH_S)]
    )
    rc = subprocess.run([str(x) for x in ["python3", fsd.CPU / "sampler.py", d / "sample", "--pin",
                         "0", *follow, "--", *m, *cmd]], check=False).returncode  # fmt: skip
    wd.terminate()
    wd.wait()
    dump(d / "provenance.json", {**prov, "rc": rc})
    s = jl(d / "sample/measure.json")
    r = {"name": name, "arm": arm, "timed": timed, "rc": rc, "identity": me, "started": s["started"],
         "wall_s": s["wall_s"], "cpu_s": s["cpu_s"], "peak_rss_gb": s["peak_rss_gb"],
         "neighbour_mean": s["neighbour_cores_mean"], "hang": (d / "hang.txt").exists()}  # fmt: skip
    if rc == 0:
        r["solves"] = solves(jl(d / "selfcal/selfcal/summary.json"))
        r["solve_wall_s"] = sum(x["wall_seconds"] for x in r["solves"])
        r |= products(d)
        if first := same_as(name, r):
            r["same_as"] = first
    quiet = s["neighbour_cores_mean"]
    r["valid"] = rc == 0 and (
        not timed or quiet is not None and quiet <= fsd.MAX_NEIGHBOUR
    )
    dump(d / "result.json", r)
    log("end", json.dumps({k: v for k, v in r.items() if k not in ("fits", "gains")}))
    remove(d / "run.ms")
    remove(d / "run.ms.flagversions")
    if r["valid"] and "same_as" in r:
        for p in sorted((d / "selfcal/selfcal").glob("*/*/*.fits")):
            p.unlink()
    if rc:
        sys.exit(f"{name} rc={rc}")
    if not r["valid"]:
        sys.exit(5)


def done(name):
    """Whether NAME has a valid result; one that is not this build's with these settings stops all."""
    p = T / name / "result.json"
    if not p.exists():
        return False
    r = jl(p)
    if not r.get("valid"):
        return False
    old, new = r.get("identity", {}), identity(name)
    if old != new:
        keys = sorted(k for k in old.keys() | new.keys() if old.get(k) != new.get(k))
        refuse(f"{p} differs in {', '.join(keys)}")
    return True


def ratios(key):
    """B over D for every complete timed pair; nan where a run has no such number."""
    out = []
    for k in "123":
        if done(f"B-{k}") and done(f"D-{k}"):
            b, d = (jl(T / f"{a}-{k}/result.json").get(key) for a in "BD")
            out.append(b / d if b and d else math.nan)
    return out


def finite(xs):
    return all(isinstance(x, (int, float)) and math.isfinite(x) for x in xs)


def third_needed(w):
    return len(w) < 2 or not finite(w) or max(w) - min(w) > SPREAD


def needed():
    """The runs that the reading rests on. Stops when one is missing."""
    names = TIMED[: 6 if third_needed(ratios("wall_s")) else 4] + UNTIMED
    missing = [n for n in names if not done(n)]
    if missing:
        sys.exit(f"no valid run: {', '.join(missing)}")
    return names


def source(name):
    """The run whose scores hold for NAME: itself, or the earlier one with the same bytes."""
    return jl(T / name / "result.json").get("same_as", name)


def scored(names):
    return list(dict.fromkeys(map(source, names)))


def compared(names):
    """The pairs of runs, B and L against D, repeat by repeat."""
    return [(n, "D" + n[1:]) for n in names if n[0] in "BL" and "D" + n[1:] in names]


def made_from(names):
    return {
        "commit": jl(V / "BUILD")["commit"],
        "runs": {n: fsd.sha(T / n / "result.json") for n in names},
    }


# ---- gains and the common mask ----------------------------------------------------------------
def joint(files, out):
    """One gains file whose validity is every file's at once, on bins of one integration
    (score.py `mask` reads it; it holds no gains)."""
    first = np.load(files[0])
    n = len(first["bins"])
    bins = [np.load(f)["bins"] for f in files]
    if any(len(b) != n for b in bins):
        raise SystemExit("the arms' gains are not on the same rows")
    _, at, inv = np.unique(
        np.stack(bins, 1), axis=0, return_index=True, return_inverse=True
    )
    valid = None
    for f, b in zip(files, bins):
        v = np.load(f)["valid"][b[at]]
        valid = v if valid is None else valid & v
    np.savez(out, gains=np.ones((1, valid.shape[1], 1, 1), complex), valid=valid,
             bins=inv.reshape(-1), freq=first["freq"])  # fmt: skip


def store(name, k):
    (p,) = (T / f"{name}/selfcal/selfcal").glob(f"*/round-{k}/gains.qc")
    return p


def gains():
    names, G = needed(), T / "gains"
    claim(G, made_from(names))
    if (G / "moves.json").exists():  # written last
        return
    runs = scored(names)
    for n in runs:
        for k in ROUNDS:
            with open(G / f"{n}-{k}.log", "w") as f:
                fsd.sh([PY, SCORE, "gains", "R", store(n, k), ARMS[arm_of(n)][1],
                        T / "K/target-flagged.ms", G / f"{n}-{k}.npz"], stdout=f)  # fmt: skip
    joint([OLD / "post/K.npz", Q_NPZ, *(G / f"{n}-2.npz" for n in runs)], G / "joint.npz")  # fmt: skip
    z = np.load(G / "joint.npz")
    chan = np.isin(np.arange(z["valid"].shape[1]) % 8, (4, 5))
    dump(G / "joint.json", {"valid_fraction": float(z["valid"][:, chan].mean())})
    dump(G / "moves.json", {f"{a}/{b}": {k: moves(source(a), source(b), k) for k in ROUNDS}
                            for a, b in compared(names)})  # fmt: skip


def moved(da, db, oa, ob, ok, freq):
    """How far one arm's solutions stand from another's: delays (interval, antenna, hand) in ns,
    offsets in rad at the middle of the band, over the solutions valid in both."""
    dd = (da - db)[ok]
    dp = np.angle(np.exp(1j * (oa - ob)))[ok]
    limit = 0.7 / float(np.ptp(freq)) * 1e9
    q = lambda x: (
        [float(v) for v in np.percentile(np.abs(x), (50, 95, 100))] if x.size else None
    )
    return {"solutions": int(ok.sum()), "not_finite": int((~np.isfinite(dd + dp)).sum()), "delay_ns_50_95_max": q(dd),
            "phase_deg_50_95_max": q(np.degrees(dp)), "jump_limit_ns": limit,
            "jumps": int((np.abs(dd) > limit).sum())}  # fmt: skip


def moves(a, b, k):
    """`moved` for round K of the runs A and B."""
    z = [np.load(str(store(x, k)) + ".delays.npz") for x in (a, b)]
    g = [np.load(T / f"gains/{x}-{k}.npz") for x in (a, b)]
    d = [np.squeeze(x["delays_ns"]) for x in z]
    o = [np.squeeze(x["offsets_rad"]) for x in z]
    ok = np.logical_and(*(x["valid"].any(1) for x in g))[..., None]  # any channel valid
    return moved(*d, *o, np.broadcast_to(ok, d[0].shape), g[0]["freq"])


# ---- posts and pairs ----------------------------------------------------------------------------
def drop_score_ms(P, made):
    """Delete the score MS in P. The proof that `make_score_ms` made it is a file inside it, so it
    goes with the MS and never speaks for another one; without it nothing is deleted."""
    sm = P / "score-R.ms"
    if sm.exists() or sm.is_symlink():
        note = sm / "made-from.json"
        if sm.is_symlink() or not note.exists() or jl(note) != made:
            refuse(
                f"{sm} exists and is not known to be this harness's; look at it first"
            )
        remove(sm)


def make_score_ms(P, made):
    """The score MS that post.sh's q1 step would make, marked as this harness's. post.sh uses one
    that it finds. A marked one left by an interrupted post is made again."""
    drop_score_ms(P, made)
    done_steps = [x.split("\t") for x in (P / "steps.tsv").read_text().splitlines()]
    if not any(x[0] == "q1-R" and x[-1] == "0" for x in done_steps):
        sm = P / "score-R.ms"
        fsd.sh([PY, PREP65, "score", T / "K/target-flagged.ms", sm])
        dump(sm / "made-from.json", made)


def post(name):
    """#430's post.sh, stage r, with this note's gains and its one mask already in place."""
    names = needed()
    assert name in scored(names), name
    claim(T / "gains", made_from(names))
    root = T / f"post-{name}"
    P = root / "post"
    made = {**made_from([name]), "mask": fsd.sha(T / "gains/joint.npz"),
            "gains": fsd.sha(T / f"gains/{name}-2.npz")}  # fmt: skip
    claim(root, made)
    if (root / "finished").exists():
        return
    need(40)
    if not (P / "steps.tsv").exists():
        P.mkdir(exist_ok=True)
        links = {root / "K": T / "K", root / "R": T / name, root / "Q": fsd.W38 / "q37-1",
                 P / "K.npz": T / "gains/joint.npz", P / "Q.npz": T / "gains/joint.npz",
                 P / "R.npz": T / f"gains/{name}-2.npz"}  # post.sh masks with K and Q  # fmt: skip
        for at, to in links.items():
            if not at.is_symlink():
                at.symlink_to(to)
        for f in ("cat-K.json", "sources.json"):
            shutil.copy2(OLD / "post" / f, P / f)
        skip = ("gains-R", "pair-R-K", "pair-R-Q", "read-K", "read-Q")
        (P / "steps.tsv").write_text("".join(f"{s}\t0\t0\t0\n" for s in skip))
    make_score_ms(P, made)
    env = dict(os.environ, PY=str(PY), BPY=str(BPY))
    rc = subprocess.run(["bash", str(RES / "caracal-compare-430/post.sh"), "R0s", str(root), "r"],
                        env=env, check=False).returncode  # fmt: skip
    drop_score_ms(P, made)
    if rc:
        sys.exit(f"post {name} rc={rc}")
    (root / "finished").touch()


def final_image(name):
    return next((T / f"{name}/selfcal/selfcal").glob("*/final/*-MFS-image.fits"))


def pairs_from(names):
    files = {f"{k}-{n}": T / f"post-{n}/post/{k}-R.json"
             for n in scored(names) for k in ("F", "N", "cat")}  # fmt: skip
    return files, {**made_from(names), "posts": {k: fsd.sha(p) for k, p in files.items()}}  # fmt: skip


def pairs():
    names, P = needed(), T / "pairs"
    files, made = pairs_from(names)
    claim(P, made)
    for k, p in files.items():
        shutil.copy2(p, P / f"{k}.json")
    fsd.scatter.prefix = final_image
    got = {}
    for a, b in compared(names):
        a, b = source(a), source(b)
        got[f"{a}/{b}"] = got.get(f"{a}/{b}") or fsd.scatter.pair(P, a, b)
    dump(P / "pairs.json", {
        "pairs": {f"{a}/{b}": got[f"{source(a)}/{source(b)}"] for a, b in compared(names)},
        "held_out": {n: {k: jl(P / f"{k}-{source(n)}.json").get("robust") for k in "FN"}
                     for n in names},
    })  # fmt: skip


# ---- reading ---------------------------------------------------------------------------------------
SCORES = ("q1_f", "q2", "flux_m1", "flux_bdsf")


def unsafe(pair, arm_solves, d_solves, moves_):
    """Section 6's safety points that one pair of runs misses; None when a number that they need is
    missing or not finite."""
    fractions = ("flagged_fraction", "converged_fraction")
    used = [pair.get(k) for k in SCORES]
    used += [s.get(k) for s in (*arm_solves, *d_solves) for k in fractions]
    used += [m.get("jumps") for m in moves_]
    if (
        not finite(used)
        or any(len(x) != len(ROUNDS) for x in (arm_solves, d_solves, moves_))
        or any(m.get("not_finite") != 0 or not m.get("solutions") for m in moves_)
    ):
        return None
    bad = []
    if pair["q1_f"] > 1.001:
        bad.append("held-out residual")
    if pair["q2"] > 1.015:
        bad.append("image rms")
    bad += [k for k in ("flux_m1", "flux_bdsf") if abs(pair[k] - 1) > 0.002]
    for k, (a, d) in enumerate(zip(arm_solves, d_solves, strict=True), 1):
        if a["flagged_fraction"] > d["flagged_fraction"] + 0.002:
            bad.append(f"flags, round {k}")
        if a["converged_fraction"] < min(d["converged_fraction"], 0.99):
            bad.append(f"convergence, round {k}")
    if any(m["jumps"] for m in moves_) and pair["q1_f"] > 0.999:
        bad.append("delay jump")
    return bad


def informative(held):
    """Whether the gains help D on the held-out channels, over its runs {run: {F, N}}; None when a
    number is missing or not finite."""
    if not held or not finite([h.get(k) for h in held.values() for k in "FN"]):
        return None
    return all(h["F"] < h["N"] for h in held.values())


def reading(inform, bad, long, short, wall, solve, rss):
    """Section 6. `bad`: per pair of B and D, what `unsafe` found; `long` and `short`: the F ratios
    of those pairs in each schedule; `wall`, `solve` and `rss`: B/D of the timed pairs."""
    if (
        inform is None
        or any(b is None for b in bad.values())
        or not (long and short and len(bad) == len(long) + len(short))
        or any(len(x) != len(long) or not finite(x) for x in (long, wall, solve, rss))
        or not finite(short)
        or len(wall) < 3
        and third_needed(wall)
    ):
        return "undecided: a run or a value is missing or not finite"
    if not inform:
        return "not informative"
    if any(bad.values()):
        return "no recommendation: find the cause first"
    med = statistics.median
    quality = max(long) <= 0.999 or max(short) <= 0.999
    faster = med(solve) <= 0.90 and med(wall) <= 1.00
    if not (quality or faster):
        return "keep the default: safe, but no gain"
    if med(wall) > (1.10 if quality else 1.02) or med(rss) > 1.02:
        return (
            "keep the default: a gain that costs too much; the numbers go to the owner"
        )
    return (
        "recommend `start: phase` with `solver_step: least_squares` as the Sd default"
    )


def score():
    names = needed()
    claim(T / "gains", made_from(names))
    made, old = pairs_from(names)[1], T / "result.json"
    claim(T / "pairs", made)
    if old.exists():
        try:
            same = jl(old)["made_from"] == made
        except (OSError, ValueError, KeyError, TypeError):
            same = False
        if not same:
            refuse(f"{old} is not a result of these runs")
    runs = {n: {k: v for k, v in jl(T / n / "result.json").items() if k not in ("fits", "gains")}
            for n in names}  # fmt: skip
    p, mv = jl(T / "pairs/pairs.json"), jl(T / "gains/moves.json")
    bad = {f"{a}/{b}": unsafe(p["pairs"].get(f"{a}/{b}", {}), runs[a]["solves"], runs[b]["solves"],
                              list(mv.get(f"{a}/{b}", {}).values()))
           for a, b in compared(names)}  # fmt: skip
    of_b = {k: v for k, v in bad.items() if k[0] == "B"}
    f = {k: p["pairs"].get(k, {}).get("q1_f") for k in of_b}
    cost = {k: ratios(k) for k in ("wall_s", "solve_wall_s", "cpu_s", "peak_rss_gb")}
    res = {
        "build": jl(V / "BUILD"), "made_from": made, "runs": runs, "scored_as": {n: source(n) for n in names},
        "pairs": p, "moves": mv, "mask": jl(T / "gains/joint.json"), "cost_B_over_D": cost,
        "missed": bad,
        "reading": reading(informative({n: p["held_out"].get(n, {}) for n in names if n[0] == "D"}),
                           of_b, [v for k, v in f.items() if k[1] == "-"],
                           [v for k, v in f.items() if k[1] == "8"],
                           cost["wall_s"], cost["solve_wall_s"], cost["peak_rss_gb"]),
    }  # fmt: skip
    dump(T / "result.json", res)
    log(
        "score", json.dumps({k: res[k] for k in ("cost_B_over_D", "missed", "reading")})
    )


if __name__ == "__main__":
    what, args = sys.argv[1] if len(sys.argv) > 1 else "", sys.argv[2:]
    fns = {
        "prep": prep,
        "run": run,
        "gains": gains,
        "post": post,
        "pairs": pairs,
        "score": score,
    }
    if what == "done":
        sys.exit(0 if done(args[0]) else NO)
    elif what == "third":
        sys.exit(0 if third_needed(ratios("wall_s")) else NO)
    elif what == "scored":
        print("\n".join(scored(needed())))
    elif what in fns:
        fns[what](*args)
    else:
        sys.exit(__doc__)
