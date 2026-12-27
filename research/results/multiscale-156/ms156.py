# SPDX-License-Identifier: MIT
"""multiscale-156 (research/multiscale-wsclean38-156.md): snelkat's multiscale CLEAN against
WSClean 3.8's, on two real fields. nash only.

    python3 ms156.py prep              # shared hold: the two input copies, build and SIF checks
    python3 ms156.py smoke             # shared hold: every command line on a 512 x 512 cut
    python3 ms156.py run NAME          # exclusive hold: one timed run
    python3 ms156.py done NAME         # exit 0 when NAME has a valid result
    python3 ms156.py wanted NAME       # exit 0 when the frozen rules ask for this search run
    python3 ms156.py pick CASE         # shared hold: WSClean's settings from the search runs
    python3 ms156.py score             # shared hold: images, ratios, result.json with the reading
    python3 ms156.py clean             # the input copies, once result.json is written

NAME is CASE-ARM-REP: case P (one image) or E (six joined channels); arm S (snelkat) or W (WSClean
3.8); rep 1 to 3, or `one` for one thread (P only). CASE-w-LABEL is a WSClean search run.
Cores, memory binding, neighbour limit and measure.py are g7-nash's (research/g7-nash.md).
"""

import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
RES = HERE.parent
ROOT = RES.parent.parent
sys.path[:0] = [str(RES / "g7-nash"), str(ROOT / "tools")]
import g7_nash as g

O = Path("/home/gijs/rang-data/outputs")
T = Path(os.environ.get("MS156_T", O / "20261228-ms156"))
V = T / "venv-M156"  # speed.build("M156", COMMIT), made by chain.sh
SIF = Path(
    "/home/gijs/rang-data/oracles/wsclean-native-nash-3.8/rang-wsclean-native-nash_3.8.sif"
)
SIF_SHA = "37924c2608873120824c7a7e74403d76ab5caa7608eaea4b19f045182fee7877"
P_FROM = [O / "20261223-wsc38/g7/inputs/cal.ms", O / "20261222-g7-nash/inputs/cal.ms"]
E_FROM = [
    O / "dev-img-eso-src/eso137-lband-B.ms",
    Path("/home/gijs/rang-data/batch-set/eso137-l/eso137-lband-B.ms"),
]
MS = {
    "P": T / "inputs/cal.ms",
    "E": T / "inputs/eso137-scan10/eso137-scan10.ms",
}
CLEAN = ["-gain", "0.1", "-mgain", "0.8", "-multiscale", "-data-column", "DATA"]
CASES = {
    # G7's case (g7-nash section 3), with -multiscale; every automatic scale.
    "P": ["-size", "4096", "4096", "-scale", "3asec", "-weight", "briggs", "0.5",
          "-niter", "1000000", "-nmiter", "1000", "-abs-threshold", "0.003",
          *CLEAN, "-field", "0"],
    # wide-mask.md's M0 (the showcase's final image). Absolute levels, 4 and 1 times the
    # 17.8 uJy of clean-stability-383.md, because the two noise estimates differ.
    "E": ["-size", "4800", "4800", "-scale", "1.5asec", "-weight", "briggs", "-0.5",
          "-niter", "3000000", "-nmiter", "25", "-auto-mask-nmiter", "12",
          "-abs-auto-mask", "0.0000712", "-abs-threshold", "0.0000178",
          "-channels-out", "6", "-join-channels", "-fit-spectral-pol", "3",
          "-multiscale-max-scales", "6", *CLEAN, "-field", "1"],
}  # fmt: skip
NITER = {"P": 1_000_000, "E": 3_000_000}
SEARCH = {
    "base": [],
    "pd2048": ["-parallel-deconvolution", "2048"],
    "pd1024": ["-parallel-deconvolution", "1024"],
    "pg3": ["-parallel-gridding", "3"],
}
FASTER = 0.98  # a search candidate must be at least 2 % faster (g7-nash section 9)
REPS = ("1", "2", "3")
LIMITS = {"ring": 1.02, "inner": 1.05, "compact": 0.01, "flux": 0.02}
MIN_COMPACT = 5
DIRTY = 1e-3
WALL_LIMIT = {"P": 7200, "E": 14400}
ONE_LIMIT = 28800
log, quota_g = g.log, g.quota_g


def jl(p):
    return json.loads(Path(p).read_text())


def dump(p, d):
    Path(p).write_text(json.dumps(d, indent=1, sort_keys=True) + "\n")


def need(gb):
    q = quota_g()
    if q + gb > g.QUOTA:
        sys.exit(f"quota {q} G + {gb} G over {g.QUOTA} G")


def remove(p):
    """Delete one of this harness's own copies or scratch directories, only inside T or shm."""
    p = Path(p)
    own = T / "inputs" in p.parents or (p.parent == Path("/dev/shm"))
    assert p.is_absolute() and own and (p.parent != Path("/dev/shm") or p.name.startswith("ms156-")), p  # fmt: skip
    if p.exists() and not p.is_symlink():
        shutil.rmtree(p)


def split(name):
    """(case, arm, rep) of a run name; refuses anything that is not in the plan."""
    case, arm, rep = name.split("-")
    ok = (arm in "SW" and (rep in REPS or (rep == "one" and case == "P"))) or (
        arm == "w" and rep in (*SEARCH, "both")
    )
    if case not in CASES or not ok:
        raise SystemExit(f"{name}: not a run of this plan")
    return case, arm, rep


def flags_for(case, arm, rep):
    """WSClean's extra flags: a search candidate's own, else the search's result."""
    if arm == "S":
        return []
    if arm == "W":
        return jl(T / f"pick-{case}.json")["flags"]
    if rep == "both":
        return SEARCH[best_pd()] + SEARCH["pg3"]
    return SEARCH[rep]


def command(case, arm, j, d, ms, shm, flags, cut=False):
    args = list(CASES[case])
    if cut:  # smoke: the same command line on a small image
        args[1:3] = ["512", "512"]
        args[args.index("-niter") + 1] = "300"
        flags = ["256" if f in ("2048", "1024") else f for f in flags]
    if arm == "S":
        return [V / "bin/gemclean", "-name", d / "s", *args, "-j", str(j),
                "-no-update-model-required", ms]  # fmt: skip
    par = ["-parallel-reordering", "1"] if j == 1 else []
    return ["apptainer", "exec", "--cleanenv", "--env", f"OMP_NUM_THREADS={j}",
            "--bind", f"{d}:{d}", "--bind", f"{ms}:{ms}", "--bind", f"{shm}:{shm}", SIF,
            "wsclean", "-gridder", "wgridder", "-pol", "I", "-no-update-model-required",
            "-temp-dir", shm, *args, *flags, "-j", str(j), *par, "-name", d / "w", ms]  # fmt: skip


# ---- inputs ----------------------------------------------------------------------------------
def first(paths):
    for p in paths:
        if (p / "table.dat").exists():
            return p
    sys.exit(f"none of {[str(p) for p in paths]} is there")


def tree_sha(d):
    return {
        str(p.relative_to(d)): g.sha(p)
        for p in sorted(Path(d).rglob("*"))
        if p.is_file() and p.name != "table.lock"
    }


def prep():
    """P: a copy of G7's cal.ms. E: scan 10 of the showcase MS, DATA its CORRECTED_DATA, every
    unflagged weight 1 (dev_fixtures.py's writer), plus the empty FLAG_CATEGORY WSClean wants."""
    import dev_fixtures
    import numpy as np
    from casacore import tables

    need(45)
    (T / "inputs").mkdir(parents=True, exist_ok=True)
    assert g.sha(SIF) == SIF_SHA, "not the WSClean 3.8 build of g7-nash section 10"
    build = jl(V / "BUILD")
    assert build["commit"].startswith(os.environ["MS156_COMMIT"]), build["commit"]
    p = MS["P"]
    if not (T / "inputs/P.sha256.json").exists():
        remove(p)
        g.sh(["cp", "-a", first(P_FROM), p])
        g.sh(["chmod", "-R", "u+w", p])
        got, ref = tree_sha(p), tree_sha(first(P_FROM))
        assert got == ref, "P: the copy differs from its source"
        dump(T / "inputs/P.sha256.json", got)
    e = MS["E"]
    if not (T / "inputs/E.sha256.json").exists():
        if e.parent.exists():
            g.sh(["chmod", "-R", "u+w", e.parent])
            remove(e.parent)
        name = e.stem
        dev_fixtures.FIXTURES[name] = {
            **dev_fixtures.FIXTURES["dev-img-eso"],
            "use": "research/multiscale-wsclean38-156.md, case E",
            "scans": {10: None},
        }
        dev_fixtures.build(name, str(first(E_FROM)), str(T / "inputs"))
        g.sh(["chmod", "-R", "u+w", e.parent])
        g.sh([sys.executable, RES / "gate3c-attrib/scripts/addflagcat.py", e])
        t = tables.table(str(e), ack=False)
        n = min(4096, t.nrows())
        w, f = t.getcol("WEIGHT_SPECTRUM", 0, n), t.getcol("FLAG", 0, n)
        assert np.array_equal(w, (~f).astype(w.dtype)), "E: weights are not 1 or 0"
        assert set(t.getcol("FIELD_ID")) == {1}, "E: more than the target"
        log("E rows", t.nrows())
        t.close()
        dump(T / "inputs/E.sha256.json", tree_sha(e))
    g.sh(["sync", "-f", T / "inputs"])
    dump(T / "build.json", build)
    log("prep ok", build["commit"])


def scratch(name):
    shm = Path(f"/dev/shm/ms156-{name}")
    remove(shm)
    shm.mkdir()
    return shm


def smoke():
    todo = [(c, "S", []) for c in CASES]
    todo += [("P", "w", SEARCH[k]) for k in SEARCH if k != "pg3"]
    todo += [("E", "w", []), ("E", "w", SEARCH["pd2048"] + SEARCH["pg3"])]
    for i, (case, arm, flags) in enumerate(todo):
        d = T / f"smoke/{i}-{case}-{arm}"
        if (d / "ok").exists():
            continue
        d.mkdir(parents=True, exist_ok=True)
        shm = scratch(f"smoke-{i}")
        cmd = command(case, arm, 8, d, MS[case], shm, flags, cut=True)
        with open(d / "log.txt", "w") as lf:
            rc = subprocess.run([str(c) for c in cmd], env=g.env_for(8), stdout=lf,
                                stderr=subprocess.STDOUT, check=False).returncode  # fmt: skip
        remove(shm)
        log("smoke", d.name, "rc", rc)
        if rc:
            sys.exit(f"{d}: rc {rc}")
        products(d, "s" if arm == "S" else "w")
        (d / "ok").touch()


# ---- one run ---------------------------------------------------------------------------------
def du(p):
    r = subprocess.run(
        ["du", "-sb", str(p)], capture_output=True, text=True, check=False
    )
    return int(r.stdout.split()[0]) if r.stdout else 0


def end_state(arm, d, text, case):
    """How the CLEAN ended, its major cycles, components and scales, from the tool's own output."""
    if arm == "S":
        r = jl(d / "s-report.json")["run"]
        # The log words are gemclean's (core/src/gemclean/cli.rs).
        scales = [int(x) for x in re.findall(r"^multiscale: scale (\d+) px", text, re.MULTILINE)]  # fmt: skip
        return {"threshold": r["stop"] == "Threshold", "stop": r["stop"], "scales": scales,
                "major_cycles": r["major_cycles"], "components": r["components"]}  # fmt: skip
    n = re.findall(r"^Total: (\d+) components", text, re.MULTILINE)
    c = re.findall(r"(\d+) major iterations were performed", text)
    comps = int(n[-1]) if n else None
    bad = [w for w in ("diverged", "Maximum number of major iterations was reached")
           if w in text]  # fmt: skip
    if comps is None or not c:
        bad.append("no end found in the log")
    elif comps >= NITER[case]:
        bad.append("component limit")
    scales = []
    for x in re.findall(r"^- Scale (\d+), bias factor", text, re.MULTILINE):
        if int(x) in scales:
            break
        scales.append(int(x))
    return {"threshold": not bad, "stop": "; ".join(bad) or "Threshold", "scales": scales,
            "major_cycles": int(c[-1]) if c else None, "components": comps}  # fmt: skip


def run(name):
    case, arm, rep = split(name)
    j = 1 if rep == "one" else 16
    d, ms = T / "runs" / name, MS[case]
    if d.exists():
        shutil.move(str(d), str(T / "runs" / f"{name}.old-{int(time.time())}"))
    need(10)
    d.mkdir(parents=True)
    shm, flags = scratch(name), flags_for(case, arm, rep)
    mask = g.MASK[j]
    prog = V if arm == "S" else SIF
    g.sh([*mask, "bash", "-c", 'find "$@" -type f -print0 | xargs -0 cat > /dev/null', "_",
          ms, prog])  # fmt: skip
    cmd = [str(c) for c in command(case, arm, j, d, ms, shm, flags)]
    prov = {"name": name, "cmd": cmd, "binding": mask, "uptime": g.out(["uptime"]).strip(),
            "harness": g.out(["git", "-C", HERE, "rev-parse", "HEAD"]).strip(),
            "numastat_before": g.out(["numastat"]), "quota_g": quota_g()}  # fmt: skip
    peak, stop = [0], threading.Event()

    def poll():
        while not stop.wait(2.0):
            peak[0] = max(peak[0], du(shm))

    log("start", name, *flags)
    sampler = threading.Thread(target=poll, daemon=True)
    if arm != "S":  # GeMClean writes no temporary files
        sampler.start()
    limit = ONE_LIMIT if j == 1 else WALL_LIMIT[case]
    try:
        with open(d / "log.txt", "w") as lf:
            rc = subprocess.run([*mask, "python3", RES / "g7-nash/measure.py", d / "measure.json",
                                 "--", "timeout", str(limit), *cmd], env=g.env_for(j), stdout=lf,
                                stderr=subprocess.STDOUT, check=False).returncode  # fmt: skip
    finally:
        stop.set()
        remove(shm)
    dump(
        d / "provenance.json", {**prov, "rc": rc, "numastat_after": g.out(["numastat"])}
    )
    m = jl(d / "measure.json")
    text = (d / "log.txt").read_text(errors="replace")
    r = {"name": name, "flags": flags, "rc": rc, "wall_s": m["wall_s"], "cpu_s": m["cpu_s"],
         "rss_gb": m["peak_rss_gb"], "tmpfs_gb": round(peak[0] / 1e9, 3),
         "memory_gb": round(m["peak_rss_gb"] + peak[0] / 1e9, 3), "started": m["started"],
         "neighbour_mean": m["neighbour_cores_mean"], "time_limit": rc == 124}  # fmt: skip
    if rc == 0:
        r["end"] = end_state(arm, d, text, case)
        r["sha256"] = {
            k: g.sha(p) for k, p in products(d, "s" if arm == "S" else "w").items()
        }
        keep = {p.name for p in products(d, "s" if arm == "S" else "w").values()}
        for f in d.glob("*.fits"):  # the per-channel images are not read by the score
            if f.name not in keep or rep in ("2", "3"):
                f.unlink()
    r["valid"] = m["neighbour_cores_mean"] <= g.MAX_NEIGHBOUR
    dump(d / "result.json", r)
    log("end", json.dumps({k: r[k] for k in ("name", "rc", "wall_s", "cpu_s", "memory_gb",
                                             "neighbour_mean")}))  # fmt: skip
    if not r["valid"]:
        sys.exit(5)
    if rc:
        sys.exit(1)


def result(name):
    p = T / "runs" / name / "result.json"
    r = jl(p) if p.exists() else None
    return r if r and r["valid"] and r["rc"] == 0 else None


# ---- the settings search -----------------------------------------------------------------------
def products(d, stem):
    """{kind: file} of a run: the MFS products with joined channels, else the single image's."""
    d, out = Path(d), {}
    for kind in ("image", "residual", "model", "dirty"):
        mfs, one = d / f"{stem}-MFS-{kind}.fits", d / f"{stem}-{kind}.fits"
        out[kind] = mfs if mfs.exists() else one
        assert out[kind].exists(), out[kind]
    return out


def qualifies(name, base):
    """A candidate that is 2 % faster than the base, ended at its threshold and gives its image."""
    a, b = result(name), result(base)
    if not a or not b or not a["end"]["threshold"] or a["wall_s"] > FASTER * b["wall_s"]:  # fmt: skip
        return False
    return not misses(images(name, base))


def best_pd():
    """The sub-image size for case E: 2048, unless P's search found 1024 the better one."""
    p = T / "pick-P.json"
    return "pd1024" if p.exists() and "1024" in jl(p)["flags"] else "pd2048"


def wanted(name):
    case, _, rep = split(name)
    if case == "P":
        return rep in (
            "base",
            "pd2048",
            "pd1024",
        )  # one image: nothing to grid in parallel
    if rep == "both":
        return qualifies(f"E-w-{best_pd()}", "E-w-base") and qualifies("E-w-pg3", "E-w-base")  # fmt: skip
    return rep in ("base", "pg3", best_pd())


def pick(case):
    base = f"{case}-w-base"
    assert result(base), f"{base}: no valid run"
    seen, good = {}, []
    for k in (*SEARCH, "both"):
        r = result(f"{case}-w-{k}")
        if not r or k == "base":
            continue
        ok = qualifies(r["name"], base)
        seen[k] = {
            "wall_s": r["wall_s"],
            "over_base": r["wall_s"] / result(base)["wall_s"],
            "qualifies": ok,
        }
        if ok:
            good.append((r["wall_s"], r["flags"]))
    flags = min(good)[1] if good else []
    dump(T / f"pick-{case}.json", {"flags": flags, "base_wall_s": result(base)["wall_s"],
                                   "candidates": seen})  # fmt: skip
    log("pick", case, flags)


# ---- images -----------------------------------------------------------------------------------
def restored(name, beam_from, dest):
    """The run's own residual plus its model convolved with one beam for both, as
    `<dest>-{image,residual,model}.fits`; image_terms.py reads that prefix."""
    import compare  # g7-nash's kernel
    import numpy as np
    from astropy.io import fits
    from scipy.signal import fftconvolve

    f = products(T / "runs" / name, "s" if "-S-" in name else "w")
    head = fits.getheader(beam_from)
    res = np.squeeze(fits.getdata(f["residual"])).astype(np.float64)
    mod = np.squeeze(fits.getdata(f["model"])).astype(np.float64)
    k = compare.kernel(mod.shape[0], head, abs(head["CDELT1"]))
    img = res + fftconvolve(mod, k, mode="same")
    fits.writeto(f"{dest}-image.fits", img.astype(np.float32), head, overwrite=True)
    for kind in ("residual", "model"):
        link = Path(f"{dest}-{kind}.fits")
        link.unlink(missing_ok=True)
        link.symlink_to(f[kind])
    return img, mod


def images(name, base):
    """The terms of `name` against `base`, both restored with the base's beam."""
    import image_terms as it
    import numpy as np
    from astropy.io import fits

    out = T / "scores"
    out.mkdir(exist_ok=True)
    cache = out / f"{name}--{base}.json"
    stamp = [result(name)["started"], result(base)["started"]]
    if cache.exists() and jl(cache)["runs"] == stamp:
        return jl(cache)
    pb = products(T / "runs" / base, "w")
    a, ma = restored(name, pb["image"], out / f"{name}--{base}-a")
    b, mb = restored(base, pb["image"], out / f"{name}--{base}-b")
    rec_b, rec_a, cmp = it.read(out / f"{name}--{base}-b", out / f"{name}--{base}-a")
    sigma = rec_b["sigma_ujy"] / 1e6
    on = it.max_filter((b > 10 * sigma).astype(float), 15) > 0
    n = b.shape[0]
    mid = slice(n // 2 - n // 3, n // 2 + n // 3)
    diff = (a - b)[mid, mid]
    da, db = (np.squeeze(fits.getdata(products(T / "runs" / x, s)["dirty"])).astype(np.float64)
              for x, s in ((name, "s" if "-S-" in name else "w"), (base, "w")))  # fmt: skip
    r = {
        "runs": stamp, "sigma_ujy": sigma * 1e6,
        "ring": cmp["ratios"]["1_ring_rms"], "inner": cmp["ratios"]["2_residual_rms_inner"],
        "compact": cmp["ratios"]["4_compact_max_rel"], "compact_count": cmp["compact_count"],
        "flux": float(ma[on].sum() / mb[on].sum() - 1), "flux_base_jy": float(mb[on].sum()),
        "dirty": float(np.abs(da - db).max() / np.abs(db).max()),
        "restored_rms_over_sigma": float(diff.std() / sigma),
        "restored_largest_mjy": float(np.abs(diff).max() * 1e3),
        "terms": cmp["ratios"], "a": rec_a, "b": rec_b,
    }  # fmt: skip
    for f in out.glob(f"{name}--{base}-?-*.fits"):
        f.unlink()
    dump(cache, r)
    return r


def misses(m):
    """The limits an image pair misses; [] when the images are comparable."""
    bad = [k for k in ("ring", "inner") if not 1 / LIMITS[k] <= m[k] <= LIMITS[k]]
    bad += [k for k in ("compact", "flux") if abs(m[k]) > LIMITS[k]]
    return bad


# ---- score -----------------------------------------------------------------------------------
def undecided(s, w, m):
    """Why a case cannot be read, before any time is looked at; [] when it can."""
    why = []
    if len(s) < 3 or len(w) < 3:
        why.append(f"{len(s)} snelkat and {len(w)} WSClean runs of three are valid")
    for r in (*s, *w):
        if not r["end"]["threshold"]:
            why.append(f"{r['name']} ended on: {r['end']['stop']}")
    if s and w:
        a, b = s[0]["end"]["scales"], w[0]["end"]["scales"]
        if len(a) != len(b) or any(abs(x - y) > 1 for x, y in zip(a, b)):
            why.append(f"different scales: {a} against {b}")
    if m and m["dirty"] > DIRTY:
        why.append(f"the dirty images differ by {m['dirty']:.1e} of the peak")
    if m and m["compact_count"] < MIN_COMPACT:
        why.append(f"only {m['compact_count']} compact sources")
    return why


def speed(s, w):
    """'faster', 'slower' or 'level' for snelkat: only ranges that do not overlap decide."""
    s, w = [r["wall_s"] for r in s], [r["wall_s"] for r in w]
    return "faster" if max(s) < min(w) else "slower" if min(s) > max(w) else "level"


def reading(why, bad, verdict):
    if why:
        return "not decided: " + "; ".join(why)
    if bad:
        return (
            f"images not comparable ({', '.join(bad)}): times reported, no speed claim"
        )
    return f"comparable images; snelkat {verdict}"


def score():
    out = {"build": jl(T / "build.json"), "limits": LIMITS, "cases": {}}
    for case in CASES:
        s = [r for r in (result(f"{case}-S-{k}") for k in REPS) if r]
        w = [r for r in (result(f"{case}-W-{k}") for k in REPS) if r]
        have = result(f"{case}-S-1") and result(f"{case}-W-1")
        m = images(f"{case}-S-1", f"{case}-W-1") if have else None
        c = {"snelkat": s, "wsclean": w, "images": m, "ratios": {}}
        pairs = [(result(f"{case}-S-{k}"), result(f"{case}-W-{k}")) for k in REPS]
        for key in ("wall_s", "cpu_s", "memory_gb"):
            x = [a[key] / b[key] for a, b in pairs if a and b]
            if x:
                c["ratios"][key] = {
                    "median": statistics.median(x),
                    "low": min(x),
                    "high": max(x),
                }
        p = T / f"pick-{case}.json"
        c["search"] = jl(p) if p.exists() else None
        # WSClean writes the date into its FITS headers, so only snelkat's bytes are compared.
        c["snelkat_same_bytes"] = len({json.dumps(r["sha256"], sort_keys=True) for r in s}) == 1  # fmt: skip
        why = undecided(s, w, m)
        c["reading"] = reading(why, misses(m) if m else [], speed(s, w) if s and w else "")  # fmt: skip
        out["cases"][case] = c
        log(case, c["reading"], json.dumps(c["ratios"]))
    one = [result("P-S-one"), result("P-W-one")]
    if all(one):  # one pair: reported, never a verdict
        out["one_thread"] = {
            "snelkat": one[0],
            "wsclean": one[1],
            "wall_ratio": one[0]["wall_s"] / one[1]["wall_s"],
        }
    changed = [c for c in CASES if tree_sha(MS[c]) != jl(T / f"inputs/{c}.sha256.json")] if MS["P"].exists() else []  # fmt: skip
    out["inputs_changed"] = changed
    dump(T / "result.json", out)


def clean():
    assert (T / "result.json").exists(), "no result yet"
    for p in (MS["P"], MS["E"].parent):
        if p.exists():
            g.sh(["chmod", "-R", "u+w", p])
            remove(p)


if __name__ == "__main__":
    cmd, *rest = sys.argv[1:] or [""]
    if cmd == "done":
        sys.exit(0 if result(rest[0]) else 1)
    if cmd == "wanted":
        sys.exit(0 if wanted(rest[0]) else 1)
    todo = {"prep": prep, "smoke": smoke, "run": run, "pick": pick, "score": score,
            "clean": clean}.get(cmd)  # fmt: skip
    if todo is None:
        sys.exit(__doc__)
    todo(*rest)
