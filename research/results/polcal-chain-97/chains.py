# SPDX-License-Identifier: MIT
"""CARACal's polcal strategies 2 and 3 (issue #97) by the snel commands and
by CASA on one simulated MS (research/polcal-chain-97.md):

    python chains.py snel SRC WORK S2|S3 [--defaults]
    CASA_PYTHON chains.py casa SRC WORK S2|S3
    python chains.py score SRC WORK S2|S3 [--defaults]
    python chains.py refusal SRC WORK S3

SRC is `python -m snel.simtruth_ms generate`'s directory. Both sides use
snelkat's K and B tables of the `snel` run. For S3 run `casa` once after the
K and B solves (`snel ... S3 --kb`), as it chooses KCROSS's scan.
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

SRC, WORK, CASE = Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4]
DEFAULTS = "--defaults" in sys.argv
XCAL = 1
CASA_MS = WORK / f"casa-{CASE}.ms"
TAG = f"{CASE}{'-defaults' if DEFAULTS else ''}"
CLIP = 0.9


def ms_source():
    return next(SRC.glob("*.ms"))


def prepare(target):
    """A copy of the MS with the RFI mask flagged and the models written."""
    from snel import core_ms, core_writeback

    shutil.rmtree(target, ignore_errors=True)
    shutil.copytree(ms_source(), target)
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
    with core_writeback.WriteBack(target, stage="chains") as w:
        w.ensure_column("MODEL_DATA")
        w.write("MODEL_DATA", 0, model)
        w.write_flags(0, flag | rfi[..., None])


def config(kb_only, scan):
    primary = [
        {"type": "K", "name": "K", "combine": "scan"},
        {"type": "G", "name": "G", "solint": "int", "preapply": ["K"]},
        {"type": "B", "name": "B", "combine": "scan", "preapply": ["K", "G"]},
    ]
    kb = ["K", "B"]
    clip = {"clip": [-CLIP, CLIP]}
    if CASE == "S3":
        terms = [
            {"type": "Gpol", "name": "G1", "calmode": "ap", "parang": False,
             "solint": "inf", "refantmode": "strict", "smodel": [1, 0, 0, 0],
             "preapply": kb},
            {"type": "KCROSS", "name": "Kc", "scan": scan, "parang": False,
             "refantmode": "strict", "smodel": [1, 0, 1, 0], "preapply": [*kb, "G1"]},
            {"type": "Xf", "name": "X", "poltype": "Xfparang+QU", "combine": "scan",
             "smodel": [1, 0, 0, 0], "preapply": [*kb, "G1", "Kc"]},
            {"type": "Gpol", "name": "G2", "calmode": "ap", "solint": "inf",
             "refantmode": "strict", "qu_from": "X", "preapply": kb},
            {"type": "Df", "name": "D", "poltype": "Dflls", "reference": "none",
             "qu_from": "X", "combine": "scan", "preapply": [*kb, "G2", "Kc", "X"],
             **clip},
        ]  # fmt: skip
    else:
        terms = [
            {"type": "Gpol", "name": "G2", "calmode": "ap", "solint": "inf",
             "preapply": kb},
            {"type": "KCROSS", "name": "Kc", "preapply": [*kb, "G2"]},
            {"type": "Xf", "name": "X", "combine": "scan", "preapply": [*kb, "G2", "Kc"]},
            {"type": "Df", "name": "D", "poltype": "Dflls", "reference": "none",
             "combine": "scan", "preapply": [*kb, "G2", "Kc", "X"], **clip},
        ]  # fmt: skip
    cal = {
        "model": {"source": "column"},
        "refant": json.loads((SRC / "truth.json").read_text())["antenna_names"][0],
        "primary": {"terms": primary},
        "polcal": {"model": {"source": "column"}, "terms": [] if kb_only else terms},
    }
    if not DEFAULTS and not kb_only:
        cal.update({k: True for k in ("gpol_calwt", "kcross_calwt", "df_calwt")})
    tables = kb if kb_only else [*kb, "G2", "Kc", "X", "D"]
    return {
        "version": 1,
        "fields": {"fcal": [0], "xcal": [XCAL], "gcal": [2], "target": [3]},
        "calibrate": cal,
        "apply": {
            "parang": True, "calwt": False,
            "targets": [{"field": ["xcal"], "tables": tables,
                         "interp": (["linear"] * 3 + ["nearest"] * 3)[: len(tables)]}],
        },
    }  # fmt: skip


def snel_side():
    import yaml

    kb_only = "--kb" in sys.argv
    tag = "kb" if kb_only else TAG
    ms = WORK / f"snel-{tag}.ms"
    WORK.mkdir(parents=True, exist_ok=True)
    prepare(ms)
    scan = None
    if CASE == "S3" and not kb_only:
        scan = json.loads((WORK / "casa-S3.json").read_text())["best"]
    path = WORK / f"{tag}.yaml"
    path.write_text(yaml.safe_dump(config(kb_only, scan), sort_keys=False))
    run = WORK / f"run-{tag}"
    shutil.rmtree(run, ignore_errors=True)
    for stage in ("calibrate",) if kb_only else ("calibrate", "apply"):
        subprocess.run(
            [sys.executable, "-m", "snel.core_cli", stage, str(path), str(ms),
             "--run-dir", str(run)], check=True,
        )  # fmt: skip


def refusal():
    """The 0.7.0 recipe's phase-only Gpol: calibrate must fail and say why."""
    import yaml

    raw = yaml.safe_load((WORK / "S3.yaml").read_text())
    for term in raw["calibrate"]["polcal"]["terms"]:
        term.pop("calmode", None)
    path = WORK / "phase-only.yaml"
    path.write_text(yaml.safe_dump(raw, sort_keys=False))
    got = subprocess.run(
        [sys.executable, "-m", "snel.core_cli", "calibrate", str(path),
         str(WORK / "snel-S3.ms"), "--run-dir", str(WORK / "run-phase-only")],
        check=False, capture_output=True, text=True,
    )  # fmt: skip
    print(got.returncode, got.stderr.strip().splitlines()[-1])


def casa_side():
    import casatasks as ct
    import casatools

    tb = casatools.table()
    shutil.rmtree(CASA_MS, ignore_errors=True)
    shutil.copytree(WORK / "snel-kb.ms", CASA_MS)
    vis = str(CASA_MS)
    out = WORK / f"casa-{CASE}"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir()
    kb = [str(WORK / "run-kb" / "calibrate" / k) for k in ("K", "B")]
    lin = ["linear", "linear"]
    ref = json.loads((SRC / "truth.json").read_text())["antenna_names"][0]
    tb.open(f"{vis}/FIELD")
    x = tb.getcol("NAME")[XCAL]
    tb.close()

    def c(name):
        return str(out / name)

    g = {"vis": vis, "field": x, "uvrange": "", "refant": ref, "solint": "inf"}
    d = {"poltype": "Dflls", "combine": "obs,scan", "preavg": 300.0}
    result = {}
    if CASE == "S3":
        ct.gaincal(caltable=c("G1"), gaintype="G", calmode="ap", refantmode="strict",
                   smodel=[1, 0, 0, 0], gaintable=kb, interp=lin, **g)  # fmt: skip
        first = ct.polfromgain(vis=vis, tablein=c("G1"), caltable=c("G1a"))
        tb.open(c("G1"))
        scans, gains = tb.getcol("SCAN_NUMBER"), np.abs(tb.getcol("CPARAM")[:, 0])
        tb.close()
        order = sorted({int(s) for s in scans})
        ratio = [
            float(np.sqrt(np.mean((gains[0, scans == s] / gains[1, scans == s] - 1) ** 2)))
            for s in order
        ]  # fmt: skip
        best = order[int(np.argmin(ratio))]
        ct.gaincal(caltable=c("Kc"), gaintype="KCROSS", refantmode="strict",
                   scan=str(best), smodel=[1, 0, 1, 0], gaintable=[*kb, c("G1")],
                   interp=[*lin, "linear"], **g)  # fmt: skip
        fit = ct.polcal(caltable=c("X"), poltype="Xfparang+QU", combine="scan,obs",
                        preavg=300.0, smodel=[float(v) for v in first[x]["SpwAve"]],
                        gaintable=[*kb, c("G1"), c("Kc")],
                        interp=[*lin, "linear", "nearest"], **g)  # fmt: skip
        model = [float(v) for v in fit[x]["SpwAve"]]
        ct.gaincal(caltable=c("G2"), gaintype="G", calmode="ap", refantmode="strict",
                   parang=True, smodel=model, gaintable=kb, interp=lin, **g)  # fmt: skip
        d["smodel"] = model
        result = {"best": best, "scans": order, "ratio": ratio,
                  "polfromgain": [float(v) for v in first[x]["SpwAve"]],
                  "model": model}  # fmt: skip
    else:
        ct.gaincal(caltable=c("G2"), gaintype="G", calmode="ap", parang=True,
                   gaintable=kb, interp=lin, **g)  # fmt: skip
        ct.gaincal(caltable=c("Kc"), gaintype="KCROSS", parang=True,
                   gaintable=[*kb, c("G2")], interp=[*lin, "linear"], **g)  # fmt: skip
        ct.polcal(caltable=c("X"), poltype="Xf", combine="scan",
                  gaintable=[*kb, c("G2"), c("Kc")],
                  interp=[*lin, "linear", "nearest"], **g)  # fmt: skip
    ct.polcal(caltable=c("D"), gaintable=[*kb, c("G2"), c("Kc"), c("X")],
              interp=[*lin, "linear", "nearest", "nearest"],
              **{**g, "refant": ""}, **d)  # fmt: skip
    ct.flagdata(vis=c("D"), mode="clip", clipminmax=[-CLIP, CLIP],
                datacolumn="CPARAM", flagbackup=False)  # fmt: skip
    ct.applycal(vis=vis, field=x, gaintable=[*kb, *(c(k) for k in ("G2", "Kc", "X", "D"))],
                interp=["linear"] * 3 + ["nearest"] * 3, calwt=False, parang=True,
                flagbackup=False)  # fmt: skip
    result["casa"] = ".".join(str(v) for v in casatools.version())
    (WORK / f"casa-{CASE}.json").write_text(json.dumps(result, indent=1) + "\n")


def _corrected(ms):
    from snel import core_ms

    with core_ms.open_table(ms) as t:
        rows = np.flatnonzero(np.asarray(t.getcol("FIELD_ID")) == XCAL)
        cd = np.asarray(t.getcol("CORRECTED_DATA"))[rows]
        fl = np.asarray(t.getcol("FLAG"))[rows]
        a1, a2 = (np.asarray(t.getcol(k))[rows] for k in ("ANTENNA1", "ANTENNA2"))
    return cd, fl, a1 != a2


def _stats(err):
    return {"median": float(np.median(err)), "p95": float(np.percentile(err, 95)),
            "max": float(err.max()), "n": int(err.size)}  # fmt: skip


def _products(table):
    """`g_p conj(g_q)` per interval over antenna pairs and hands, and flags."""
    g, f = table.params[:, 0], table.flags[:, 0]
    t, a = table.column("TIME"), table.column("ANTENNA1")
    order = np.lexsort((a, t))
    n = len(np.unique(a))
    g, f = g[order].reshape(-1, n, 2), f[order].reshape(-1, n, 2)
    p, q = np.triu_indices(n, 1)
    return g[:, p] * np.conj(g[:, q]), f[:, p] | f[:, q]


def score():
    from snel.formats import caltable

    ours = {k: caltable.read(WORK / f"run-{TAG}" / "calibrate" / k)
            for k in ("G2", "Kc", "X", "D")}  # fmt: skip
    casa = {k: caltable.read(WORK / f"casa-{CASE}" / k) for k in ours}
    truth = np.load(SRC / "truth.npz")
    rows = {}

    def row(name, value, passed):
        rows[name] = {**value, "pass": bool(passed)}

    (pa, fa), (pb, fb) = _products(ours["G2"]), _products(casa["G2"])
    e = _stats((np.abs(pa - pb) / np.abs(pb))[~(fa | fb)])
    e["flags_equal"] = bool(np.array_equal(fa, fb))
    row("Gpol", e, e["median"] <= 7e-4 and e["p95"] <= 3e-3 and e["flags_equal"])
    ka, kb = (np.asarray(t.params).reshape(t.nrows, -1)[:, 0] for t in
              (ours["Kc"], casa["Kc"]))  # fmt: skip
    dk = float(np.abs(ka - kb).max())
    row("KCROSS", {"max_ns": dk, "ns": sorted({round(float(v), 4) for v in ka})},
        dk <= 0.02)  # fmt: skip
    xa, fa, xb, fb = (*(ours["X"].params, ours["X"].flags),
                      *(casa["X"].params, casa["X"].flags))  # fmt: skip
    e = _stats(np.degrees(np.abs(np.angle(xa * np.conj(xb))))[~(fa | fb)])
    e["flags_equal"] = bool(np.array_equal(fa, fb))
    row("Xf_deg", e, e["median"] <= 0.5 and e["p95"] <= 2 and e["flags_equal"])
    da, db = ours["D"], casa["D"]
    e = _stats(np.abs(da.params - db.params)[~(da.flags | db.flags)])
    e["flags_equal"] = bool(np.array_equal(da.flags, db.flags))
    row("Dflls", e, e["median"] <= 1e-3 and e["p95"] <= 5e-3 and e["flags_equal"])
    raw = truth["raw_leakage"]
    rows["leakage_error"] = {
        who: float(np.median(np.abs(t.params - raw[t.column("ANTENNA1")])[~t.flags]))
        for who, t in (("snel", da), ("casa", db))
    }
    (ca, fa, cross), (cb, fb, _) = (_corrected(WORK / f"snel-{TAG}.ms"),
                                    _corrected(CASA_MS))  # fmt: skip
    ca, fa, cb, fb = (v[cross] for v in (ca, fa, cb, fb))
    ok = ~(fa | fb)
    err = np.abs(ca - cb) / np.abs(cb).max(axis=-1, keepdims=True)
    e = _stats(err[ok])
    e["flags_equal"] = bool(np.array_equal(fa, fb))
    row("composite", e, e["median"] <= 7e-4 and e["p95"] <= 3e-3 and e["flags_equal"])
    stokes = truth["calibrator_stokes"][XCAL]
    want = [float(np.mean(stokes[:, k] / stokes[:, 0])) for k in (1, 2)]

    def polarisation(cd, fl):
        v = [np.where(fl[..., k], np.nan, cd[..., k]) for k in range(4)]
        i = np.nanmean((v[0] + v[3]).real) / 2
        return [float(np.nanmean((v[0] - v[3]).real) / 2 / i),
                float(np.nanmean((v[1] + v[2]).real) / 2 / i),
                float(np.nanmean((v[1] - v[2]).imag) / 2 / i)]  # fmt: skip

    pa, pb = polarisation(ca, fa), polarisation(cb, fb)
    off = max(abs(pa[k] - want[k]) for k in (0, 1))
    row("truth", {"q_u": want, "snel_q_u_v": pa, "casa_q_u_v": pb, "max": off},
        off <= 1e-3)  # fmt: skip
    if CASE == "S3":
        ours_qu = np.asarray(ours["X"].keywords["QU"]["QU"], float).ravel()[:2]
        casa_qu = np.asarray(casa["X"].keywords["QU"]["QU"], float).ravel()[:2]
        d = float(np.abs(ours_qu - casa_qu).max())
        row("Q_U", {"snel": ours_qu.tolist(), "casa": casa_qu.tolist(), "max": d},
            d <= 1e-3)  # fmt: skip
    rows["pass"] = all(v["pass"] for v in rows.values() if "pass" in v)
    name = WORK / f"score-{TAG}.json"
    name.write_text(json.dumps(rows, indent=1) + "\n")
    print(json.dumps(rows, indent=1))


{"snel": snel_side, "casa": casa_side, "score": score, "refusal": refusal}[
    sys.argv[1]
]()
