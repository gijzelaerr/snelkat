# SPDX-License-Identifier: MIT
"""CASA 6.7.6 task probe. Run with the isolated CASA interpreter under WSL.

All temporary tables and task logs stay in a unique directory beside this file.
Only the tagged stdout records are needed. No external MS or sky catalogue.
"""

import os
import tempfile
from pathlib import Path

for variable in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[variable] = "1"
os.environ["RAYON_NUM_THREADS"] = "4"
os.environ["CARGO_BUILD_JOBS"] = "4"

NA, NC = 7, 8
X = (0, 50, -60, 70, 120, 210, 315)
MS = "small.ms"
NAMES = [f"M{i:02d}" for i in range(NA)]


def emit(*items):
    print("M12", *items, flush=True)


def fixture():
    # Like the local G test, use complete cross pairs and two independent
    # parallel hands. The irregular line distinguishes two distance origins.
    sm = simulator()
    me = measures()
    x = np.array(X, dtype=float)
    try:
        sm.open(MS)
        sm.setconfig(
            telescopename="VLA", x=-1601185.0 + x, y=[-5041977.0] * NA,
            z=[3554875.0] * NA, dishdiameter=[25.0] * NA, mount=["alt-az"] * NA,
            antname=NAMES, padname=NAMES, coordsystem="global",
            referencelocation=me.observatory("VLA"),
        )
        sm.setspwindow(spwname="band", freq="1.4GHz", deltafreq="1MHz",
                       freqresolution="1MHz", nchannels=NC, stokes="RR RL LR LL")
        sm.setfeed(mode="perfect R L")
        # A bare "12h" is a duration. Express the same right ascension as an angle.
        direction = me.direction("J2000", "180deg", "34deg")
        emit("direction", direction)
        if not direction or direction.get("type") != "direction":
            raise ValueError("Expected a J2000 direction record for the simulated field")
        sm.setfield(sourcename="test", sourcedirection=direction)
        sm.settimes(integrationtime="10s", usehourangle=True,
                    referencetime=me.epoch("UTC", "2022/01/01/00:00:00"))
        sm.setauto(autocorrwt=0.0)
        sm.observe(sourcename="test", spwname="band", starttime="0s", stoptime="60s")
    finally:
        sm.close()
        me.done()
    with_read = read(MS, ["TIME", "ANTENNA1", "ANTENNA2"])
    times, t = np.unique(with_read["TIME"], return_inverse=True)
    a, b = with_read["ANTENNA1"], with_read["ANTENNA2"]
    emit("fixture", len(times), len(a), "x", x.tolist())
    assert len(times) == 6 and len(a) == 6 * 21
    return times, t.reshape(-1), a, b


def read(name, cols):
    tab = table()
    tab.open(name)
    try:
        return {k: tab.getcol(k) for k in cols}
    finally:
        tab.close()


def case_arrays(kind, t, a, b):
    # Truth: a phase difference of (p-q)*(20 + 3*t) degrees in R.
    values = np.zeros((4, NC, len(t)), np.complex64)
    for corr, slope in [(0, 3), (3, -2)]:
        values[corr] = np.exp(1j * np.deg2rad((a - b) * (20 + slope * t)))
    flag = np.zeros(values.shape, bool)
    row = np.zeros(len(t), bool)
    w = np.ones((4, len(t)), np.float32)
    rng = np.random.default_rng(1207)
    if kind == "noise":
        # Assign noise in time/pair order regardless of the simulator's row order.
        order = np.lexsort((np.maximum(a, b), np.minimum(a, b), t))
        noise = 0.03 * (rng.normal(size=values.shape) + 1j * rng.normal(size=values.shape))
        noise[:, :, a[order] > b[order]] = noise[:, :, a[order] > b[order]].conj()
        values[:, :, order] += noise
    elif kind == "graph":
        # At t=1: complete graph on 0..4 with a tail 4-5-6. At t=2:
        # four-clique. At t=3: triangle. At t=4: only the pair 0-1.
        lo, hi = np.minimum(a, b), np.maximum(a, b)
        keep = (hi < 5) | ((lo == 4) & (hi == 5)) | ((lo == 5) & (hi == 6))
        row = ((t == 1) & ~keep) | ((t == 2) & (hi >= 4))
        row |= ((t == 3) & (hi >= 3)) | ((t == 4) & (hi >= 2))
    elif kind == "cell":
        hit = (a == 6) | (b == 6)
        flag[1, :, hit & (t == 1)] = True
        flag[0, :, hit & (t == 2)] = True
        values[0, :, hit & (t == 3)] = 0
        w[0, hit & (t == 4)] = 0
        flag[:, 0, hit & (t == 5)] = True
    elif kind == "holes":
        hit = (a == 0) | (b == 0)
        flag[:, :4, hit & (t == 1)] = True
        flag[:, 4:, hit & (t == 2)] = True
        flag[:, :, hit & (t == 3)] = True
    else:
        drop = {
            "full": [""] * 6,
            "return": ["", "", "0", "", "", ""],
            "start": ["0", "", "", "", "", ""],
            "distance": ["", "0", "01", "01", "", ""],
            "exhaust": ["", "04", "04", "0", "", ""],
            "rank": ["", "02", "0", "0", "04", ""],
            "gap": ["", "0", "0123456", "0", "", ""],
            "disjoint": ["456", "0123", "0123", "", "", ""],
        }[kind]
        for i, ants in enumerate(drop):
            for ant in map(int, ants):
                row |= (t == i) & ((a == ant) | (b == ant))
    flag[:, :, row] = True
    return values, flag, row, w


def write_case(kind, t, a, b):
    values, flag, row, w = case_arrays(kind, t, a, b)
    tab = table()
    tab.open(MS, nomodify=False)
    try:
        tab.putcol("DATA", values)
        tab.putcol("FLAG", flag)
        tab.putcol("FLAG_ROW", row)
        tab.putcol("WEIGHT", w)
        tab.putcol("SIGMA", np.where(w > 0, 1.0, 1.0e20).astype(np.float32))
        if "WEIGHT_SPECTRUM" in tab.colnames():
            tab.putcol("WEIGHT_SPECTRUM", np.repeat(w[:, None, :], NC, axis=1))
    finally:
        tab.close()


def solve(label, task, times, refs=(0,), mode="flex", k=2, cut=0.0):
    name = label + ".cal"
    args = dict(vis=MS, caltable=name, solint="int", combine="", minblperant=k,
                minsnr=float(cut), refant=",".join(NAMES[i] for i in refs),
                smodel=[1.0, 0.0, 0.0, 0.0])
    if task == "G":
        gaincal(**args, gaintype="G", calmode="ap", refantmode=mode)
    else:
        bandpass(**args, bandtype="B", fillgaps=0)
    if not Path(name).exists():
        emit(label, "NO_TABLE")
        return None
    cols = read(name, ["TIME", "ANTENNA1", "ANTENNA2", "CPARAM", "FLAG", "SNR"])
    groups = {}
    for j, time in enumerate(cols["TIME"]):
        key = (int(np.argmin(abs(times - time))), int(cols["ANTENNA1"][j]))
        assert key not in groups
        groups[key] = (int(cols["ANTENNA2"][j]), cols["FLAG"][:, :, j],
                       np.angle(cols["CPARAM"][:, :, j], deg=True), cols["SNR"][:, :, j])
    # Each time: reference IDs, two masks per selected channel, R and L phases.
    for t in range(len(times)):
        rows = [groups.get((t, a)) for a in range(NA)]
        if not any(rows):
            emit(label, t, "NO_ROWS")
            continue
        ids = sorted({x[0] for x in rows if x is not None})
        for c in ([0] if task == "G" else [0, NC-1]):
            desc = []
            for h in range(2):
                flags = "".join("-" if x is None else str(int(x[1][h, c])) for x in rows)
                angles = ",".join("-" if x is None else f"{x[2][h, c]:.2f}" for x in rows)
                desc.append(flags + "/" + angles)
            emit(label, t, ids, c, *desc)
    return groups


def threshold(task, times):
    base = solve(task + "_noise", task, times)
    x, t, a, h, c = min(
        (float(s[h, c]), t, a, h, c)
        for (t, a), (_, f, _, s) in base.items() if a != 0
        for h, c in np.ndindex(f.shape) if not f[h, c] and 0 < s[h, c] < np.inf
    )
    for tag, cut in [("low", np.nextafter(np.float32(x), np.float32(0))),
                     ("equal", x), ("high", np.nextafter(np.float32(x), np.float32(np.inf)))]:
        result = solve(task + "_" + tag, task, times, cut=cut)
        item = (result or {}).get((t, a))
        emit("SNR", task, tag, (t, a, h, c), "base", x, "cut", float(cut),
             "returned", None if item is None else float(item[3][h, c]),
             "flags", None if item is None else item[1][:, c].astype(int).tolist())


def cases_for(task):
    cases = [
        ("full", (0,), "flex", 4), ("full", (), "flex", 4),
        ("return", (0,), "flex", 2), ("return", (0, 4, 2), "flex", 2),
        ("start", (0,), "flex", 2), ("rank", (0, 2, 4), "flex", 2),
        ("distance", (0,), "flex", 2), ("exhaust", (0, 4), "flex", 2),
        ("gap", (0,), "flex", 2), ("disjoint", (0,), "flex", 2),
        ("graph", (0,), "flex", 2), ("graph", (0,), "flex", 3),
        ("cell", (0,), "flex", 4), ("holes", (0,), "flex", 2),
    ]
    if task == "G":
        cases += [("return", (0, 4), "strict", 2), ("graph", (0,), "flex", 1)]
    return cases


def main():
    emit("version", version())
    times, t, a, b = fixture()
    for task in ("G", "B"):
        for kind, refs, mode, k in cases_for(task):
            label = f"{task}_{kind}_{''.join(map(str, refs))}_{mode}_{k}"
            try:
                write_case(kind, t, a, b)
                solve(label, task, times, refs, mode, k)
            except Exception as exc:
                emit(label, "ERROR", type(exc).__name__, str(exc))
        try:
            write_case("noise", t, a, b)
            threshold(task, times)
        except Exception as exc:
            emit(task, "SNR_ERROR", type(exc).__name__, str(exc))
    emit("end")


if __name__ == "__main__":
    origin = Path.cwd()
    with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as work:
        os.chdir(work)
        try:
            import numpy as np
            from casatasks import bandpass, gaincal, version
            from casatools import measures, simulator, table

            main()
        finally:
            os.chdir(origin)
