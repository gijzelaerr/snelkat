# SPDX-License-Identifier: MIT
"""CARACal's X/Y amplitude table for targets (issue #97, part B) by the snel
commands and by CASA on one simulated MS (research/polcal-target-97.md):

    python target.py kb SRC WORK
    CASA_PYTHON target.py casa SRC WORK
    python target.py snel SRC WORK
    python target.py score SRC WORK

SRC is `python -m snel.simtruth_ms generate`'s directory. Both sides use the K
and B tables and the gain calibrator's gains (Gg) of the `kb` run. Table C is
CARACal's call, P the same with a phase-only Gpol (Gxyphase) before it."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

ACTION, SRC, WORK = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
XCAL, GCAL, TARGET = 1, 2, 3
CLIP = 0.9
BASE = ["K", "B", "Gg"]
CASA_MS = WORK / "casa.ms"
OUT = WORK / "casa"
LIMITS = {"i_to_q": 1e-3, "i": 1e-2}


def refant():
    return json.loads((SRC / "truth.json").read_text())["antenna_names"][0]


def prepare(target):
    """A copy of the MS with the RFI mask flagged and the models written."""
    from snel import core_ms, core_writeback

    shutil.rmtree(target, ignore_errors=True)
    shutil.copytree(next(SRC.glob("*.ms")), target)
    truth = np.load(SRC / "truth.npz")
    mask = np.load(next(SRC.glob("*.rfi_mask.npz")))
    nchan = len(truth["freq_hz"])
    rfi = np.unpackbits(mask["any"], axis=1)[:, :nchan].astype(bool)
    with core_ms.open_table(target) as t:
        field = np.asarray(t.getcol("FIELD_ID"))
        flag = np.asarray(t.getcol("FLAG"))
    s = truth["calibrator_stokes"][field]
    s[field > XCAL, :, 0] = 1.0
    i, q, u, v = np.moveaxis(s, -1, 0)
    model = np.stack([i + q, u + 1j * v, u - 1j * v, i - q], -1).astype(np.complex64)
    with core_writeback.WriteBack(target, stage="target") as w:
        w.ensure_column("MODEL_DATA")
        w.write("MODEL_DATA", 0, model)
        w.write_flags(0, flag | rfi[..., None])


def config(polcal):
    kb = ["K", "B"]
    strict = {"solint": "inf", "refantmode": "strict"}
    pol = [*BASE, "Kc", "X", "D"]
    terms = [
        {"type": "Gpol", "name": "G1", "calmode": "ap", "parang": False, **strict,
         "smodel": [1, 0, 0, 0], "preapply": BASE},
        {"type": "KCROSS", "name": "Kc", "scan_from": "G1", "parang": False,
         "refantmode": "strict", "smodel": [1, 0, 1, 0], "preapply": [*BASE, "G1"]},
        {"type": "Xf", "name": "X", "poltype": "Xfparang+QU", "combine": "scan",
         "smodel": [1, 0, 0, 0], "preapply": [*BASE, "G1", "Kc"]},
        {"type": "Gpol", "name": "G2", "calmode": "ap", **strict, "qu_from": "X",
         "preapply": BASE},
        {"type": "Df", "name": "D", "poltype": "Dflls", "reference": "none",
         "qu_from": "X", "combine": "scan", "clip": [-CLIP, CLIP],
         "preapply": [*BASE, "G2", "Kc", "X"]},
        {"type": "Gpol", "name": "C", "calmode": "a", "solnorm": True, **strict,
         "combine": "scan", "qu_from": "X", "preapply": pol},
        {"type": "Gpol", "name": "Gxyphase", "calmode": "p", **strict,
         "qu_from": "X", "preapply": BASE},
        {"type": "Gpol", "name": "P", "calmode": "a", "solnorm": True, **strict,
         "combine": "scan", "qu_from": "X", "preapply": [*pol, "Gxyphase"]},
    ]  # fmt: skip
    cal = {
        "model": {"source": "column"},
        "refant": refant(),
        "primary": {"terms": [
            {"type": "K", "name": "K", "combine": "scan"},
            {"type": "G", "name": "G", "solint": "int", "preapply": ["K"]},
            {"type": "B", "name": "B", "combine": "scan", "preapply": ["K", "G"]},
        ]},
        "secondary": {"terms": [
            {"type": "G", "name": "Gg", "calmode": "ap", **strict, "preapply": kb},
        ]},
    }  # fmt: skip
    if polcal:
        cal["polcal"] = {"model": {"source": "column"}, "terms": terms}
        cal.update({k: True for k in ("gpol_calwt", "kcross_calwt", "df_calwt")})
    fields = {"fcal": [0], "xcal": [XCAL], "gcal": [GCAL], "target": [TARGET]}
    return {"version": 1, "fields": fields, "calibrate": cal}


def snel(stage, path, ms, run, *more):
    subprocess.run(
        [sys.executable, "-m", "snel.core_cli", stage, str(path), str(ms),
         "--run-dir", str(run), *more], check=True,
    )  # fmt: skip


def corrected(ms):
    from snel import core_ms

    with core_ms.open_table(ms) as t:
        rows = np.flatnonzero(np.asarray(t.getcol("FIELD_ID")) == TARGET)
        cd = np.asarray(t.getcol("CORRECTED_DATA"))[rows]
        fl = np.asarray(t.getcol("FLAG"))[rows]
        a1, a2 = (np.asarray(t.getcol(k))[rows] for k in ("ANTENNA1", "ANTENNA2"))
    return cd[a1 != a2], fl[a1 != a2]


def applied(name):
    z = np.load(WORK / f"apply-{name}.npz")
    return z["cd"], z["fl"]


def snel_side(polcal=True):
    import yaml

    WORK.mkdir(parents=True, exist_ok=True)
    tag = "snel" if polcal else "kb"
    ms, run = WORK / f"{tag}.ms", WORK / f"run-{tag}"
    prepare(ms)
    shutil.rmtree(run, ignore_errors=True)
    path = WORK / f"{tag}.yaml"
    raw = config(polcal)
    path.write_text(yaml.safe_dump(raw, sort_keys=False))
    snel("calibrate", path, ms, run)
    for name in ("C", "P", None) if polcal else ():
        tables = [*BASE, *([name] if name else []), "Kc", "X", "D"]
        interp = ["linear"] * (len(tables) - 3) + ["nearest"] * 3
        raw["apply"] = {"parang": True, "calwt": False, "targets": [
            {"field": ["target"], "tables": tables, "interp": interp}]}  # fmt: skip
        path = WORK / f"apply-{name}.yaml"
        path.write_text(yaml.safe_dump(raw, sort_keys=False))
        snel("apply", path, ms, run, "--force")
        cd, fl = corrected(ms)
        np.savez(WORK / f"apply-{name}.npz", cd=cd, fl=fl)


def casa_side():
    import casatasks as ct
    import casatools

    tb = casatools.table()
    for p in (CASA_MS, OUT):
        shutil.rmtree(p, ignore_errors=True)
    shutil.copytree(WORK / "kb.ms", CASA_MS)
    OUT.mkdir()
    vis = str(CASA_MS)
    base = [str(WORK / "run-kb" / "calibrate" / k) for k in BASE]
    lin = ["linear"] * 3
    tb.open(f"{vis}/FIELD")
    names = list(tb.getcol("NAME"))
    tb.close()
    x = names[XCAL]

    def c(name):
        return str(OUT / name)

    g = {"vis": vis, "field": x, "uvrange": "", "refant": refant(), "solint": "inf"}
    strict = {"gaintype": "G", "refantmode": "strict"}
    ct.gaincal(caltable=c("G1"), calmode="ap", smodel=[1, 0, 0, 0], gaintable=base,
               interp=lin, **strict, **g)  # fmt: skip
    first = ct.polfromgain(vis=vis, tablein=c("G1"), caltable=c("G1a"))
    tb.open(c("G1"))
    scans, gains = tb.getcol("SCAN_NUMBER"), np.abs(tb.getcol("CPARAM")[:, 0])
    tb.close()
    order = sorted({int(s) for s in scans})
    ratio = [
        float(np.sqrt(np.mean((gains[0, scans == s] / gains[1, scans == s] - 1) ** 2)))
        for s in order
    ]
    best = order[int(np.argmin(ratio))]
    ct.gaincal(caltable=c("Kc"), gaintype="KCROSS", refantmode="strict",
               scan=str(best), smodel=[1, 0, 1, 0], gaintable=[*base, c("G1")],
               interp=[*lin, "linear"], **g)  # fmt: skip
    fit = ct.polcal(caltable=c("X"), poltype="Xfparang+QU", combine="scan,obs",
                    preavg=300.0, smodel=[float(v) for v in first[x]["SpwAve"]],
                    gaintable=[*base, c("G1"), c("Kc")],
                    interp=[*lin, "linear", "nearest"], **g)  # fmt: skip
    model = [float(v) for v in fit[x]["SpwAve"]]
    own = {"smodel": model, "parang": True, **strict, **g}
    ct.gaincal(caltable=c("G2"), calmode="ap", gaintable=base, interp=lin, **own)
    ct.polcal(caltable=c("D"), poltype="Dflls", combine="obs,scan", preavg=300.0,
              smodel=model, gaintable=[*base, c("G2"), c("Kc"), c("X")],
              interp=[*lin, "linear", "nearest", "nearest"],
              **{**g, "refant": ""})  # fmt: skip
    ct.flagdata(vis=c("D"), mode="clip", clipminmax=[-CLIP, CLIP],
                datacolumn="CPARAM", flagbackup=False)  # fmt: skip
    pol, near = [c("Kc"), c("X"), c("D")], ["nearest"] * 3
    amp = {"calmode": "a", "solnorm": True, "combine": "scan,obs"}
    ct.gaincal(caltable=c("C"), gaintable=[*base, *pol], interp=[*lin, *near],
               **amp, **own)  # fmt: skip
    ct.gaincal(caltable=c("Gxyphase"), calmode="p", gaintable=base, interp=lin, **own)
    ct.gaincal(caltable=c("P"), gaintable=[*base, *pol, c("Gxyphase")],
               interp=[*lin, *near, "linear"], **amp, **own)  # fmt: skip
    for name in ("C", "P"):
        one = str(WORK / f"casa-apply-{name}.ms")
        shutil.rmtree(one, ignore_errors=True)
        shutil.copytree(vis, one)
        ct.applycal(vis=one, field=names[TARGET], gaintable=[*base, c(name), *pol],
                    interp=[*lin, "linear", *near], calwt=False, parang=True,
                    flagbackup=False)  # fmt: skip
    (WORK / "casa.json").write_text(json.dumps({
        "best": best, "scans": order, "ratio": ratio, "model": model,
        "casa": ".".join(str(v) for v in casatools.version())}, indent=1) + "\n")  # fmt: skip


def amplitudes(table):
    """`(antenna, hand)`, NaN flagged, of a table with one interval."""
    a = np.full((table.column("ANTENNA1").max() + 1, 2), np.nan)
    value = np.where(table.flags[:, 0], np.nan, table.params[:, 0])
    a[table.column("ANTENNA1")] = np.abs(value)
    return a


def normed(a):
    return a / np.sqrt(np.nanmean(a**2))


def errors(a, b):
    """Section 3, item 3 of the note for tables `a` over `b`."""
    r = a / b
    p, q = np.triu_indices(len(r), 1)
    e = 1 / (r[p] * r[q]) - 1
    ok = np.isfinite(e).all(1)
    e = e[ok]
    return {"i_to_q": float(np.abs(e[:, 0] - e[:, 1]).max() / 2),
            "i": float(np.abs(e[:, 0] + e[:, 1]).max() / 2),
            "baselines": int(ok.sum()), "support": float(ok.mean())}  # fmt: skip


def left_on_xcal():
    """The true amplitudes of K, B and G over the tables pre-applied to xcal,
    averaged over the unflagged channels of B: (antenna, hand)."""
    from snel.formats import caltable

    truth = np.load(SRC / "truth.npz")
    run = WORK / "run-kb" / "calibrate"
    b, gg = caltable.read(run / "B"), caltable.read(run / "Gg")
    nant = b.column("ANTENNA1").max() + 1
    g = np.where(gg.flags[:, 0], np.nan, np.abs(gg.params[:, 0]))
    ant = gg.column("ANTENNA1")
    gmean = np.stack([np.nanmean(g[ant == a], 0) for a in range(nant)])
    bt = np.where(b.flags, np.nan, np.abs(b.params))[np.argsort(b.column("ANTENNA1"))]
    gain = np.abs(truth["raw_gain"][truth["field"] == XCAL]).mean(0)
    true = gain[:, None, :] * np.abs(truth["raw_bandpass"])
    return np.nanmean(true / bt, 1) / gmean


def stats(err):
    return {"median": float(np.median(err)), "p95": float(np.percentile(err, 95)),
            "max": float(err.max()), "n": int(err.size)}  # fmt: skip


def score():
    from snel.formats import caltable

    tables = WORK / "run-snel" / "calibrate"
    ours = {k: caltable.read(tables / k) for k in ("Kc", "C", "P")}
    casa = {k: caltable.read(OUT / k) for k in ours}
    summary = json.loads((tables / "summary.json").read_text())
    steps = {s["name"]: s for s in find_steps(summary)}
    told = json.loads((WORK / "casa.json").read_text())
    rows = {}

    def row(name, value, passed):
        rows[name] = {**value, "pass": bool(passed)}

    amp = {}
    for k in ("C", "P"):
        a, b = amp[k] = amplitudes(ours[k]), amplitudes(casa[k])
        e = stats(np.abs(a / b - 1)[np.isfinite(a) & np.isfinite(b)])
        e["flags_equal"] = bool(np.array_equal(ours[k].flags, casa[k].flags))
        row(f"table {k}", e,
            e["median"] <= 7e-4 and e["p95"] <= 3e-3 and e["flags_equal"])  # fmt: skip
        rms = abs(float(np.sqrt(np.nanmean(a**2))) - 1)
        row(f"solnorm {k}", {"rms_minus_1": rms}, rms <= 1e-6)
        top = float(np.abs(np.angle(ours[k].params[~ours[k].flags])).max())
        row(f"phase {k}", {"max": top}, top == 0)
    record = {k: steps[k]["solutions"][0]["scan_phase_loss"] for k in ("C", "P")}
    scan = steps["Kc"]["solutions"][0]
    row("KCROSS scan", {"snel": scan["scan"], "casa": told["best"]},
        scan["scan"] == told["best"])  # fmt: skip
    for k in ("C", "P"):
        ca, fa = applied(k)
        cb, fb = corrected(WORK / f"casa-apply-{k}.ms")
        ok = ~(fa | fb)
        err = np.abs(ca - cb) / np.abs(cb).max(axis=-1, keepdims=True)
        e = stats(err[ok])
        e["flags_equal"] = bool(np.array_equal(fa, fb))
        row(f"target {k}", e,
            e["median"] <= 7e-4 and e["p95"] <= 3e-3 and e["flags_equal"])  # fmt: skip
    truth = normed(left_on_xcal())
    e = errors(amp["P"][0], truth)
    row("P against the truth", e, e["i_to_q"] <= LIMITS["i_to_q"]
        and e["i"] <= LIMITS["i"] and e["support"] >= 0.9)  # fmt: skip
    rows["reported: C against the truth"] = errors(amp["C"][0], truth)
    measured = errors(amp["C"][1], amp["P"][1])
    ratio = np.array(list(record["C"]["ratio"].values()), float)
    off = np.abs(ratio - amp["C"][1] / amp["P"][1])
    row("predicted loss per antenna",
        {"max": float(np.nanmax(off)), "n": int(np.isfinite(off).sum()),
         "support": float(np.isfinite(off).mean())},
        np.nanmax(off) <= 1e-3 and np.isfinite(off).mean() >= 0.9)  # fmt: skip
    keys = ("i_to_q", "i")
    row("predicted loss per baseline",
        {"record": {k: record["C"][k] for k in keys}, "casa": measured},
        all(abs(record["C"][k] - measured[k]) <= 1e-3 for k in keys))  # fmt: skip
    warned = {k: bool(steps[k].get("warnings")) for k in ("C", "P")}
    near = any(abs(measured[k] - LIMITS[k]) <= 1e-3 for k in keys)
    should = any(measured[k] > LIMITS[k] for k in keys)
    row("warning", {**warned, "should": should, "near": near},
        not warned["P"] and (near or warned["C"] == should))  # fmt: skip
    rows["reported: record of P"] = {k: record["P"][k] for k in keys}
    for k in ("None", "C", "P"):
        cd, fl = applied(k)
        xx, yy = (np.where(fl[..., h], np.nan, cd[..., h]) for h in (0, 3))
        q = float(np.nanmean((xx - yy).real) / np.nanmean((xx + yy).real))
        rows[f"reported: target Q over I, table {k}"] = q
    rows["casa"] = told["casa"]
    rows["pass"] = all(v["pass"] for v in rows.values()
                       if isinstance(v, dict) and "pass" in v)  # fmt: skip
    (WORK / "score.json").write_text(json.dumps(rows, indent=1) + "\n")
    print(json.dumps(rows, indent=1))


def find_steps(summary):
    if isinstance(summary, dict):
        if isinstance(summary.get("steps"), list):
            return summary["steps"]
        for v in summary.values():
            got = find_steps(v)
            if got:
                return got
    return []


{"kb": lambda: snel_side(polcal=False), "snel": snel_side, "casa": casa_side,
 "score": score}[ACTION]()  # fmt: skip
