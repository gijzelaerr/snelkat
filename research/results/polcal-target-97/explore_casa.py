# SPDX-License-Identifier: MIT
# Exploratory, as run on 2026-12-27; needs part A's S3 run in W and Gg's folder O.
import json
import shutil
from pathlib import Path

import casatasks as ct
import casatools
import numpy as np

W = "/tmp/s97/g3/"
O = "/tmp/s97/xy/"
r = json.loads(Path(W + "casa-S3.json").read_text())
kb = [W + "run-kb/calibrate/" + k for k in "KB"]
vis = W + "casa-S3.ms"
tb = casatools.table()
tb.open(vis + "/FIELD")
N = list(tb.getcol("NAME"))
tb.close()
g = {"vis": vis, "refant": "m000", "solint": "inf", "gaintype": "G"}


def rm(n):
    shutil.rmtree(O + n, ignore_errors=True)
    return O + n


ct.gaincal(
    caltable=rm("Gg"),
    field=N[2],
    calmode="ap",
    refantmode="strict",
    gaintable=kb,
    interp=["linear"] * 2,
    **g,
)
base = kb + [O + "Gg"]
bi = ["linear"] * 3
S = {"refantmode": "strict"}
f = N[1]
ct.gaincal(
    caltable=rm("c1"),
    field=f,
    calmode="ap",
    smodel=[1, 0, 0, 0],
    gaintable=base,
    interp=bi,
    **S,
    **g,
)
ct.gaincal(
    caltable=rm("cK"),
    field=f,
    scan=str(r["best"]),
    smodel=[1, 0, 1, 0],
    refantmode="strict",
    vis=vis,
    refant="m000",
    solint="inf",
    gaintype="KCROSS",
    gaintable=base + [O + "c1"],
    interp=bi + ["linear"],
)
fit = ct.polcal(
    vis=vis,
    caltable=rm("cX"),
    field=f,
    refant="m000",
    solint="inf",
    poltype="Xfparang+QU",
    combine="scan,obs",
    preavg=300.0,
    smodel=r["polfromgain"],
    gaintable=base + [O + "c1", O + "cK"],
    interp=bi + ["linear", "nearest"],
)
m = [float(v) for v in fit[f]["SpwAve"]]
print("model", m, r["model"])
ct.gaincal(
    caltable=rm("c2"),
    field=f,
    calmode="ap",
    parang=True,
    smodel=m,
    gaintable=base,
    interp=bi,
    **S,
    **g,
)
ct.polcal(
    vis=vis,
    caltable=rm("cD"),
    field=f,
    refant="",
    solint="inf",
    poltype="Dflls",
    combine="obs,scan",
    preavg=300.0,
    smodel=m,
    gaintable=base + [O + k for k in ("c2", "cK", "cX")],
    interp=bi + ["linear", "nearest", "nearest"],
)
ct.gaincal(
    caltable=rm("cA"),
    field=f,
    calmode="a",
    solnorm=True,
    combine="scan,obs",
    parang=True,
    smodel=m,
    gaintable=base + [O + k for k in ("cK", "cX", "cD")],
    interp=bi + ["nearest"] * 3,
    **S,
    **g,
)


def get(n):
    tb.open(O + n)
    a = tb.getcol("CPARAM")[:, 0]
    tb.close()
    return a


g2 = get("c2").reshape(2, -1, 16)
a = np.abs(get("cA"))
p = np.abs(g2)
xy = a[0] / a[1]
r2 = p[0] / p[1]
np.set_printoptions(precision=4, suppress=True, linewidth=160)
print(
    "residual phase (deg) after gcal gains, max",
    np.degrees(np.abs(np.angle(g2 / g2[:, :, :1]))).max(),
    "scan to scan rms",
    np.degrees(np.angle(g2 / g2[:, :1])).std(),
)
print("X/Y scans", r2.mean(0))
print("X/Y Gxyamp", xy)
e = abs(xy / r2.mean(0) - 1)
print("err median", np.median(e), "max", e.max(), "scan scatter", r2.std(0).max())
print("amplitudes Gxyamp", a)
am = p.mean(1)
am = am / np.sqrt((am**2).mean())
print("mean scan amps normed", am, "err", abs(a / am - 1).max())
print("--- phase first")
ct.gaincal(
    caltable=rm("cP"),
    field=f,
    calmode="p",
    parang=True,
    smodel=m,
    gaintable=base,
    interp=bi,
    **S,
    **g,
)
for sn in (True, False):
    ct.gaincal(
        caltable=rm("cA2"),
        field=f,
        calmode="a",
        solnorm=sn,
        combine="scan,obs",
        parang=True,
        smodel=m,
        gaintable=base + [O + k for k in ("cP", "cK", "cX", "cD")],
        interp=bi + ["linear"] + ["nearest"] * 3,
        **S,
        **g,
    )
    a = np.abs(get("cA2"))
    xy = a[0] / a[1]
    e = abs(xy / r2.mean(0) - 1)
    print(
        "solnorm",
        sn,
        "X/Y err median",
        np.median(e),
        "max",
        e.max(),
        "amp err",
        abs(a / np.sqrt((a**2).mean()) / am - 1).max(),
        "rms",
        np.sqrt((a**2).mean()),
    )
