#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Issue #395 on a real block (research/real-data-checks.md, part B), without
visibilities: the archive's `.rdb` alone holds SDP's solutions.

    python real395.py RDB MS WORK --scans 1,2 [--dumps 3] [--own CONFIG.json]

1. Copies the rows of `--dumps` evenly spread times of each scan of MS (read
   only) into WORK/unit.ms, with DATA = 1 and FLAG false.
2. Parity: `snel sdp-cal` writes SDP's tables for it and `snel.applycal`
   applies them. CORRECTED_DATA is then the correction itself, compared cell by
   cell with katdal's own (`katdal.applycal.calc_correction`).
3. With `--own`, snelkat's own K, G and B are applied to the same unit rows,
   and the two antenna gains are compared per antenna and hand, on baselines to
   the reference antenna: the delay between them, the phase scatter left after
   that delay and a constant, and the amplitude ratio. CONFIG.json holds
   `applycal`'s arguments: {"gaintable": [...], "gainfield": [...],
   "interp": [...], "refant": "m000"}.

JSON on stdout.
"""

import argparse
import json
import shutil
from pathlib import Path

import katdal
import numpy as np
from casacore.tables import table, taql
from snel import applycal, core_ms, sdp_cal
from snel.meerkat import mjd_seconds

DROP = ("CORRECTED_DATA", "MODEL_DATA", "WEIGHT_SPECTRUM", "SIGMA_SPECTRUM",
        "FLAG_CATEGORY", "FLAG_D")  # fmt: skip


def unit_ms(ms, out, scans, dumps):
    if out.exists():
        raise SystemExit(f"{out} exists; choose another WORK")
    src = table(str(ms), ack=False)
    times = []
    for s in scans:
        t = np.unique(src.query(f"SCAN_NUMBER=={s}", columns="TIME").getcol("TIME"))
        times += t[np.linspace(0, len(t) - 1, min(dumps, len(t)), dtype=int)].tolist()
    cols = ",".join(c for c in src.colnames() if c not in DROP)
    pick = " or ".join(f"abs(TIME-{t!r})<0.01" for t in times)
    sel = taql(f"select {cols} from $src where {pick}")
    sel.copy(str(out), deep=True, valuecopy=True).close()
    with table(str(out), readonly=False, ack=False) as t:
        for r in range(0, t.nrows(), 5000):
            n = min(5000, t.nrows() - r)
            t.putcol("DATA", np.ones_like(t.getcol("DATA", r, n)), r, n)
            t.putcol("FLAG", np.zeros_like(t.getcol("FLAG", r, n)), r, n)
            t.putcol("FLAG_ROW", np.zeros(n, bool), r, n)
    return len(times)


def read(ms):
    with core_ms.open_table(str(ms)) as t:
        return {c: np.asarray(t.getcol(c)) for c in
                ("CORRECTED_DATA", "FLAG", "ANTENNA1", "ANTENNA2", "TIME")}  # fmt: skip


def katdal_correction(ds, ms, got, stream="l1"):
    """katdal's correction for every row, channel and correlation of `got`."""
    from katdal.applycal import calc_correction

    names, ms_freqs = sdp_cal._ms_meta(ms)
    freqs = np.asarray(ds.spectral_windows[0].channel_freqs, float)
    channels = sdp_cal.channel_index(freqs, ms_freqs)
    ds.select(reset="TFB")
    stamps = mjd_seconds(ds.timestamps)
    products = [f"{stream}.{p}" for p in "KBG"
                if f"Calibration/Products/{stream}/{p}" in ds.sensor]  # fmt: skip
    pairs = sorted(set(zip(got["ANTENNA1"].tolist(), got["ANTENNA2"].tolist())))
    corrprods = [
        (names[a] + p, names[b] + q) for a, b in pairs for p in "hv" for q in "hv"
    ]
    chunks = ((1,) * len(stamps), (len(freqs),), (len(corrprods),))
    used, corr = calc_correction(
        chunks, ds.sensor, corrprods, products, freqs,
        {stream: sdp_cal._cal_freqs(ds, stream, freqs)},
    )  # fmt: skip
    out = np.empty(got["CORRECTED_DATA"].shape, np.complex64)
    where = {p: i for i, p in enumerate(pairs)}
    base = np.array([where[p] for p in zip(got["ANTENNA1"], got["ANTENNA2"])])
    for t in np.unique(got["TIME"]):
        d = int(np.argmin(np.abs(stamps - t)))
        if abs(stamps[d] - t) > 0.5:
            raise SystemExit(f"MS time {t} is {stamps[d] - t:.3f} s from any dump")
        c = np.asarray(corr[d].compute(scheduler="synchronous"))[channels]
        rows = np.flatnonzero(got["TIME"] == t)
        c = c.reshape(len(channels), len(pairs), 4)
        out[rows] = np.moveaxis(c[:, base[rows]], 0, 1)
    return used, out


def parity(got, ref):
    ok = ~got["FLAG"] & np.isfinite(ref) & (ref != 0)
    rel = np.abs(got["CORRECTED_DATA"][ok] - ref[ok]) / np.abs(ref[ok])
    q = np.percentile(rel, (50, 99, 99.9, 100)).tolist() if rel.size else None
    return {
        "cells": int(ok.size), "compared": int(ok.sum()),
        "snel_flagged": int(got["FLAG"].sum()),
        "katdal_invalid": int((~np.isfinite(ref)).sum()),
        "rel_error_p50_p99_p999_max": q,
        "above_1e-5": int((rel > 1e-5).sum()),
    }  # fmt: skip


def antenna_gains(got, ref):
    """{(time, antenna): (chan, 2)} corrections relative to antenna `ref`."""
    out = {}
    d = np.where(got["FLAG"], np.nan, got["CORRECTED_DATA"])
    for i, (a, b, t) in enumerate(zip(got["ANTENNA1"], got["ANTENNA2"], got["TIME"])):
        if a == b or ref not in (a, b):
            continue
        g = d[i][:, [0, 3]]
        out[float(t), int(b if a == ref else a)] = g.conj() if a == ref else g
    return out


def own_against_sdp(own, sdp, names, freqs):
    rows = []
    for key in sorted(set(own) & set(sdp)):
        for h in range(2):
            r = own[key][:, h] / sdp[key][:, h]
            ok = np.isfinite(r)
            if ok.sum() < 16:
                continue
            u = np.where(ok, r / np.abs(np.where(ok, r, 1)), 0)
            n = 16 * len(u)
            peak = int(np.argmax(np.abs(np.fft.fft(u, n))))
            tau = np.fft.fftfreq(n, freqs[1] - freqs[0])[peak]
            left = u[ok] * np.exp(-2j * np.pi * tau * (freqs[ok] - freqs[0]))
            ph = np.degrees(np.angle(left * np.conj(left.mean())))
            amp = np.abs(r[ok])
            rows.append({
                "time": key[0], "antenna": names[key[1]], "hand": "hv"[h],
                "channels": int(ok.sum()), "delay_ns": float(tau * 1e9),
                "phase_rms_deg": float(np.sqrt(np.mean(ph**2))),
                "amp_ratio": float(np.median(amp)),
                "amp_scatter": float(1.4826 * np.median(np.abs(amp / np.median(amp) - 1))),
            })  # fmt: skip
    q = {k: np.percentile([abs(r[k]) for r in rows], (50, 95, 100)).tolist()
         for k in ("delay_ns", "phase_rms_deg", "amp_ratio", "amp_scatter")} if rows else {}  # fmt: skip
    return {"n": len(rows), "p50_p95_max": q, "rows": rows}


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("rdb")
    p.add_argument("ms", type=Path)
    p.add_argument("work", type=Path)
    p.add_argument("--scans", required=True)
    p.add_argument("--dumps", type=int, default=3)
    p.add_argument("--own", type=Path)
    a = p.parse_args()
    a.work.mkdir(parents=True, exist_ok=True)
    unit = a.work / "unit.ms"
    n = unit_ms(a.ms, unit, [int(s) for s in a.scans.split(",")], a.dumps)
    # no chunk store: only the solutions are read, so no archive access
    ds = katdal.open(a.rdb, chunk_store=None)
    tables, summary = sdp_cal.solutions(ds, unit)
    sdp_cal.write(tables, summary, a.work / "sdp")
    applycal.applycal(unit, list(tables.values()), interp=["linear"] * len(tables))
    got = read(unit)
    used, ref = katdal_correction(ds, unit, got)
    rec = {
        "rdb": Path(a.rdb).name, "ms": str(a.ms), "times": n, "products": used,
        "missing_inputs": summary["missing_inputs"], "parity": parity(got, ref),
    }  # fmt: skip
    if a.own:
        cfg = json.loads(a.own.read_text(encoding="utf-8"))
        names, freqs = sdp_cal._ms_meta(unit)
        mine = a.work / "own.ms"
        shutil.copytree(unit, mine)
        ref_ant = names.index(cfg.pop("refant"))
        applycal.applycal(mine, cfg.pop("gaintable"), **cfg)
        rec["own_against_sdp"] = own_against_sdp(
            antenna_gains(read(mine), ref_ant),
            antenna_gains(got, ref_ant),
            names,
            freqs,
        )
    print(json.dumps(rec, indent=1))


if __name__ == "__main__":
    main()
