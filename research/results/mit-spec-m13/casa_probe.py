# SPDX-License-Identifier: MIT
"""CASA public task and solved B tables. Emit M13 lines, keep no tables."""
import json
import os
import sys
import tempfile
from pathlib import Path

sys.tracebacklimit = 0
HERE = Path(__file__).resolve().parent
NC = 24
NANT = 6


def create(ms):
    # Small synthetic six-antenna fixture, as in test_cal_bandpass.simulate.
    from casatools import measures, simulator

    sm = simulator()
    me = measures()
    sm.open(ms)
    try:
        sm.setconfig(telescopename="VLA", x=[0., 100., 250., -250., 75., 300.],
                     y=[0., 100., -100., 50., 300., 250.], z=[0.]*NANT,
                     dishdiameter=[25.]*NANT, mount=["alt-az"]*NANT,
                     antname=["m%03d" % i for i in range(NANT)], coordsystem="local",
                     referencelocation=me.observatory("VLA"))
        sm.setspwindow(spwname="L", freq="1.25GHz", deltafreq="1MHz",
                        freqresolution="1MHz", nchannels=NC, stokes="XX XY YX YY")
        sm.setfeed(mode="perfect X Y")
        # Both coordinates must be angles. A bare "12h" is a duration.
        direction = me.direction("J2000", "180deg", "34deg")
        print("M13 direction", direction, flush=True)
        sm.setfield(sourcename="CAL", sourcedirection=direction)
        sm.settimes(integrationtime="8s", usehourangle=True,
                    referencetime=me.epoch("UTC", "2019/05/04/00:00:00"))
        sm.setauto(autocorrwt=0.)
        sm.observe(sourcename="CAL", spwname="L", starttime="0s", stoptime="32s")
        print("M13 observed", ms, flush=True)
    finally:
        sm.close()
        me.done()


def fixture(a, b, kind, data):
    """Common visibility and flag inputs for the CASA and wheel probes."""
    import numpy as np

    if data.shape != (4, NC, len(a)):
        raise ValueError(f"Expected four correlations and {NC} channels, got {data.shape}")
    z = np.ones((NANT, 2, NC), "c8")
    z[1, 0, [2, 4, 5, 8, 9, 13, 14, 19]] = [
        1, 2j, -1+1j, -2-2j, -1-1j, -2+2j, 1, -1]
    z[1, 1] = (0.8 + 0.02*np.arange(NC))*np.exp(0.1j*np.arange(NC))
    z[2, :, 19] = 0.8
    z[2, :, 21] = 1.2j
    if kind != "normal":
        z[1, 0, 2] = 0 if kind == "zero" else np.nan
    data[[0, 3]] = (z[a]*z[b].conj()).transpose(1, 2, 0)
    flag = np.zeros(data.shape, bool)
    flag[:, [0, 3, 6, 7, 10, 11, 12, 15, 16, 17, 18, 23], :] = True
    flag[3, 20, (a == 2) | (b == 2)] = True
    flag[:, 22, (a == 3) | (b == 3)] = True
    return flag


def inputs(ms, kind):
    import numpy as np
    from casatools import table

    t = table()
    t.open(ms, nomodify=False)
    try:
        a, b = (t.getcol(k).ravel() for k in ("ANTENNA1", "ANTENNA2"))
        data = np.zeros_like(t.getcol("DATA"))
        flag = fixture(a, b, kind, data)
        for key, val in (("DATA", data), ("FLAG", flag), ("FLAG_ROW", a == b)):
            t.putcol(key, val)
        for key in ("WEIGHT", "SIGMA"):
            t.putcol(key, np.ones_like(t.getcol(key)))
        print("M13 input", kind, data.shape, "auto", int((a == b).sum()), int(flag.sum()))
    finally:
        t.close()


def emit_vectors(label, z, m):
    """Transmit the wheel input in antenna, channel, hand order."""
    import numpy as np

    if z.shape != (NANT, NC, 2) or m.shape != z.shape or not np.iscomplexobj(z):
        raise ValueError(f"Unexpected B cells: {z.shape} {m.shape} {z.dtype}")
    packed = np.ascontiguousarray(z, dtype="<c8")
    print("M13 packing", label, str(z.dtype), "c8 roundtrip bytes",
          packed.astype(z.dtype, copy=False).tobytes() == z.tobytes())
    words = packed.view("<u4").ravel()
    print("M13 vector", label, json.dumps([m.astype(int).ravel().tolist(), words.tolist()]),
          flush=True)


def solve(ms, label, gap, norm, dep):
    import numpy as np
    from casatasks import bandpass
    from casatools import table

    bandpass(vis=ms, caltable=label, field="0", spw="0", refant="m000",
             solint="inf", combine="scan", bandtype="B", smodel=[1., 0., 0., 0.],
             minblperant=2, minsnr=0., solnorm=norm, fillgaps=gap, corrdepflags=dep)
    tb = table()
    tb.open(label)
    try:
        ants = tb.getcol("ANTENNA1").ravel()
        idx = np.argsort(ants)
        z, m, e, s = (tb.getcol(k).transpose(2, 1, 0)[idx]
                      for k in ("CPARAM", "FLAG", "PARAMERR", "SNR"))
        print("M13 table", label, ants[idx].tolist(), z.shape, z.dtype)
        grouped = {}
        for i, a in enumerate(ants[idx]):
            for h in range(m.shape[2]):
                pattern = "".join(str(int(f)) for f in m[i, :, h])
                grouped.setdefault(pattern, []).append("%d%s" % (a, "XY"[h]))
        print("M13 flag", label, json.dumps(grouped))
        if ants[idx].tolist() != list(range(NANT)):
            raise ValueError("Expected one B row per fixture antenna")
        j = 1
        emit_vectors(label, z, m)
        for h in range(2):
            good = ~m[j, :, h]
            if not good.any():
                print("M13 mean", label, h, "no unflagged channels")
                continue
            print("M13 mean", label, h, float(np.abs(z[j, good, h]).mean()),
                  "phase of sum", float(np.angle(z[j, good, h].sum())))
        return z, m, e, s
    finally:
        tb.close()


def main():
    import casatasks
    import numpy as np

    print("M13 version", casatasks.version(), np.__version__, flush=True)
    ms = "fixture.ms"
    create(ms)
    for kind in ("normal", "zero", "nan"):
        inputs(ms, kind)
        jobs = [(False, False, [0, 1, 2, 3, 4, 99]), (True, False, [0, 3]),
                (False, True, [0, 3])] if kind == "normal" else [(False, False, [0, 1])]
        for norm, dep, gaps in jobs:
            base = None
            for k in gaps:
                label = "%s-n%d-d%d-g%d.B" % (kind, norm, dep, k)
                print("M13 task", label, flush=True)
                try:
                    out = solve(ms, label, k, norm, dep)
                    z, f, e, s = out
                    if k == 0:
                        base = out
                    elif base is not None:
                        x, m, u, v = base
                        new = m & ~f
                        print("M13 delta", label, "cleared", int(new.sum()),
                              "added", int((f & ~m).sum()), "other CPARAM/SNR/ERR same",
                              z[~new].tobytes() == x[~new].tobytes(),
                              s.tobytes() == v.tobytes(), e.tobytes() == u.tobytes())
                except Exception as exc:
                    print("M13 failure", label, type(exc).__name__, str(exc), flush=True)


if __name__ == "__main__":
    origin = os.getcwd()
    with tempfile.TemporaryDirectory(dir=HERE) as work:
        os.chdir(work)
        os.environ.update(TMPDIR=work, OMP_NUM_THREADS="4", OPENBLAS_NUM_THREADS="4")
        try:
            main()
        finally:
            os.chdir(origin)
