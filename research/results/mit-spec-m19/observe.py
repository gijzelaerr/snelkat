# SPDX-License-Identifier: MIT
"""Public observations only. Run from the export root with -I -B -W ignore."""

import sys


def error(exc):
    return type(exc).__name__ + " " + (str(exc).splitlines() or [""])[0]


def attempt(fun, *args, **kwargs):
    try:
        return fun(*args, **kwargs)
    except BaseException as exc:
        return error(exc)


def show(tag, *items):
    print(tag, *(x.tolist() if isinstance(x, np.ndarray) else x for x in items))


def api():
    from inspect import signature

    show("A1", snel.__version__, np.__version__, r.MODES, r.STATISTICS, r.READ_BYTES, r.XY, r.YX)
    for name in ("Settings", "block_variances", "chans_for", "differenced", "estimate",
                 "estimate_rows", "fill", "regularise", "row_weight", "session_rows",
                 "stage", "unreachable", "weights_of"):
        show("A2", name + str(signature(getattr(r, name))))
    s = r.Settings()
    show("A3", s, attempt(setattr, s, "mode", "residual"), s.check())
    show("A4", r.Settings.of(dict(mode="residual", chanbin="3", fill="False", extra=7)))
    for k, v in (("mode", "data"), ("statistic", "chauvenet"), ("chanbin", "spw"),
                 ("chanbin", 0), ("smooth", -1), ("minsamp", 0), ("minsamp", 1),
                 ("minsamp", 1.5), ("smooth", 2), ("fill", "no")):
        show("A5", k, v, attempt(r.Settings.of, {k: v}))
    for t in ("scan", "1", 2, "1.2s", "1e2s", "1 s", " 3s ", "1min", "1S", "1ss",
              "SCAN", "0s", -1, "nan", "inf"):
        show("A6", repr(t), attempt(r.Settings(timebin=t).timebin_s))
    show("A7", attempt(r.Settings, fitspw="0:0"), attempt(r.Settings, excludechans=True),
         attempt(r.Settings, statalg="classic"), r.Settings.of({"statalg": "classic"}))


def block(x, stat="classic", minimum=1, valid=None):
    x = np.array([x], np.complex64)
    ok = np.ones(x.shape, bool) if valid is None else np.array([valid])
    v, n = r.block_variances(x, ok, np.zeros(1, "u4"), 1, x.size, stat, minimum)
    return float(v.item()), int(n.item())


def scatter():
    from snel import _core

    for ch, width, n, mask, group, stat, size in (
        (0, 1, 0, 0, [0], "classic", 0), (2, 0, 4, 2, [0], "classic", 1),
        (2, 1, 3, 2, [0], "classic", 2), (2, 1, 4, 1, [0], "classic", 2),
        (2, 1, 4, 2, [1], "classic", 2), (2, 1, 4, 2, [0], "classic", 1),
        (2, 1, 4, 2, [0], "chauvenet", 2), (2, 2, 4, 2, [0], "classic", 1),
    ):
        out, count = np.full(size, -1.0), np.zeros(size, "u8")
        result = attempt(_core.reweight_variances, ch, width, 1, np.arange(n, dtype="f"),
                         np.full(mask, 2, "u1"), np.array(group, "u4"), stat, 1, out, count)
        show("B1", (ch, width, n, mask, group, stat, size), result, out, count)
    x = np.array([[0, 2, 9], [3, 3, 4], [4, 6, 11]], "c16")
    v, n = r.block_variances(x, np.ones_like(x, bool), [1, 0, 1], 3, 2, "classic", 2)
    show("B2", v.dtype, n.dtype, v, n)
    show("B3", block([1, 3, 7], valid=[1, 2, 0]), block([2**24, 2**24+1]),
         block([1, 2, 3], valid=[0]*3), block([8], minimum=2))
    for x in ([1], [0, 2], [0, 2j], [0, 2+2j], [0, 1, 2], [1, 2, 3, 4, 5, 6],
              [2**23, 2**23+1], [0, 0.1, 0.2, 0.4],
              [1, 1, 1, 100], [0, 1, 2, 100], [0, 1, 2, 10, 100],
              [1j, 1+2j, 2+3j, 100+4j], [0, 1, 2, np.nan, 1+np.inf*1j, complex(3, np.nan)],
              [np.inf, np.nan]):
        show("B4", x, [block(x, t) for t in r.STATISTICS])
    show("B5", [block([0, 1, 2, 100], "clipped", m) for m in [4, 5]])
    for a, ray, edge in (([-1, 0, 1], 1, 4.9478), ([-2, -1, 0, 1, 2], 1, 7.1717),
                         ([-2, -1, 0, 1], 1+1j, 3.14507), ([-1-1j, 0, 1+1j], 1, 5.47279),
                         ([-1-1j, 0, 1+1j], 1+1j, 4.9478), ([-1, 0, 1], 1j, 2.45085),
                         ([0, 1, 2], 1j, 2.23756), ([-1, 0, 1], 1+1j, 3.3851176)):
        for size in [edge-0.00001, edge+0.00001]:
            x = a + [size*ray]
            show("B6", a, ray, round(size, 7), [round(block(x, t)[0], 9) for t in r.STATISTICS])
    for x in ([0, 1, 0, 0, 0], [1, 3, 2, 6, 11, 5, 4, 8, 2], [8000000, 8000001, 8000003]):
        show("B7", x, block(x)[0].hex(), block(x[::-1])[0].hex())
    for n in (9, 25, 101, 999):
        x = np.random.default_rng(100).normal(size=(2, n)) * [[1], [2]]
        z = x[0] + 1j*x[1]
        show("B8", n, [block(z, t)[0].hex() for t in r.STATISTICS])
    for x in ([0, 0, 2500, -2500, 11119], [0, 0, 2500, -2500, 11120],
              [-5000, -2500, 0, 2500, 5000, 11119.5, 0]):
        show("B9", x, [block(x, t) for t in r.STATISTICS])
    # Increasing symmetric pairs distinguish successive clipping limits.
    spikes = [2.5489, 2.6217, 2.696, 2.772, 2.8496, 2.9289, 3.0099, 3.0926,
              3.177, 3.2632, 3.3512, 3.441, 3.5327, 3.6262, 3.7216, 3.819,
              3.9183, 4.0196, 4.1229, 4.2282, 4.3356, 4.4451]
    for length in range(23):
        x = [-1, 0, 1]*100 + [y for z in spikes[:length] for y in (-z, z)]
        show("B10", length, block(x)[0], block(x, "clipped"))


def numbers():
    nan = np.nan
    x = np.array([[nan, nan, 10, nan, nan, 20, nan, nan, nan],
                  [1, 30, 0, 4, 5, -1, 11, 12, 17], [nan]*9])
    for width in (0, 1, 2, 3, 4, 12):
        show("D1", width, r.regularise(x, width))
    show("D2", r.regularise(np.array([[1, 0, 4, -1, nan, 16, np.inf]]), 3))
    keys = np.array([[0, 1, 0, 0, 1], [0, 2, 0, 0, 1], [0, 1, 0, 0, 2],
                     [0, 2, 0, 0, 2], [0, 1, 0, 0, 3], [1, 3, 0, 0, 1]])
    raw = np.array([1., 5, 10, 20, 100, 1000])[:, None]
    for v in ([nan]*6, [1, nan, 20, nan, nan, nan], [0, 1, 2, 3, nan, nan]):
        for counts in ([1, 4, 6, 1, 1, 1], [1]*6):
            a = np.array(v, float)[:, None]
            out, info = r.fill(a, keys, raw, np.array(counts, "u8")[:, None], 5)
            show("D3", counts, a.ravel(), out.ravel(), info)
    for key in ([0, 1, 1, 0, 1], [1, 2, 0, 0, 1], [1, 1, 0, 0, 2], [0, 1, 0, 1, 0],
                [0, 1, 1, 0, 2]):
        a = np.array([[1., nan], [nan, nan]])
        out, info = r.fill(a, np.array([keys[0], key]), np.array([[1, np.inf], [2., 3.]]),
                           np.array([[1, 1], [2, 2]], "u8"), 3)
        show("D4", key, out, info)
    for v in (np.array([[1., 4., 0.]]), np.array([[[1., 2.], [4., 8.], [0., 1.]]])):
        w = r.weights_of(v, np.array([0]), 5, 2)
        show("D5", v.shape, w.dtype, w)
    x = np.array([[0., -1, nan, np.inf, 1e-40, 1e40, 0.03, 0.06, 0.12, 0.13, 0.24]])
    show("D6", r.weights_of(x, np.array([0]), x.size, 1, 1).ravel().view("u4"))
    w = np.array([[1, 2, 3, 4], [1, 0, 0, 4], [0, -1, nan, 1], [1, np.inf, 2, 3],
                  [1, 3, 6, 100], [1, 0, -1, 0], [0, 1, 2, 3]], float)[:, :, None]
    flag = np.zeros_like(w, bool)
    flag[4, 0] = flag[5, 0] = True
    row = r.row_weight(w, flag)
    show("D7", row.dtype, row.ravel(), r.row_weight(w, ~np.zeros_like(flag)).ravel())
    v = np.array([[1, 3, 6, 10], [2, 4, 5, 6], [5, 3, 9, 3], [8, 6, 6, 1]], "c8")
    ok = np.ones(v.shape, bool)
    ok[0, 1] = ok[2, 1] = False
    for group, times in (([1, 1, 2, 1], [3, 2, 1, 1]), ([0]*4, [1]*4)):
        d, valid = r.differenced(v, ok, np.array(group), times)
        show("D8", group, times, d.dtype, d.real, valid.astype(int))
    for budget in (None, 0, 1, 639, 640, 1279, 1280, 2000, 2880, 3200):
        show("D9", budget, r.chans_for(2, 9, 4, 2, budget))
    show("D10", r.chans_for(2, 5, 4, 8, 1), r.chans_for(2, 5, 4, 8, 0))


class Session:
    """In-memory public read/write interface with a record of calls."""

    def __init__(self, data):
        self.data = data
        self.nrows, *cell = data["FLAG"].shape
        self.cell = tuple(cell)
        self.log = []

    def read_rows(self, name, rows, chans=None):
        self.log.append((name, list(map(int, rows)), str(chans)))
        a = self.data[name][rows]
        return a if chans is None else a[:, chans]

    def read(self, name, start, n, chans=None):
        return self.read_rows(name, np.arange(start, start+n), chans)

    def colnames(self):
        return list(self.data)

    def chunks(self, n):
        for start in range(0, self.nrows, n):
            yield start, min(self.nrows-start, n)

    def ensure_column(self, name):
        self.log.append(("ensure", name))

    def write(self, name, start, values):
        self.log.append(("write", name, start, len(values), str(values.dtype)))
        self.data[name][start:start+len(values)] = values


def small():
    i = np.arange(4)
    shape = (4, 5, 4)
    return Session(dict(FIELD_ID=i//3, SCAN_NUMBER=i//2+1, ANTENNA1=i*0, ANTENNA2=i*0+1,
                        DATA_DESC_ID=i, TIME=i*8.+1, FLAG_ROW=i == 2, FLAG=np.zeros(shape, bool),
                        CORRECTED_DATA=np.arange(80).reshape(shape).astype("c8")**2,
                        MODEL_DATA=np.zeros(shape, "c8"), WEIGHT=np.full((4, 4), 7, "f"),
                        WEIGHT_SPECTRUM=np.full(shape, 3, "f")))


def groups():
    w = small()
    d = w.data
    rows = np.arange(4)
    s = r.Settings("residual", 2, "scan", "classic", 2, 0, False)
    for sel in (None, [], [1], [2]):
        show("E1", sel, r.session_rows(w, [0], sel))
    show("E1", "no fields", r.session_rows(w, []))
    for fill in (False, True):
        for m in (2, 3, 5, 200):
            st = replace(s, fill=fill, minsamp=m)
            show("E2", fill, m, r.unreachable(d, [0, 1, 9], st, 5))
    d.update(TIME=np.array([8., 12., 21., 30.]), FIELD_ID=rows+7, SCAN_NUMBER=2-rows//2,
             ANTENNA1=np.array([2, 1, 1, 0]), ANTENNA2=np.array([1, 2, 1, 1]))
    for t in ("scan", "6s", "4s", 10):
        st = replace(s, timebin=t)
        g, v, m = r.estimate(w.read_rows, rows, st, 5, details=True)
        show("E3", t, g, m["keys"], m["count"][:, 0, 0])
    w = small()
    d = w.data
    d.update(TIME=np.array([13., 31., 24., 39.]), SCAN_NUMBER=rows*0, FIELD_ID=rows*0,
             FLAG_ROW=rows < 0)
    for step in (None, 0, 1, 3, 5):
        st = replace(s, timebin="10s", mode="stokes_v_diff", minsamp=1)
        w.log.clear()
        g, v, m = r.estimate(w.read_rows, rows, st, 5, details=True, chans_per_read=step)
        show("E4", step, g, m["keys"], m["count"],
             [entry[2] for entry in w.log if entry[0] == "FLAG"])
    w = small()
    for fit in (None, [True, False, True, False], [True]*5):
        try:
            w.log.clear()
            g, v, m = r.estimate(w.read_rows, rows, s, 5, fit=fit, details=True)
            show("E5", fit, g.dtype, v.dtype, m["keys"].dtype, m["count"].dtype,
                 g, m["keys"], v[:, :, 0], m["raw"][:, :, 0], m["count"][:, :, 0])
            show("E6", [entry[0] for entry in w.log])
        except BaseException as exc:
            show("E5", fit, error(exc))
    d = w.data
    d["FLAG"][0, 0, 0] = d["FLAG"][0, 1, 1] = d["FLAG"][1, 2, 2] = True
    for mode in r.MODES[1:]:
        st = replace(s, mode=mode, minsamp=4, smooth=3)
        g, v, m = r.estimate(w.read_rows, rows, st, 5, details=True)
        show("E7", mode, v.shape, v[0], m["count"][0], m["raw"][0])
    d["FLAG"][:] = d["FLAG_ROW"][:] = False
    d["CORRECTED_DATA"][:] = 0
    d["CORRECTED_DATA"][0, :, 1] = np.arange(5)
    d["CORRECTED_DATA"][0, :, 2] = [0, 1, 2, -3, -4]
    d["MODEL_DATA"][0, :, 1] = np.arange(5)*3
    for mode in r.MODES[1:]:
        st = replace(s, mode=mode)
        g, v, m = r.estimate(w.read_rows, rows[:1], st, 5, details=True)
        show("E8", mode, m["count"], m["raw"])
    for col in ("FLAG", "CORRECTED_DATA", "MODEL_DATA"):
        d[col] = d[col][:, :, :2]
    for mode in r.MODES[1:]:
        try:
            show("E9", mode, r.estimate(w.read_rows, rows, replace(s, mode=mode), 5)[1].shape)
        except BaseException as exc:
            show("E9", mode, error(exc))
    w = small()
    w.data["FLAG_ROW"][:] = False
    w.data["FIELD_ID"][:] = 0
    w.data["SCAN_NUMBER"][:] = [2, 1, 2, 1]
    for fill in (False, True):
        st = replace(s, mode="stokes_v", minsamp=5, fill=fill)
        callbacks = []
        simple = r.estimate(w.read_rows, rows, st, 5)
        g, v, counts = r.estimate_rows(w.read_rows, rows, st, 5,
                                      chans_for_scan=lambda n: callbacks.append(n) or 2)
        show("E10", fill, len(simple), simple[1], g.dtype, g, v, counts, callbacks)
    fit = np.array([False, True, True, False])
    show("E11", r.estimate_rows(w.read_rows, rows, s, 5, fit=fit)[1][:, 0, 0])
    show("E12", r.estimate(w.read_rows, rows[:0], s, 5)[1].shape,
         r.estimate_rows(w.read_rows, rows[:0], s, 5)[1].shape)
    w.data.pop("MODEL_DATA")
    show("E13", attempt(r.estimate, w.read_rows, rows, s, 5))
    for fill in (True, False):
        for t in ("scan", "7s"):
            st = replace(s, timebin=t, chanbin=100, fill=fill, minsamp=200)
            w = small()
            show("E14", fill, t, r.unreachable(w.data, [0, 1], st, 5))
            w.data["FIELD_ID"][:] = 0
            w.data["ANTENNA2"][:] = [1, 2, 1, 2]
            show("E15", fill, t, r.unreachable(w.data, [0], st, 5))
    w = small()
    w.data.update(TIME=np.array([30., 20., 21., 32.]), SCAN_NUMBER=rows*0+2,
                  ANTENNA2=np.array([1, 2, 1, 2]))
    st = replace(s, timebin="10s")
    g, v, m = r.estimate(w.read_rows, rows, st, 5, details=True)
    show("E16", g, m["keys"])
    show("E17", r.estimate(w.read_rows, rows, replace(s, mode="off"), 5)[1].shape)
    w = small()
    w.data["FLAG_ROW"][:] = False
    w.data["FIELD_ID"][:] = 0
    w.data["ANTENNA1"][:] = [0, 1, 0, 0]
    w.data["ANTENNA2"][:] = [1, 0, 0, 0]
    w.data["CORRECTED_DATA"][:, 0, 1] = 1+1j
    w.data["CORRECTED_DATA"][:, 1, 1] = 1+2j
    g, v, m = r.estimate(w.read_rows, rows, s, 5, details=True)
    show("E18", g, m["keys"], m["count"][:, 0, 1], v[:, 0, 1])
    w.data["ANTENNA1"][:] = w.data["ANTENNA2"][:] = 0
    show("E19", r.unreachable(w.data, [0], replace(s, minsamp=100), 5))


def writes():
    s = r.Settings("residual", 2, "scan", "classic", 2, 0, False)
    for tag, selected in (("full", [0, 1, 2, 3]), ("part", [1, 2]), ("none", []),
                          ("short", [0, 1, 2, 3]), ("flagged", [0, 1, 2, 3]),
                          ("zero", [0, 1, 2, 3]), ("cross", [0, 1, 2, 3])):
        w = small()
        st = s
        if tag == "short":
            st = replace(s, minsamp=20)
        if tag == "flagged":
            w.data["FLAG"][:] = True
        if tag == "zero":
            w.data["CORRECTED_DATA"][:] = 1
        if tag == "cross":
            st = replace(s, mode="stokes_v")
            w.data["FLAG"][0, :, 0] = True
        result = r.stage(w, np.array(selected, int), st, 2)
        result["wall_seconds"] = type(result["wall_seconds"]).__name__
        show("F1", tag, result)
        if tag in ("part", "full", "cross"):
            show("F2", tag, w.data["WEIGHT_SPECTRUM"][:, :, 0], w.data["WEIGHT"][:, 0])
        if tag == "part":
            show("F3", w.log)
    for step, budget in ((None, None), (2, None), (None, 1), (4, 1)):
        w = small()
        r.stage(w, np.arange(4), s, 2, chans_per_read=step, budget_bytes=budget)
        show("F4", step, budget, [x[2] for x in w.log if x[0] == "CORRECTED_DATA"])


def fixtures():
    # W2 array dimensions, RNG sequence and scan boundary. No MS or pipeline run.
    import hashlib

    rng = np.random.default_rng(20261106)
    shape = 240, 16, 4
    z = (rng.standard_normal(shape) + 1j*rng.standard_normal(shape)).astype("c8")
    flag = rng.random(shape) < 0.1
    flagged = rng.random(240) < 0.05
    weight = rng.uniform(0.5, 2., (240, 4)).astype("f")
    a, b = np.array([(i, j) for i in range(4) for j in range(i+1, 4)]*40).T
    i = np.arange(240)
    field = i//120
    for mode in r.MODES[1:]:
        for stat in r.STATISTICS:
            w = Session(dict(FIELD_ID=field, SCAN_NUMBER=field+1, ANTENNA1=a, ANTENNA2=b,
                             TIME=5e9+8*(i//6), FLAG_ROW=flagged, FLAG=flag,
                             CORRECTED_DATA=z, MODEL_DATA=np.zeros_like(z), WEIGHT=weight.copy(),
                             WEIGHT_SPECTRUM=np.full(shape, 3, "f")))
            st = r.Settings(mode, 4, "scan", stat, 4, 0, True)
            info = r.stage(w, r.session_rows(w, [0]), st, 37)
            data = [w.data[k].astype("<f4").tobytes() for k in ("WEIGHT", "WEIGHT_SPECTRUM")]
            if "--bytes" in sys.argv:
                sys.stdout.buffer.write(b"".join(data))
            else:
                show("G1", mode, stat, info["rows"], info["groups"],
                     *(hashlib.sha256(col).hexdigest() for col in data))


if __name__ == "__main__":
    try:
        from dataclasses import replace

        import numpy as np
        import snel
        from snel import reweight as r

        tests = (fixtures,) if "--bytes" in sys.argv else (api, scatter, numbers, groups, writes, fixtures)
        for test in tests:
            test()
    except BaseException as exc:
        print("ERROR", error(exc))
        sys.exit(1)
