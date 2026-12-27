# SPDX-License-Identifier: MIT
"""caracal-rows-605 (research/caracal-rows-605.md): what #430 left open against CARACal 1.2.2.

    python rows605.py preflight ROW...          # inputs, tools and room for the rows asked for
    python rows605.py configs OUT_DIR STRATEGY  # snelkat's three configurations (own flags: STRATEGY)
    python rows605.py solutions K_TABLES R_TABLES OUT.json     # CASA tables against snelkat's
    python rows605.py calrows K_MS R_MS OUT.json FIELD...      # corrected calibrators, common cells
    python rows605.py antennas K_MS OUT.json FIELD...          # antennas CARACal has left; exit 6: too few
    python rows605.py save-flags MS OUT.npz FIELD... [--table FLAG_VERSION_TABLE]
    python rows605.py flags K.npz OWN.npz OUT.json
    python rows605.py apply-target CONFIG TABLES MS   # snelkat's own tables on the target MS
    python rows605.py remove PATH...            # this harness's own temporary Measurement Sets
    python rows605.py score                     # result.json, with the frozen readings

Runs with the measured snelkat build's own Python. CARACal, WSClean, QuartiCal and the five image
measures come from caracal-compare-430's scripts, unchanged but for one stop in k.sh.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
H430 = HERE.parent / "caracal-compare-430"
O = Path("/home/gijs/rang-data/outputs")
T = Path(os.environ.get("ROWS605_T", O / "20261229-rows605"))
D_MS = Path("/home/gijs/rang-data/uhf-s/ms/1752418159.ms")
R2 = O / "20261216-caracal-compare-R2/runs"
S0 = O / "20261214-caracal-compare-S0"
CARACAL = Path("/home/gijs/rang-data/oracles/caracal-1.2.2")
QUOTA = 9500
# GB that each row adds at most to what stands when it starts (T starts beside C's 154 GB copy)
ROOM = {"S": 1, "C": 450, "T": 200, "F": 320, "smoke": 100}
EDGES = np.arange(544e6, 1045e6, 100e6)  # the UHF gate's five bins
MIN_CELLS = 0.1  # a bin is read when this share of its cells is unflagged in both arms
MIN_ANTENNAS = 50  # of 63: below this, T and F would repeat R2
LIMITS = {
    "amplitude_median": 0.005,  # |r| - 1 over antennas, channels, hands, intervals
    "phase_median_deg": 0.5,
    "flux_scale": 0.01,  # the array's mean visibility amplitude
}
ROW_LIMIT = 0.02  # corrected Stokes I per bin: the UHF gate's words for CARACal
# CARACal's table suffix, snelkat's name: the last of each term, and the first round
FINAL = {"primary.K1": "K2", "primary.G1": "G2", "primary.B1": "B2",
         "secondary.K1": "Ks2", "secondary.F0": "F"}  # fmt: skip
EARLY = {"primary.K0": "K1", "primary.G0": "G1", "primary.B0": "B1",
         "secondary.K0": "Ks1", "secondary.G0": "Gs1"}  # fmt: skip


def jl(p):
    return json.loads(Path(p).read_text())


def dump(p, d):
    Path(p).write_text(json.dumps(d, indent=1, sort_keys=True) + "\n")


# ---- before anything runs ----------------------------------------------------------------------
def used_gb():
    text = subprocess.run(["quota", "-w"], capture_output=True, text=True, check=False)
    for line in text.stdout.splitlines():
        if line.startswith("/"):
            return int(line.split()[1].rstrip("*")) // 1048576
    sys.exit("no quota line")


def preflight(*rows):
    need = [H430 / "R0s/post/bounds.json", S0 / "venv/bin/python"]
    if "S" in rows:
        need += [R2 / "K/output/caltables", R2 / "R/run/calibrate/summary.json"]
    if set(rows) - {"S"}:
        need += [D_MS / "table.dat", CARACAL / "venv/bin/caracal", CARACAL / "images",
                 S0 / "bdsf-venv/bin/python"]  # fmt: skip
    if gone := [str(p) for p in need if not p.exists()]:
        sys.exit("missing: " + ", ".join(gone))
    used, room = used_gb(), max(ROOM[r] for r in rows)
    print(f"quota {used} GB, rows {' '.join(rows)} need up to {room} GB")
    if used + room > QUOTA:
        sys.exit(f"{used} GB + {room} GB is over {QUOTA} GB")


def configs(out, strategy):
    """snelkat's 1GC (as frozen for R1), the same with its own flags, and the self-calibration."""
    import yaml

    out = Path(out)
    onegc = yaml.safe_load((H430 / "rang-r1.yaml").read_text())
    dump_yaml = lambda name, c: (out / name).write_text(
        yaml.safe_dump(c, sort_keys=False)
    )
    dump_yaml("1gc.yaml", onegc)
    own = {**onegc, "flag": {"strategy": str(strategy)}}
    dump_yaml("own-flag.yaml", {**own, "run": {"stages": ["flag"]}})
    dump_yaml(
        "own-1gc.yaml", {**own, "run": {"stages": ["flag", "calibrate", "apply"]}}
    )
    cal = yaml.safe_load((H430 / "rang-selfcal-r1.yaml").read_text())
    cal["image"]["extra_args"] += ["-major-iteration-mode", "single"]  # as R0s, R2, R3
    dump_yaml("selfcal.yaml", cal)


def remove(*paths):
    """Only Measurement Sets and flag versions that this harness wrote, inside T."""
    for p in map(Path, paths):
        assert p.is_absolute() and T.resolve() in p.resolve().parents, p
        assert p.name.endswith((".ms", ".ms.flagversions")) and not p.is_symlink(), p
        if p.exists():
            shutil.rmtree(p)
            print("removed", p)


# ---- calibration solutions ---------------------------------------------------------------------
def compare_gains(gk, gr, fk, fr, ref=0):
    """CARACal's and snelkat's gains, (interval, antenna, channel, hand), with their flags.

    The phase of a solution is free up to one value per interval, channel and hand. It is fixed by
    antenna `ref`, or where that is flagged by the mean over the antennas.
    """
    ok = ~fk & ~fr & (gk != 0) & (gr != 0)
    r = np.where(ok, gr / np.where(gk == 0, 1, gk), 0)
    mean = r.sum(axis=1, keepdims=True)
    turn = np.where(ok[:, ref : ref + 1], r[:, ref : ref + 1], mean)
    r = r * np.exp(-1j * np.angle(np.where(turn == 0, 1, turn)))
    amp, ph = np.abs(r[ok]), np.abs(np.degrees(np.angle(r[ok])))
    out = {"cells": int(ok.sum()), "only_caracal": int((~fk & fr).sum()),
           "only_snelkat": int((fk & ~fr).sum())}  # fmt: skip
    if not ok.any():
        return out
    n = ok.sum(axis=1)
    m = (np.abs(r).sum(axis=1) / np.maximum(n, 1))[
        n > 0
    ]  # array mean per channel, hand
    return {**out, "amplitude_median": float(np.median(np.abs(amp - 1))),
            "amplitude_p95": float(np.percentile(np.abs(amp - 1), 95)),
            "phase_median_deg": float(np.median(ph)),
            "phase_p95_deg": float(np.percentile(ph, 95)),
            "flux_scale": float(np.median(m) ** 2 - 1)}  # fmt: skip


def within(c):
    """The limits a comparison misses; one without common solutions misses all of them."""
    return [k for k, v in LIMITS.items() if k not in c or abs(c[k]) > v]


def term(table, antennas, times, nu):
    """(interval, antenna, channel, hand) values and flags of one table at `times`."""
    from snel.formats import caltable

    v = [
        caltable.jones_terms(table, a, 0, -1, times, nu, "nearest")
        for a in range(antennas)
    ]
    return np.stack([x[0] for x in v], 1), np.stack([x[1] for x in v], 1)


def with_native_flags(table, antennas, flags):
    """B's own flags: a channel that a tool filled from its neighbours is not a solution."""
    ant, f = table.column("ANTENNA1"), table.flags
    if f.shape[1] == flags.shape[2]:
        for a in range(antennas):
            mine = f[ant == a]
            flags[:, a] |= mine.all(axis=0) if len(mine) else True
    return flags


def chain(tables, names, antennas, times, nu):
    """The product of the terms in `names`, as an apply multiplies them."""
    g, f = 1.0, False
    for n in names:
        v, fl = term(tables[n], antennas, times, nu)
        if tables[n].kind == "B":
            fl = with_native_flags(tables[n], antennas, fl)
        g, f = g * v, f | fl
    return g, f


def solutions(kdir, rdir, out):
    from snel.formats import caltable

    kdir, rdir = Path(kdir), Path(rdir)
    k, r = {}, {}
    for suffix, name in {**EARLY, **FINAL}.items():
        (kp,) = [p for p in kdir.glob(f"*_{suffix}") if p.is_dir()]
        k[name], r[name] = caltable.read(kp), caltable.read(rdir / name)
    antennas = (
        max(int(t.column("ANTENNA1").max()) for t in (*k.values(), *r.values())) + 1
    )
    nu = k["B2"].solution_frequencies(0)
    if not np.allclose(nu, r["B2"].solution_frequencies(0)):
        sys.exit("the two bandpasses are on different channels")
    res = {"antennas": antennas, "limits": LIMITS, "chains": {}, "terms": {}}
    # The chain each calibrator was corrected with (caracal-map.md): fcal K2 G2 B2; gcal, target B2 Ks2 F
    for cal, names, by in (
        ("fcal", ("K2", "G2", "B2"), "G2"),
        ("gcal", ("B2", "Ks2", "F"), "Ks2"),
    ):
        c = compare_gains(*interleave(*(chain(t, names, antennas, np.unique(k[by].column("TIME")), nu)
                                        for t in (k, r))))  # fmt: skip
        res["chains"][cal] = {**c, "missed": within(c)}
    # Reported: the terms share phase and delay freely, so only the chains are read.
    for name, table in k.items():
        times = np.unique(table.column("TIME"))
        pair = (chain(t, (name,), antennas, times, nu) for t in (k, r))
        res["terms"][name] = compare_gains(*interleave(*pair))
    res["agree"] = not any(c["missed"] for c in res["chains"].values())
    dump(out, res)
    print(json.dumps({"agree": res["agree"], **res["chains"]}))


def interleave(a, b):
    return a[0], b[0], a[1], b[1]


# ---- rows of two Measurement Sets --------------------------------------------------------------
def names_of(ms, sub):
    from snel import core_ms

    with core_ms.open_table(f"{ms}/{sub}") as t:
        return [str(x) for x in t.getcol("NAME")]


def keyed_rows(ms, fields):
    """Rows of `fields` and one sorted key each: time (ms), field, antenna pair, all by name."""
    from snel import core_ms

    ants = names_of(ms, "ANTENNA")
    number = np.array([int(a.lstrip("m")) for a in ants])  # MeerKAT names, m000 to m063
    place = np.array(
        [fields.index(f) if f in fields else -1 for f in names_of(ms, "FIELD")]
    )
    with core_ms.open_table(str(ms)) as t:
        f = place[t.getcol("FIELD_ID")]
        a, b = number[t.getcol("ANTENNA1")], number[t.getcol("ANTENNA2")]
        ms_time = np.round(t.getcol("TIME") * 1000).astype(np.int64)
    rows = np.flatnonzero(f >= 0)
    lo, hi = np.minimum(a, b)[rows], np.maximum(a, b)[rows]
    key = np.rec.fromarrays([ms_time[rows], f[rows], lo, hi], names="t,f,a,b")
    order = np.argsort(key, order=("t", "f", "a", "b"))
    key = key[order]
    if len(key) > 1 and np.any(key[1:] == key[:-1]):
        sys.exit(f"{ms}: two rows of one field, time and baseline")
    return rows[order], key


def calrows(kms, rms, out, *fields):
    """Stokes I of the corrected calibrators per bin, over the cells unflagged in both arms."""
    from snel import core_ms

    fields = list(fields)
    (kr, kk), (rr, rk) = keyed_rows(kms, fields), keyed_rows(rms, fields)
    if len(kk) != len(rk) or np.any(kk != rk):
        sys.exit("the two arms hold different calibrator rows")
    with core_ms.open_table(f"{kms}/SPECTRAL_WINDOW") as t:
        nu = t.getcol("CHAN_FREQ")[0]
    which = np.digitize(nu, EDGES) - 1
    nb, nf = len(EDGES) - 1, len(fields)
    s, n = np.zeros((2, nf, nb), complex), np.zeros((nf, nb))
    tot = np.zeros((nf, nb))
    cross = kk["a"] != kk["b"]
    kr, rr, f = kr[cross], rr[cross], kk["f"][cross]
    with core_ms.open_table(str(kms)) as tk, core_ms.open_table(str(rms)) as tr:
        for i in range(0, len(kr), 5000):
            j = slice(i, i + 5000)
            fl = tk.getcol_rows("FLAG", kr[j]) | tr.getcol_rows("FLAG", rr[j])
            ok = ~(fl[..., 0] | fl[..., 3])
            for arm, (t, rows) in enumerate(((tk, kr), (tr, rr))):
                d = t.getcol_rows("CORRECTED_DATA", rows[j])
                d = np.where(ok, (d[..., 0] + d[..., 3]) / 2, 0)
                for b in range(nb):
                    np.add.at(s[arm, :, b], f[j], d[:, which == b].sum(1))
            for b in range(nb):
                np.add.at(n[:, b], f[j], ok[:, which == b].sum(1))
                np.add.at(tot[:, b], f[j], (which == b).sum())
    res = {"edges_hz": EDGES.tolist(), "limit": ROW_LIMIT, "fields": {
        name: read_bins(s[0, q], s[1, q], n[q], tot[q]) for q, name in enumerate(fields)}}  # fmt: skip
    res["agree"] = all(v["agree"] for v in res["fields"].values())
    dump(out, res)
    print(json.dumps(res["fields"]))


def read_bins(sk, sr, n, tot):
    share = n / np.maximum(tot, 1)
    ik, ir = sk.real / np.maximum(n, 1), sr.real / np.maximum(n, 1)
    read = (share >= MIN_CELLS) & (ik != 0)
    d = np.where(read, ir / np.where(ik == 0, 1, ik) - 1, np.nan)
    return {"I_caracal": ik.tolist(), "I_snelkat": ir.tolist(), "share_in_both": share.tolist(),
            "difference": [float(x) if ok else None for x, ok in zip(d, read)],
            "agree": bool(read.any() and np.all(np.abs(d[read]) <= ROW_LIMIT))}  # fmt: skip


def antennas(kms, out, *fields):
    """Antennas with any unflagged calibrator cell after CARACal's crosscal, per field."""
    from snel import core_ms

    names, res = names_of(kms, "ANTENNA"), {}
    for field in fields:
        rows, key = keyed_rows(kms, [field])
        good = set()
        with core_ms.open_table(str(kms)) as t:
            for i in range(0, len(rows), 5000):
                live = ~t.getcol_rows("FLAG", rows[i : i + 5000]).all(axis=(1, 2))
                k = key[i : i + 5000][live]
                k = k[k["a"] != k["b"]]
                good |= set(k["a"].tolist()) | set(k["b"].tolist())
        res[field] = {
            "left": len(good),
            "lost": sorted(set(names) - {f"m{a:03d}" for a in good}),
        }
    few = min(v["left"] for v in res.values())
    dump(out, {"fields": res, "left": few, "enough": few >= MIN_ANTENNAS})
    print(few, "antennas left of", len(names))
    if few < MIN_ANTENNAS:
        sys.exit(6)


# ---- flags -------------------------------------------------------------------------------------
def save_flags(ms, out, *args):
    """FLAG in key order, packed; `--table` reads a flag version (rows as in the MS)."""
    from snel import core_ms

    args = list(args)
    source = ms
    if "--table" in args:
        i = args.index("--table")
        source = args[i + 1]
        del args[i : i + 2]
    rows, key = keyed_rows(ms, args)
    packed, shape = [], None
    with core_ms.open_table(str(source)) as t:
        for i in range(0, len(rows), 5000):
            f = t.getcol_rows("FLAG", rows[i : i + 5000])
            shape = f.shape[1:]
            packed.append(np.packbits(f.reshape(len(f), -1), axis=1))
    np.savez(out, flags=np.concatenate(packed), shape=np.array(shape), fields=np.array(args),
             **{c: key[c] for c in "tfab"})  # fmt: skip


def flags(kfile, ofile, out):
    """Per field: each arm's flagged share of the cross-baselines and how far the two agree."""
    k, o = np.load(kfile), np.load(ofile)
    for c in ("shape", "fields", "t", "f", "a", "b"):
        if not np.array_equal(k[c], o[c]):
            sys.exit(f"the two files differ in {c}")
    cells, res = int(np.prod(k["shape"])), {}
    kf, of, cross = k["flags"], o["flags"], k["a"] != k["b"]
    for q, name in enumerate(k["fields"]):
        rows = np.flatnonzero((k["f"] == q) & cross)
        both = a = b = 0
        for i in range(0, len(rows), 20000):
            x, y = (z[rows[i : i + 20000]] for z in (kf, of))
            a += int(np.bitwise_count(x).sum())
            b += int(np.bitwise_count(y).sum())
            both += int(np.bitwise_count(x & y).sum())
        res[str(name)] = agreement(a, b, both, len(rows) * cells)
    dump(out, res)
    print(json.dumps(res))


def agreement(a, b, both, n):
    either = a + b - both
    return {"cells": n, "caracal": a / n, "snelkat": b / n, "caracal_only": (a - both) / n,
            "snelkat_only": (b - both) / n, "jaccard": both / either if either else 1.0}  # fmt: skip


def apply_target(config, tables, ms):
    """The 1GC configuration's own apply entry for the target, with tables solved on another MS."""
    import yaml
    from snel import applycal

    c = yaml.safe_load(Path(config).read_text())
    (g,) = [x for x in c["apply"]["targets"] if "target" in x["field"]]
    s = applycal.applycal(ms, [str(Path(tables) / n) for n in g["tables"]], interp=g["interp"],
                          gainfield=g["gainfield"], calwt=[c["apply"]["calwt"]],
                          field=c["fields"]["target"])  # fmt: skip
    print(s)


# ---- reading -----------------------------------------------------------------------------------
def reading(res):
    """Section 5's words, from the parts that exist."""
    out = {}
    if "C" in res:
        s, c, a = (res["C"][k] for k in ("solutions", "calrows", "antennas"))
        if not a["enough"]:
            out["C"] = (
                "reported only: CARACal kept too few antennas; rows T and F not run"
            )
        elif s["agree"] and c["agree"]:
            out["C"] = "calibration agrees with CARACal"
        elif c["agree"]:
            out["C"] = (
                "calibrator fluxes agree, the solutions do not within the limits; find the cause"
            )
        else:
            out["C"] = "calibration does not agree with CARACal; find the cause"
    if "T" in res:
        ok = {a: res["T"][a]["comparable"] for a in "KQ"}
        out["T"] = (
            "full chain comparable with CARACal" if ok["K"]
            else "full chain comparable with WSClean + QuartiCal, not with CARACal" if ok["Q"]
            else "full chain not comparable; find the cause")  # fmt: skip
    if "S" in res:
        out["S"] = "reported only (20 of 62 antennas, build 59f73c17)"
    if "F" in res:
        out["F"] = "reported only"
    return out


def score():
    res = {}
    if (T / "S/solutions.json").exists():
        res["S"] = {"solutions": jl(T / "S/solutions.json")}
    if (T / "post/antennas.json").exists():
        want = {k: T / f"post/{k}.json" for k in ("solutions", "calrows", "antennas")}
        if all(p.exists() for p in want.values()):
            res["C"] = {k: jl(p) for k, p in want.items()}
    if (T / "post/read-K.json").exists() and (T / "post/read-Q.json").exists():
        res["T"] = {a: jl(T / f"post/read-{a}.json") for a in "KQ"}
        res["T"]["bounds"] = jl(T / "post/bounds.json")
    if (T / "own/flags-target.json").exists():
        res["F"] = {k: jl(T / f"own/flags-{k}.json") for k in ("calibrators", "target")}
        if (T / "own/post/read-K.json").exists():
            res["F"]["images_against_caracal"] = jl(T / "own/post/read-K.json")
    res["reading"] = reading(res)
    if (T / "build.json").exists():
        res["build"] = jl(T / "build.json")
    dump(T / "result.json", res)
    print(json.dumps(res["reading"]))


if __name__ == "__main__":
    what, args = sys.argv[1] if len(sys.argv) > 1 else "", sys.argv[2:]
    fns = {f.__name__.replace("_", "-"): f for f in (preflight, configs, solutions, calrows, antennas,
           save_flags, flags, apply_target, remove, score)}  # fmt: skip
    if what not in fns:
        sys.exit(__doc__)
    fns[what](*args)
