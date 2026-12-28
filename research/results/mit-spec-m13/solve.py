# SPDX-License-Identifier: MIT
"""B-solve and table boundary probes on small local fixtures."""
import sys
import tempfile
from pathlib import Path

import numpy as np
from snel import cal_bandpass as b

sys.tracebacklimit = 0
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "tools"))
sys.path.insert(0, str(HERE))
import casa_probe  # noqa: E402
from agent_bench import build_ms  # noqa: E402


def summary(x):
    if isinstance(x, np.ndarray):
        return (x.shape, str(x.dtype), x.ravel()[:4].tolist())
    if isinstance(x, tuple):
        return tuple(map(summary, x))
    if isinstance(x, dict):
        return {k: summary(v) for k, v in x.items()}
    return x


def attempt(label, fun):
    try:
        print(label, summary(fun()))
    except Exception as e:
        print(label, type(e).__name__, str(e))


def arrays():
    # Geometry of tests/test_cal_bandpass.py. Flat model, two separate times.
    n = 6
    p, q = (np.tile(i, 2) for i in np.triu_indices(n, 1))
    t = np.repeat([0, 1], len(p)//2)
    rng = np.random.default_rng(27713)
    g = (rng.uniform(0.8, 1.1, (n, 16, 2)) *
         np.exp(1j * rng.uniform(-2, 2, (n, 16, 2))))
    m = np.zeros((len(p), 16, 4), "c8")
    m[..., [0, 3]] = 1
    v = m.copy()
    v[..., [0, 3]] = g[p] * g[q].conj()
    flag = np.zeros_like(v, bool)
    flag[:, (0, 4, 5, 8, 9, 10, 15)] = True
    flag[(t == 0) & ((p == 2) | (q == 2)), 12, 3] = True
    kw = dict(nant=n, positions=np.column_stack((np.arange(n)*100., np.zeros((n, 2)))),
              minblperant=3, stop_fraction=1., stop_criterion=1e-12, max_iterations=200)

    def run(k, nc=4, **extra):
        ii = [0, 3] if nc == 2 else list(range(nc))
        return b.solve(v[..., ii], m[..., ii], np.ones_like(v[..., ii], "f4"),
                       flag[..., ii], np.zeros(len(p), bool), p, q, t, fillgaps=k,
                       **(kw | extra))

    z, s = run(0), run(2)
    print("B", type(s).__name__, summary(vars(s)))
    x, y = b.fill_gaps(z.gains.copy(), z.flags.copy(), 2)
    print("vs post", x.tobytes() == s.gains.tobytes(), y.tobytes() == s.flags.tobytes(),
          (z.flags & ~s.flags).tobytes() == s.filled.tobytes(), s.filled.sum(),
          "flags per chan", s.flags.sum(axis=(0, 2, 3)))
    for key in ("err", "snr", "kernel_flags", "refant_used"):
        a, c = getattr(z, key), getattr(s, key)
        print(key, a.tobytes() == c.tobytes(), "at 4", c[0, 4, 0] if c.ndim > 1 else c)
    for k in (-1, -1.5, 0, False, 1.5, 2., True, None):
        attempt(("solve", k), lambda: (run(k).filled.sum(), run(k).settings["fillgaps"]))
    print("partial", z.flags[0, 12, 2], s.filled[0, 12, 2], z.flags[1, 12, 2])
    for nc in (1, 2, 4):
        attempt(("nc", nc), lambda: run(2, nc).gains)
    for param in (dict(casa_rules=False), dict(refant=n), dict(solnorm=True),
                  dict(positions=None), dict(refant=[0, 1])):
        attempt(param, lambda: run(2, **param).settings)
    print("B diagnostics", [(name, getattr(z, name), getattr(s, name))
                            for name in ("iterations", "converged_fraction", "used_alternate_refant")])
    flag[(t == 0) & ((p == 0) | (q == 0))] = True
    for k in (1, 2, 3, 99):
        r = run(k)
        print("B no ref", k, r.refant_used.tolist(), r.used_alternate_refant,
              r.filled.sum(axis=(1, 2, 3)).tolist(), r.flags[0, :, 0].all())
    attempt("strict", lambda: run(2, refantmode="strict", positions=None).refant_used)
    flag[:] = True
    dead = run(99)
    print("B all bad", dead.flags.all(), dead.filled.sum(), np.unique(dead.gains),
          dead.refant_used, dead.iterations, dead.converged_fraction)
    return s


def tables(s):
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        ms = build_ms(Path(tmp) / "probe.ms", 27713, 6, 16, [(1, 0, 2)], ["CAL"])
        times = np.array([5e9, 5e9+8])
        tab = b.to_caltable(s, times, np.array([8., 8.]), np.array([1, 1]), field_id=0, ms=ms)
        print("T", type(tab).__name__, list(tab.main), tab.keywords, list(tab.subtables))
        for name, cells in tab.main.items():
            a = np.asarray(cells)
            print(name, summary(a), "at 4", a[0, 4] if a.ndim == 3 else "")
        for key, name in (("gains", "CPARAM"), ("flags", "FLAG"), ("err", "PARAMERR"),
                          ("snr", "SNR")):
            if name in tab.main:
                print(name, getattr(s, key).transpose(0, 2, 1, 3).tobytes() ==
                      np.asarray(tab.main[name]).tobytes())
        attempt("read", lambda: b.table_solutions(tab, 6))
        tab.main["ANTENNA2"] = [2]*6 + [3]*6
        tt, gg, ff, other, ids = b.table_solutions(tab, 7)
        print("read+1", np.unique(gg[:, :, 6]), np.unique(ff[:, :, 6]),
              np.unique(other[:, :, 6]), ids, "snr", other[:, :, :6].tobytes() == s.snr.tobytes(),
              "err", other[:, :, :6].tobytes() == s.err.tobytes())
        # Reading a table with rows out of order, missing and repeated.
        original = tab.main.copy()
        for rows in (list(reversed(range(12))), [7, 2, 0], [7, 2, 0, 2]):
            for name, column in original.items():
                tab.main[name] = [column[i] for i in rows]
            tab.main["ANTENNA2"] = list(range(len(rows)))
            if len(rows) == 4:
                tab.main["CPARAM"][-1] = np.full((16, 2), 17j, "c8")
            a, g, f, h, refs = b.table_solutions(tab, 6)
            print("T order", rows, a.tolist(), refs.tolist(), g[:, 1, 2, 0],
                  "match", [x.tobytes() == y.tobytes()
                            for x, y in ((g, s.gains), (f, s.flags), (h, s.snr))])
        tab.main.update(original)
        attempt("T small", lambda: b.table_solutions(tab, 5))
        model = np.zeros((30, 16, 4), "c8")
        model[..., (0, 3)] = 1
        for kwargs in ({}, dict(solint="int", scan=[1], refant="m000"),
                       dict(average_time=True, model_divided=True), dict(solnorm=True),
                       dict(refant=2), dict(weight_column=None), dict(weight_column="WEIGHT_SPECTRUM"),
                       dict(fillgaps=0), dict(fillgaps=-1), dict(fillgaps=1.5),
                       dict(fillgaps=True), dict(scan=[99]), dict(refant="m099")):
            try:
                kw = dict(model=model, minsnr=0., minblperant=2, weight_column="WEIGHT", fillgaps=2)
                table, sol, info = b.bandpass(ms, **(kw | kwargs))
                print("M", kwargs, sol.gains.shape, summary(sol.settings), summary(info),
                      table.main["ANTENNA2"], table.main["TIME"][0], table.main["INTERVAL"][0],
                      table.main["SCAN_NUMBER"][0])
            except Exception as e:
                print("M", kwargs, type(e).__name__, str(e))
        for holes, snr in (([], 0.), ([], 1.), ([0, 3, 4, 9, 10, 11, 15], 0.)):
            sky = model.copy()
            sky[:, holes] = 0
            kw = dict(model=sky, minsnr=snr, minblperant=2, weight_column="WEIGHT")
            raw_table, raw, _ = b.bandpass(ms, **kw)
            tab, out, _ = b.bandpass(ms, fillgaps=2, **kw)
            a, f = b.fill_gaps(raw.gains.copy(), raw.flags.copy(), 2)
            post = [x.tobytes() == y.tobytes() for x, y in (
                (a, out.gains), (f, out.flags), (raw.flags & ~f, out.filled),
                (raw.err, out.err), (raw.snr, out.snr), (raw.kernel_flags, out.kernel_flags),
            )]
            print("M post", holes, snr, raw.flags.sum(axis=(0, 2, 3)).tolist(),
                  out.flags.sum(axis=(0, 2, 3)).tolist(), out.filled.sum(), post)
            extra = out.filled.any(axis=(0, 2, 3))
            print("M masks", *(np.flatnonzero(b.filled_channels(t, mask)).tolist()
                               for t, mask in ((raw_table, None), (tab, None), (tab, extra))))
            print("M table", [(key, np.asarray(tab.main[key]).tobytes() ==
                               values.transpose(0, 2, 1, 3).tobytes())
                              for key, values in (("CPARAM", a), ("FLAG", f),
                                                  ("SNR", raw.snr), ("PARAMERR", raw.err))])


def paired_inputs():
    # Four integrations, all cross baselines. This calls no CASA tool.
    n = casa_probe.NANT
    p, q = (np.tile(x, 4) for x in np.triu_indices(n, 1))
    pos = np.column_stack((np.arange(n) * 100., np.zeros((n, 2))))
    for kind in ("normal", "zero", "nan"):
        data = np.zeros((4, casa_probe.NC, len(p)), "c8")
        flag = casa_probe.fixture(p, q, kind, data)
        model = np.zeros_like(data)
        model[[0, 3]] = 1
        args = [v.transpose(2, 1, 0).copy()
                for v in (data, model, np.ones(data.shape, "f4"), flag)]
        print("W input", kind, data.shape, int(flag.sum()), int(np.isnan(data).sum()))
        for k in ((0, 1, 2, 3, 4, 99) if kind == "normal" else (0, 1)):
            sol = b.solve(*args, np.zeros(len(p), bool), p, q, np.zeros(len(p), "i4"),
                          nant=n, positions=pos, refant=0, minblperant=2, minsnr=0., fillgaps=k)
            if k == 0:
                raw = sol
            else:
                x, y = b.fill_gaps(raw.gains.copy(), raw.flags.copy(), k)
                assert sol.gains.tobytes() == x.tobytes()
                assert sol.flags.tobytes() == y.tobytes()
                assert sol.filled.tobytes() == (raw.flags & ~y).tobytes()
            patterns = {}
            for a in range(n):
                for h in range(2):
                    mask = "".join(str(int(v)) for v in sol.flags[0, :, a, h])
                    patterns.setdefault(mask, []).append(str(a) + "XY"[h])
            print("W", kind, k, "filled", sol.filled.sum(), patterns,
                  "1X 2:4", sol.gains[0, 2:4, 1, 0].tolist(),
                  "nonfinite", int((~np.isfinite(sol.gains)).sum()))


if __name__ == "__main__":
    tables(arrays())
    paired_inputs()
