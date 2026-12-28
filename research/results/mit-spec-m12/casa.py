# SPDX-License-Identifier: MIT
"""M12. Run with the isolated CASA interpreter. Only stdout is needed."""

import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np


def out(*values):
    print("M12", *values, flush=True)


def fixture():
    # Synthetic CAL scan. Base position and orientation follow the W2 fixture.
    sim = ct.simulator()
    names = [f"m{i:03d}" for i in range(6)]
    xyz = np.array([5109224., 2006790., -3239100.]) + (
        150 * np.array([0., 2., -3., 4., -5., 6.])[:, None] * [1., .5, .2]
    )
    me = ct.measures()
    sim.open("cal.ms")
    try:
        sim.setconfig(telescopename="MeerKAT", x=xyz[:, 0], y=xyz[:, 1], z=xyz[:, 2],
                      dishdiameter=[13.5]*6, mount=["alt-az"]*6, antname=names,
                      coordsystem="global")
        sim.setspwindow(spwname="L", freq="1.4GHz", deltafreq="1MHz",
                         freqresolution="1MHz", nchannels=4, stokes="XX XY YX YY")
        sim.setfeed(mode="perfect X Y")
        sim.setfield(sourcename="CAL", sourcedirection=me.direction("J2000", "0rad", "-1rad"))
        sim.setlimits(shadowlimit=0.001, elevationlimit="-90deg")
        sim.setauto(autocorrwt=0.)
        sim.settimes(integrationtime="10s", usehourangle=False,
                     referencetime=me.epoch("UTC", "2020/01/01/00:00:00"))
        sim.observe(sourcename="CAL", spwname="L", starttime="0s", stoptime="60s")
    finally:
        sim.close()
    tb = ct.table()
    tb.open("cal.ms")
    try:
        a, b = tb.getcol("ANTENNA1"), tb.getcol("ANTENNA2")
        _, t = np.unique(tb.getcol("TIME"), return_inverse=True)
        out("fixture", tb.getcol("DATA").shape, np.bincount(t))
    finally:
        tb.close()
    return a, b, t


def populate(case):
    a, b, t = rows
    d = np.zeros((4, 4, len(t)), np.complex64)
    f = np.zeros(d.shape, bool)
    w = np.ones((4, len(t)), np.float32)
    bad = np.zeros(len(t), bool)
    phi = np.deg2rad((a-b)*(7 + 3*t))
    d[0] = np.exp(1j*phi)
    d[3] = np.exp(1.3j*phi)
    if case == "noise":
        rng = np.random.default_rng(120275)
        d += .12*(rng.normal(size=d.shape) + 1j*rng.normal(size=d.shape))
    if case in ("drop", "exhaust"):
        second = 1 if case == "drop" else 5
        bad = ((t >= 1) & (t <= 3) & ((a == 0) | (b == 0))) | (
            (t == 2) & ((a == second) | (b == second)))
    if case == "gap":
        bad = (t == 2) | ((t == 1) & ((a == 0) | (b == 0)))
    if case == "start":
        bad = (t == 0) & ((a == 0) | (b == 0))
    if case == "disjoint":
        bad = ((t == 0) & (b >= 3)) | ((t == 1) & (a < 3))
    if case == "graph":
        # Complete, one edge, path, triangle with tail, K4 with tail, complete.
        path = b == a+1
        bad = ((t == 1) & ~((a == 0) & (b == 1))) | ((t == 2) & ~path)
        bad |= ((t == 3) & ~(path | (b <= 2))) | ((t == 4) & ~(path | (b <= 3)))
    if case == "chan":
        f[:, 0, (b == 5) & (a != 0)] = True
    if case == "cells":
        edge = (a == 0) & (b == 1)
        f[1, :, edge & (t == 1)] = True
        f[3, :, edge & (t == 2)] = True
        d[0, :, edge & (t == 3)] = 0
        w[3, edge & (t == 4)] = 0
        f[:, 1:, edge & (t == 5)] = True
    if case == "partial":
        f[:, 0, ((a == 0) | (b == 0)) & (t == 1)] = True
    f[:, :, bad] = True
    tb = ct.table()
    tb.open("cal.ms", nomodify=False)
    try:
        for col, value in [("FLAG", f), ("FLAG_ROW", bad), ("DATA", d),
                           ("WEIGHT", w), ("SIGMA", np.ones_like(w))]:
            tb.putcol(col, value)
        if "WEIGHT_SPECTRUM" in tb.colnames():
            tb.putcol("WEIGHT_SPECTRUM", np.repeat(w[:, None], 4, axis=1))
    finally:
        tb.close()


def readback(name, table, target):
    if not Path(table).is_dir():
        out(name, "absent")
        return
    tb = ct.table()
    tb.open(table)
    try:
        if not tb.nrows():
            out(name, "empty")
            return
        time = tb.getcol("TIME")
        ids = tb.getcol("ANTENNA1")
        flag = tb.getcol("FLAG")
        phase = np.angle(tb.getcol("CPARAM"), deg=True)
        snr = tb.getcol("SNR")
        for stamp in np.unique(time):
            sel = np.flatnonzero(time == stamp)
            sel = sel[np.argsort(ids[sel])]
            slot = int(round((stamp-time0)/10))
            # Per channel, print both hands per antenna in antenna order.
            masks = ["".join(map(str, ch.T.ravel().astype(int))) for ch in
                     flag[:, :, sel].transpose(1, 0, 2)]
            ph = [round(float(x), 3) for x in phase[0, 0, sel]]
            if name.startswith("noise"):
                sel = sel[ids[sel] == target]
                if slot == 0 and sel.size:
                    level = float(snr[0, 0, sel[0]])
                    out(name, "a", target, "snr", level, "flag", int(flag[0, 0, sel[0]]),
                        "mask", "/".join(masks))
                    return level
            else:
                out(name, slot, "".join(map(str, ids[sel])), "/".join(masks), ph)
    finally:
        tb.close()


def task(case, band=False, ref="m000", mode="flex", k=3, cut=0., suffix="", target=3):
    name = case + ("B" if band else "G") + mode[0] + str(k) + ref.replace(",", "") + suffix
    table = name + ".cal"
    populate(case)
    args = dict(vis="cal.ms", caltable=table, refant=ref, solint="int", combine="",
                minblperant=k, minsnr=float(cut), smodel=[1., 0., 0., 0.])
    try:
        if band:
            stats = tasks.bandpass(**args)
        else:
            stats = tasks.gaincal(**args, refantmode=mode)
        if isinstance(stats, dict):
            for key, value in stats.items():
                if "refant" in key.lower():
                    out(name, key, value)
        return readback(name, table, target)
    except Exception as exc:
        out(name, "ERROR", type(exc).__name__, str(exc)[:300])


def run():
    global rows, time0
    out("version", tasks.version())
    rows = fixture()
    tb = ct.table()
    tb.open("cal.ms")
    time0 = tb.getcol("TIME").min()
    tb.close()
    for band in [False, True]:
        for ref in ["m000", "m000,m005,m001", ""]:
            task("drop", band, ref)
        task("exhaust", band, "m000,m005")
        task("chan", band, k=4)
        task("cells", band, k=5)
        for k in [1, 2, 3]:
            task("graph", band, k=k)
        level = task("noise", band)
        if level is not None and level > 0:
            for label, cut in [("below", np.nextafter(np.float32(level), np.float32(0))),
                               ("equal", level),
                               ("above", np.nextafter(np.float32(level), np.float32(np.inf)))]:
                task("noise", band, cut=cut, suffix=label)
    task("drop", ref="m000,m005", mode="strict")
    task("start")
    task("gap")
    task("disjoint", k=2)
    task("partial", band=True)
    out("done")


if __name__ == "__main__":
    sys.tracebacklimit = 0
    base = Path(__file__).resolve().parent
    os.chdir(base)
    with TemporaryDirectory(prefix="fixture-", dir=base) as work:
        os.chdir(work)
        try:
            import casatools as ct
            import casatasks as tasks

            run()
        finally:
            os.chdir(base)
