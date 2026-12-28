# SPDX-License-Identifier: MIT
"""Paired synthetic probes. --snel, --casa, or --compare with CASA stdout on stdin."""

import json
import os
from pathlib import Path
import sys
import tempfile


# All offsets in seconds, all channel numbers zero based. One baseline and one SPW.
CASES = {
    "base": {},
    "model": dict(datacolumn="residual"),
    "tail": dict(chanbin=3),
    "one": dict(chanbin=1),
    "time": dict(timebin="20s"),
    "scan": {},
    "flags": {},
    "rowflag": {},
    "flat": {},
    "min12": dict(minsamp=12),
    "min13": dict(minsamp=13),
    "min1": dict(minsamp=1),
    "in": dict(fitspw="0:1~4", chanbin="spw"),
    "out": dict(fitspw="0:1~4", excludechans=True, chanbin="spw"),
    "emptybin": dict(fitspw="0:0~1;4~5", excludechans=True),
    "partial": dict(fitspw="0:0~1;4~5", excludechans=True, chanbin=4),
    "exp": {},
    "gaps": dict(timebin="20s"),
    "default": dict(chanbin="spw", timebin=1),
    "create": {},
    "spw": dict(chanbin="spw"),
    "rfi": {},
    "chauvenet": dict(statalg="chauvenet"),
    "hinges": dict(statalg="hinges-fences", fence=1.5),
    "half": dict(statalg="fit-half"),
    "mad": dict(statalg="mad"),
    "clipped": dict(statalg="clipped"),
}


def message(exc):
    return type(exc).__name__ + " " + (str(exc).splitlines() or [""])[0]


def params(case):
    p = dict(chanbin=2, timebin="1000s", minsamp=2, statalg="classic",
             flagbackup=False, datacolumn="corrected")
    p.update(CASES[case])
    return p


def fixture(case):
    i, c, p = np.indices((6, 8, 4))
    z = ((i+1)*(c+1) + 1j*(2*i-c*c)) * (p+1)
    model = (c + 1j*i).astype("c8")
    if case == "flat":
        z[:, :2] = 4+2j
    if case in ("rfi", "chauvenet", "hinges", "half", "mad", "clipped"):
        z[2, 0] += 10000+5000j
    f = np.zeros(z.shape, bool)
    fr = np.zeros(6, bool)
    if case == "flags":
        f[0, :3, 0] = True
        f[1, :, 1] = True
        f[2, 4, 2] = True
    if case == "rowflag":
        fr[1] = True
    if case in ("min12", "min13"):
        f[0, 0, :] = True
    t = np.arange(6)*10.
    if case == "gaps":
        t = np.array([0., 10., 35., 45., 56., 66.])
    scan = np.ones(6, "i4")
    if case == "scan":
        scan[3:] = 2
    exposure = np.full(6, 10.)
    if case == "exp":
        exposure[::2] = 5.
    return dict(CORRECTED_DATA=z.astype("c8"), MODEL_DATA=model, FLAG=f, FLAG_ROW=fr,
                SCAN_NUMBER=scan, TIME=t, EXPOSURE=exposure, FIELD_ID=np.zeros(6, "i4"),
                ANTENNA1=np.zeros(6, "i4"), ANTENNA2=np.ones(6, "i4"))


def snel_case(case):
    from snel import reweight as rw

    p = params(case)
    d = fixture(case)
    fit = np.ones(8, bool)
    if case in ("in", "out"):
        fit[1:5] = False
        if case == "in":
            fit = ~fit
    if case in ("emptybin", "partial"):
        fit[[0, 1, 4, 5]] = False
    if case != "model":
        d["MODEL_DATA"][:] = 0

    def read(name, rows, chans=None):
        a = d[name][rows]
        if name == "FLAG":
            a = a | ~fit[None, :, None]
        return a if chans is None else a[:, chans]

    cb = 8 if p["chanbin"] == "spw" else p["chanbin"]
    time = "10s" if p["timebin"] == 1 else p["timebin"]
    s = rw.Settings("residual", cb, time, p["statalg"], p["minsamp"], 0, False)
    s.check()
    group, v, _ = rw.estimate_rows(read, np.arange(6), s, 8)
    ws = rw.weights_of(v, group, 8, cb)
    return rw.row_weight(ws, d["FLAG"]), ws


def make_ms(path):
    from casatools import measures, simulator
    from casatasks import clearcal

    sm, me = simulator(), measures()
    sm.open(path)
    try:
        sm.setconfig(telescopename="VLA", x=[0., 100.], y=[0., 30.], z=[0., 0.],
                     dishdiameter=[25., 25.], mount=["alt-az", "alt-az"],
                     antname=["A0", "A1"], coordsystem="local", referencelocation=me.observatory("VLA"))
        sm.setspwindow(spwname="band", freq="1.4GHz", deltafreq="1MHz",
                       freqresolution="1MHz", nchannels=8, stokes="XX XY YX YY")
        sm.setfeed(mode="perfect X Y")
        sm.setfield(sourcename="target", sourcedirection=me.direction("J2000", "12h00m00s", "30d00m00s"))
        sm.setauto(autocorrwt=0.0)
        sm.settimes(integrationtime="10s", usehourangle=True,
                    referencetime=me.epoch("UTC", "2020/01/01/00:00:00"))
        sm.observe(sourcename="target", spwname="band", starttime="0s", stoptime="60s")
    finally:
        sm.close()
        me.done()
    clearcal(vis=path, addmodel=True)


def casa_case(case, path):
    from casatools import table
    from casatasks import statwt

    d = fixture(case)
    make_ms(path)
    tb = table()
    tb.open(path, nomodify=False)
    try:
        if tb.nrows() != 6 or tb.getcol("DATA").shape != (4, 8, 6):
            raise ValueError("unexpected simulated DATA shape " + str(tb.getcol("DATA").shape))
        if np.any(tb.getcol("ANTENNA1") == tb.getcol("ANTENNA2")):
            raise ValueError("unexpected autocorrelation")
        d["TIME"] += tb.getcol("TIME")[0]
        for name in ("CORRECTED_DATA", "MODEL_DATA", "FLAG", "TIME", "EXPOSURE",
                     "FLAG_ROW", "SCAN_NUMBER"):
            tb.putcol(name, np.ascontiguousarray(d[name].T))
        tb.putcol("TIME_CENTROID", d["TIME"])
        tb.putcol("DATA", np.ascontiguousarray(d["CORRECTED_DATA"].T))
        tb.putcol("WEIGHT", np.full((4, 6), 7., "f"))
        tb.putcol("SIGMA", np.full((4, 6), 3., "f"))
        ws = "WEIGHT_SPECTRUM"
        if case in ("spw", "create"):
            if ws in tb.colnames():
                tb.removecols([ws])
        else:
            if ws not in tb.colnames():
                col = tb.makearrcoldesc(ws, 0., ndim=2, shape=[4, 8], valuetype="float")
                tb.addcols(tb.maketabdesc([col]))
            tb.putcol(ws, np.full((4, 8, 6), 5., "f"))
    finally:
        tb.close()
    summary = statwt(vis=path, **params(case))
    tb.open(path)
    try:
        result = {"case": case, "stats": {k: float(summary[k]) for k in ("mean", "variance")}}
        for name in ("WEIGHT", "WEIGHT_SPECTRUM", "FLAG", "FLAG_ROW", "SIGMA"):
            if name in tb.colnames() and tb.iscelldefined(name, 0):
                result[name] = tb.getcol(name).T.tolist()
        return result
    finally:
        tb.close()


def report(case, weight, spectrum):
    # First correlation. List distinct rows and time order to expose bin boundaries.
    for name, x in (("W", weight), ("S", spectrum)):
        if x is not None:
            rows, index = np.unique(x[..., 0].reshape(6, -1), axis=0, return_inverse=True)
            print(case, name, "".join(map(str, index.ravel())), rows.tolist())


def compare(result):
    case = result["case"]
    if "error" in result:
        print(case, "CASA error", result["error"])
        return
    w = np.array(result["WEIGHT"])
    ws = np.array(result["WEIGHT_SPECTRUM"]) if "WEIGHT_SPECTRUM" in result else None
    report(case, w, ws)
    orig = fixture(case)
    flag = np.array(result["FLAG"])
    print(case, "stats", result["stats"], "flag changes", int((orig["FLAG"] != flag).sum()),
          "row flags", result["FLAG_ROW"], "sigma changes", int((np.array(result["SIGMA"]) != 3).sum()))
    a, b = snel_case(case)
    print(case, "new flags vs zeros on initially clear cells",
          int(((flag != (b == 0)) & ~orig["FLAG"]).sum()))
    for name, ref, candidate in (("WEIGHT", w, a), ("WEIGHT_SPECTRUM", ws, b)):
        if ref is None:
            print(case, name, "absent")
            continue
        if ref.shape != candidate.shape:
            raise ValueError("unexpected " + name + " shape " + str(ref.shape))
        keep = ref != 0
        dz = int(((candidate == 0) != ~keep).sum())
        rel = np.abs((candidate[keep] - ref[keep]) / ref[keep])
        print(case, name, "zeros disagree", dz, "max_rel", float(rel.max()) if rel.size else 0.,
              "finite", bool(np.isfinite(ref).all() and np.isfinite(candidate).all()))


def casa_run():
    # Only the JSON records go to the original stdout. Discard library diagnostics.
    parent = Path(__file__).absolute().parent
    old = os.getcwd()
    with tempfile.TemporaryDirectory(prefix="probe-", dir=parent) as work:
        os.chdir(work)
        try:
            import casatasks

            emit({"version": str(casatasks.version())})
            for case in CASES:
                try:
                    emit(casa_case(case, os.path.join(work, case + ".ms")))
                except BaseException as exc:
                    emit({"case": case, "error": message(exc)})
        finally:
            os.chdir(old)


def emit(result):
    print("M19", json.dumps(result, separators=(",", ":")), file=output, flush=True)


if __name__ == "__main__":
    try:
        import numpy as np

        if sys.argv[1:] == ["--casa"]:
            output = os.fdopen(os.dup(1), "w")
            with open(os.devnull, "w") as sink:
                os.dup2(sink.fileno(), 1)
                os.dup2(sink.fileno(), 2)
            casa_run()
        elif sys.argv[1:] == ["--snel"]:
            for key in CASES:
                try:
                    report(key, *snel_case(key))
                except BaseException as exc:
                    print(key, message(exc))
        elif sys.argv[1:] == ["--compare"]:
            seen = set()
            for line in sys.stdin:
                if line.startswith("M19 "):
                    record = json.loads(line[4:])
                    if "version" in record:
                        print("CASA", record["version"])
                        continue
                    seen.add(record["case"])
                    try:
                        compare(record)
                    except BaseException as exc:
                        print(record["case"], message(exc))
            print("missing", sorted(set(CASES) - seen))
        else:
            raise ValueError("choose --snel, --casa or --compare")
    except BaseException as exc:
        print(message(exc), file=globals().get("output", sys.stdout), flush=True)
        sys.exit(1)
