# SPDX-License-Identifier: MIT
"""sd-step-real-534 (research/sd-step-real-534.md): the least-squares Sd step from phase starts
against the default Sd step on #430's R0s. nash only.

    python3 sd534.py prep         # shared hold: input check, the six configurations, build check
    python3 sd534.py run NAME     # D-1 B-1 B-2 D-2 (D-3 B-3): exclusive hold, timed;
                                  # L-1 D8-1 B8-1 L8-1: shared hold, not timed
    python3 sd534.py done NAME    # exit 0 when NAME has a valid result
    python3 sd534.py third        # exit 0 when a third timed pair is needed (the note, section 4)
    python3 sd534.py gains        # shared hold: every arm's gains, and the one mask they share
    python3 sd534.py post ARM     # shared hold: catalogue and held-out residual of one arm
    python3 sd534.py pairs        # shared hold: B and L against D, per schedule
    python3 sd534.py score        # result.json, with the frozen reading

Staging, sampling and scorers are #430's and fast-subminor-depth's own functions.
"""

import json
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
    base = yaml.safe_load(fsd.fair.CFG.read_text())
    for arm in ARMS:
        p = T / f"cfg-{arm}.yaml"
        p.write_text(yaml.safe_dump(config(base, arm), sort_keys=False))
        fsd.sh([V / "bin/snel", "config", "check", p])
    b = jl(V / "BUILD")
    want = os.environ["SD534_COMMIT"]
    assert b["commit"].startswith(want), (b["commit"], want)
    for p in (PY, BPY, SCORE, OLD / "post/K.npz", OLD / "post/cat-K.json", OLD / "post/sources.json",
              Q_NPZ, fsd.W38 / "q37-1", T / "K/output/continuum", fsd.scatter.R_POST / "bounds.json"):  # fmt: skip
        assert Path(p).exists(), p
    dump(T / "build.json", b)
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


def run(name):
    timed = name in TIMED
    assert timed or name in UNTIMED, name
    arm, d = name.split("-")[0], T / name
    if d.exists():
        shutil.move(str(d), str(T / f"{name}.old-{int(time.time())}"))
    need(60)
    mask = "fsd" if timed else "loose"
    fsd.fair.stage(T / "K/target-flagged.ms", d, mask)
    fsd.fair.preread(mask, d / "run.ms", V)
    m = fsd.fair.MASK[mask]
    cmd = ["bash", fsd.CPU / "r-cpu.sh", d, V, T / f"cfg-{arm}.yaml", "16"]
    follow = ["--follow", f"{d}/out/selfcal.log",
              "--follow", f"{d}/selfcal/selfcal/*/*/gemclean.log"]  # fmt: skip
    prov = {"name": name, "timed": timed, "binding": m, "cmd": [str(c) for c in cmd],
            "build": jl(V / "BUILD")["commit"], "uptime": fsd.out(["uptime"]).strip(),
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
    r = {"name": name, "arm": arm, "timed": timed, "rc": rc, "started": s["started"],
         "wall_s": s["wall_s"], "cpu_s": s["cpu_s"], "peak_rss_gb": s["peak_rss_gb"],
         "neighbour_mean": s["neighbour_cores_mean"], "hang": (d / "hang.txt").exists()}  # fmt: skip
    if rc == 0:
        r["solves"] = solves(jl(d / "selfcal/selfcal/summary.json"))
        r["solve_wall_s"] = sum(x["wall_seconds"] for x in r["solves"])
        r["fits"] = {str(p.relative_to(d / "selfcal/selfcal")): fsd.sha(p)
                     for p in sorted((d / "selfcal/selfcal").rglob("*.fits"))}  # fmt: skip
        first = T / f"{arm}-1/result.json"
        if name[-1] != "1" and first.exists():
            r["fits_equal_first"] = jl(first).get("fits") == r["fits"]
    r["valid"] = rc == 0 and (
        not timed or s["neighbour_cores_mean"] <= fsd.MAX_NEIGHBOUR
    )
    dump(d / "result.json", r)
    log("end", json.dumps({k: v for k, v in r.items() if k != "fits"}))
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
    """B over D for every complete timed pair."""
    out = []
    for k in "123":
        if done(f"B-{k}") and done(f"D-{k}"):
            b, d = (jl(T / f"{a}-{k}/result.json")[key] for a in "BD")
            out.append(b / d)
    return out


def third_needed(w):
    return len(w) < 2 or max(w) - min(w) > SPREAD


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


def store(arm, k):
    (p,) = (T / f"{arm}-1/selfcal/selfcal").glob(f"*/round-{k}/gains.qc")
    return p


def gains():
    G = T / "gains"
    G.mkdir(exist_ok=True)
    for arm, (_, solint) in ARMS.items():
        for k in ROUNDS:
            with open(G / f"{arm}-{k}.log", "w") as f:
                fsd.sh([PY, SCORE, "gains", "R", store(arm, k), solint, T / "K/target-flagged.ms",
                        G / f"{arm}-{k}.npz"], stdout=f)  # fmt: skip
    joint(
        [OLD / "post/K.npz", Q_NPZ, *(G / f"{a}-2.npz" for a in ARMS)], G / "joint.npz"
    )
    z = np.load(G / "joint.npz")
    chan = np.isin(np.arange(z["valid"].shape[1]) % 8, (4, 5))
    dump(G / "joint.json", {"valid_fraction": float(z["valid"][:, chan].mean())})
    dump(T / "moves.json", {f"{a}{s}": {k: moves(f"{a}{s}", f"D{s}", k) for k in ROUNDS}
                            for a in "BL" for s in ("", "8")})  # fmt: skip


def moved(da, db, oa, ob, ok, freq):
    """How far one arm's solutions stand from another's: delays (interval, antenna, hand) in ns,
    offsets in rad at the middle of the band, over the solutions valid in both."""
    dd = (da - db)[ok]
    dp = np.angle(np.exp(1j * (oa - ob)))[ok]
    limit = 0.7 / float(np.ptp(freq)) * 1e9
    q = lambda x: (
        [float(v) for v in np.percentile(np.abs(x), (50, 95, 100))] if x.size else None
    )
    return {"solutions": int(ok.sum()), "delay_ns_50_95_max": q(dd),
            "phase_deg_50_95_max": q(np.degrees(dp)), "jump_limit_ns": limit,
            "jumps": int((np.abs(dd) > limit).sum())}  # fmt: skip


def moves(a, b, k):
    z = [np.load(str(store(x, k)) + ".delays.npz") for x in (a, b)]
    g = [np.load(T / f"gains/{x}-{k}.npz") for x in (a, b)]
    d = [np.squeeze(x["delays_ns"]) for x in z]
    o = [np.squeeze(x["offsets_rad"]) for x in z]
    ok = np.logical_and(*(x["valid"].any(1) for x in g))[..., None]  # any channel valid
    return moved(*d, *o, np.broadcast_to(ok, d[0].shape), g[0]["freq"])


# ---- posts and pairs ----------------------------------------------------------------------------
def post(arm):
    """#430's post.sh, stage r, with this note's gains and its one mask already in place."""
    root = T / f"post-{arm}"
    P = root / "post"
    if (P / "F-R.json").exists() and (P / "N-R.json").exists():
        return
    need(40)
    if not (P / "steps.tsv").exists():
        P.mkdir(parents=True, exist_ok=True)
        for n, to in (("K", T / "K"), ("R", T / f"{arm}-1"), ("Q", fsd.W38 / "q37-1")):
            (root / n).symlink_to(to)
        for f in ("cat-K.json", "sources.json"):
            shutil.copy2(OLD / "post" / f, P / f)
        for f in ("K.npz", "Q.npz"):  # post.sh masks with these two names
            (P / f).symlink_to(T / "gains/joint.npz")
        (P / "R.npz").symlink_to(T / f"gains/{arm}-2.npz")
        skip = ("gains-R", "pair-R-K", "pair-R-Q", "read-K", "read-Q")
        (P / "steps.tsv").write_text("".join(f"{s}\t0\t0\t0\n" for s in skip))
    env = dict(os.environ, PY=str(PY), BPY=str(BPY))
    rc = subprocess.run(["bash", str(RES / "caracal-compare-430/post.sh"), "R0s", str(root), "r"],
                        env=env, check=False).returncode  # fmt: skip
    remove(P / "score-R.ms")
    if rc:
        sys.exit(f"post {arm} rc={rc}")


def final_image(arm):
    return next((T / f"{arm}-1/selfcal/selfcal").glob("*/final/*-MFS-image.fits"))


def pairs():
    P = T / "pairs"
    P.mkdir(exist_ok=True)
    for a in ARMS:
        for k in ("F", "N", "cat"):
            shutil.copy2(T / f"post-{a}/post/{k}-R.json", P / f"{k}-{a}.json")
    fsd.scatter.prefix = final_image
    todo = [(a + s, "D" + s) for s in ("", "8") for a in "BL"]
    dump(T / "pairs.json", {
        "pairs": {f"{a}/{b}": fsd.scatter.pair(P, a, b) for a, b in todo},
        "held_out": {a: {k: jl(P / f"{k}-{a}.json")["robust"] for k in "FN"} for a in ARMS},
    })  # fmt: skip


# ---- reading ---------------------------------------------------------------------------------------
def unsafe(pair, arm_solves, d_solves, moves_):
    """Section 6's safety points that one schedule misses."""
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


def reading(informative, bad, f_ratios, wall, solve, rss):
    """Section 6. `wall`, `solve` and `rss` are B/D of the timed pairs."""
    if not informative or len(wall) < 2:
        return "not informative"
    if any(bad.values()):
        return "no recommendation: find the cause first"
    med = statistics.median
    quality = min(f_ratios) <= 0.999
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
    names = [n for n in TIMED + UNTIMED if done(n)]
    runs = {
        n: {k: v for k, v in jl(T / n / "result.json").items() if k != "fits"}
        for n in names
    }
    p, mv = jl(T / "pairs.json"), jl(T / "moves.json")
    held, bad = p["held_out"], {}
    for a in "BL":
        for s in ("", "8"):
            bad[a + s] = unsafe(p["pairs"][f"{a}{s}/D{s}"], runs[f"{a}{s}-1"]["solves"],
                                runs[f"D{s}-1"]["solves"], list(mv[a + s].values()))  # fmt: skip
    cost = {k: ratios(k) for k in ("wall_s", "solve_wall_s", "cpu_s", "peak_rss_gb")}
    res = {
        "build": jl(T / "build.json")["commit"], "runs": runs, "pairs": p, "moves": mv,
        "mask": jl(T / "gains/joint.json"), "cost_B_over_D": cost, "missed": bad,
        "reading": reading(all(held[d]["F"] < held[d]["N"] for d in ("D", "D8")),
                           {k: v for k, v in bad.items() if k[0] == "B"},
                           [p["pairs"][f"B{s}/D{s}"]["q1_f"] for s in ("", "8")],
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
        sys.exit(0 if done(args[0]) else 1)
    elif what == "third":
        sys.exit(0 if third_needed(ratios("wall_s")) else 1)
    elif what in fns:
        fns[what](*args)
    else:
        sys.exit(__doc__)
