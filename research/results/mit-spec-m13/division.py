# SPDX-License-Identifier: MIT
"""Round 4, O08. Wheel outputs below are the reference, including negative controls.

Run from the export as in mit-spec-m13.md. No local package import. The W1
fixture lives alongside this script only during the run. No CASA dependency.
EXPECTED is stdout on the reference wheel. B shows off/on in that order.
The three gain fields are counts by value, counts by bytes and max abs delta.
H covers every main column, keywords and subtables. The four drop controls
vary the new flags and zero weights only in the holes.

Pilot observations on the same W1 before fixing the controls below (off/on
changed gains by value, no filling). With G solint=int, 146 (6.573827249667374e-6)
and 125 with holes. Re-fitting K and G on the holes gave 127, mixing the
original K with that G gave 122 and the refitted K with the original G gave
124. With the original inf priors gap limits 1, 2, 3 gave 129, 141, 141.
The first array replay incorrectly used WEIGHT with priors. At unit sky,
the off replay missed 192 gains even with zero K or a G of all ones or
twos. Unit weights gave zero misses for those three controls and K, G, KG.
Changing interpolation to nearest or reversing the priors did not resolve
the wrong-weight mismatch. The first table-shape assertion compared (T,A,C,H)
to (T*A,C,H). Folding T,A into the row dimension fixed that probe.
"""

import hashlib
import sys
import tempfile
from pathlib import Path

sys.tracebacklimit = 0
HERE = Path(__file__).resolve().parent
SHAPE = (30, 16, 4)
OUT = []


def report(*fields):
    line = " ".join(map(str, fields))
    print(line)
    OUT.append(line)


def same(x, y):
    return x.shape == y.shape and x.dtype == y.dtype and x.tobytes() == y.tobytes()


def changed(x, y):
    """Count changed cells by bytes, including the signs of zeros."""
    assert x.shape == y.shape and x.dtype == y.dtype
    a, b = (np.ascontiguousarray(v).view("u1").reshape(v.size, -1) for v in (x, y))
    return int(np.count_nonzero((a != b).any(axis=1)))


def divide(arrays):
    return cal_gain.model_divided(*(a.copy() for a in arrays))


def precision():
    rng = np.random.default_rng(27713)
    d = rng.normal(size=SHAPE) + 1j * rng.normal(size=SHAPE)
    m = rng.normal(size=SHAPE) + 1j * rng.normal(size=SHAPE)
    w = rng.uniform(0.5, 2.0, SHAPE)
    f = rng.random(SHAPE) < 0.1
    base = (d.astype("c8"), m.astype("c8"), w.astype("f4"), f)
    par = np.zeros(SHAPE, bool)
    par[..., (0, 3)] = True
    good = par & ~f
    ref = divide(base)
    report("P cells", good.sum(), "types", *(a.dtype for a in ref))
    widths = {"base": (), "data": (0,), "model": (1,), "weight": (2,), "all": (0, 1, 2)}
    for label, wide in widths.items():
        args = tuple(x if i in wide else base[i] for i, x in enumerate((d, m, w, f)))
        v, sky, wt, flag = got = divide(args)
        assert all(same(a, b) for a, b in zip(ref, got, strict=True))
        assert same(flag, f) and (sky[good] == 1).all()
        assert all(same(a[~par], b[~par]) for a, b in zip(base, got, strict=True))
        assert same(v[par & f], base[0][par & f]) and same(sky[par & f], base[1][par & f])
        assert (wt[par & f] == 0).all()
        x, y, z = (a[good] for a in args[:3])
        u = y.astype("c16")
        power = u.real**2 + u.imag**2
        # How many complex quotients or real weights differ from the public call?
        report("P", label, "vs-base", *(changed(a, b) for a, b in zip(ref, got, strict=True)),
               "quot", changed(v[good], (x / y).astype("c8")),
               changed(v[good], (x.astype("c16") / u).astype("c8")),
               "wt", *(changed(wt[good], t.astype("f4")) for t in (
                   z * (y.real**2 + y.imag**2), z * power, z * power.astype("f4"))))

    # Correlated components distinguish complex division from multiplication
    # by the conjugate, even when random examples round to the same result.
    rng = np.random.default_rng(27713)
    m = (rng.normal(size=SHAPE) + 1j * rng.normal(size=SHAPE)).astype("c8")
    controls = {"M": m, "iM": 1j * m, "2M": 2 * m, "conj": m.conj(), "real": m.real.astype("c8")}
    for tag, data in controls.items():
        v = divide((data, m, np.ones(SHAPE, "f4"), np.zeros(SHAPE, bool)))[0][par]
        x, y = data[par].astype("c16"), m[par].astype("c16")
        power = y.real**2 + y.imag**2
        report("Q", tag, "component-words", *(changed(v.view("u4"), t.astype("c8").view("u4"))
               for t in (x / y, x * y.conj() / power, x * (y.conj() / power), x * (1 / y))))


def cells():
    # One parallel hand at a time. Include cross-hands with zero/nonzero model.
    shape = (7, 1, 4)
    for h in (0, 3):
        d = np.full(shape, 1 + 2j, "c8")
        m = np.ones(shape, "c8")
        m[..., 1] = 0
        m[..., 2] = 2
        m[:, 0, h] = [1, 2, 0, 2, 2, 1 + 2j, 1e-24]
        w = np.full(shape, 3, "f4")
        w[3, 0, h] = 0
        f = np.zeros(shape, bool)
        f[4, 0, h] = True
        args = d, m, w, f
        got = divide(args)
        for a, b in zip(args, got, strict=True):
            assert same(a[..., 1:3], b[..., 1:3])
        for row in range(shape[0]):
            report("Z", h, row, *(a[row, 0, h].item() for a in got))
    # The flag test can be distinguished from testing the rounded power.
    shape = (10, 1, 4)
    m = np.ones(shape, "c8")
    m[:, 0, 0] = [0, 1e-40, 1e-24, 1e-22, 1e-20, 1e-12, 1e-7, 1e19, 1e20, 1 + 1j]
    extreme = (np.full(shape, 1 + 2j, "c8"), m, np.full(shape, 3, "f4"), np.zeros(shape, bool))
    for name, answer in zip(("D", "M", "W", "F"), divide(extreme), strict=True):
        report("Z range", name, answer[:, 0, 0].tolist())
    for n in (1, 2):
        try:
            divide(tuple(a[..., :n] for a in args))
        except Exception as exc:
            report("Z", n, type(exc).__name__, str(exc))


def packed(obj):
    """Canonical bytes of the logical CalTable contents, never object addresses."""
    if isinstance(obj, dict):
        return ("dict", tuple((k, packed(obj[k])) for k in sorted(obj)))
    if isinstance(obj, (tuple, list)):
        return ("sequence", tuple(map(packed, obj)))
    if obj is None:
        return None
    a = np.asarray(obj)
    if a.dtype.hasobject:
        if isinstance(obj, np.ndarray):
            return "object", obj.shape, packed(obj.tolist())
        raise ValueError(type(obj).__name__)
    return a.dtype.str, a.shape, a.tobytes()


def table_bytes(tab):
    return repr(packed((tab.main, tab.keywords, tab.subtables))).encode("utf-8")


def compare(sol, alt):
    for name in ("gains", "flags", "err", "snr", "filled", "kernel_flags", "refant_used"):
        assert same(getattr(sol, name), getattr(alt, name)), name
    for name in ("iterations", "converged_fraction", "used_alternate_refant"):
        assert getattr(sol, name) == getattr(alt, name), name


def fixture(ms):
    unit = np.zeros(SHAPE, "c8")
    unit[..., (0, 3)] = 1
    common = dict(field_id=0, refant=0, minsnr=0.0, minblperant=2, weight_column="WEIGHT")
    k = cal_delay.gaincal(ms, model=unit.copy(), **common)[0]
    g = cal_gain.gaincal(ms, model=unit.copy(), solint="inf", gaintable=[k], **common)[0]
    with core_ms.open_table(ms) as table:
        d, w, sig, f, fr, p, q, tm = (table.getcol(key) for key in (
            "DATA", "WEIGHT", "SIGMA", "FLAG", "FLAG_ROW", "ANTENNA1", "ANTENNA2", "TIME"))
    with core_ms.open_table(ms / "ANTENNA") as table:
        pos = table.getcol("POSITION")
    assert (sig == 1).all()
    weight = np.broadcast_to(w[:, None], d.shape).copy()
    report("W1", d.shape, "flags", f.sum(), fr.sum())
    reference = {}

    def trial(tag, prior, sky, gap=0, interval="inf", steps=50):
        tables = {"-": [], "K": [k], "G": [g], "KG": [k, g]}[prior]
        kw = dict(**common, gaintable=tables, solint=interval, combine="scan",
                  fillgaps=gap, average_time=False, max_iterations=steps)
        pair = [b.bandpass(ms, model=sky.copy(), model_divided=switch, **kw)
                for switch in (False, True)]
        (off, x, info), (on, y, info2) = pair
        assert same(info["time_bin"], info2["time_bin"])
        bins = np.repeat([0, 1], 15) if interval == "int" else np.zeros(30, int)
        assert np.array_equal(info["time_bin"], bins)
        expected = "SIGMA" if tables else "WEIGHT"
        assert x.settings["weights"] == y.settings["weights"] == expected, (prior, tag)
        if tables:
            model, flag = cal_apply.apply(sky.astype("c8"), f.copy(), tm, p, q,
                                          info["frequency"], tables, direction="corrupt",
                                          interp="linear")
        else:
            model, flag = sky.astype("c8"), f.copy()
        raw = d, model, np.ones_like(d, "f4") if tables else weight, flag
        div = divide(raw)
        check_cells(raw, div)

        def solve(arrays):
            return b.solve(*(a.copy() for a in arrays), fr, p, q, info["time_bin"],
                           nant=6, positions=pos, refant=0, minsnr=0.0, minblperant=2,
                           fillgaps=gap, max_iterations=steps)

        def replay(table, sol, arrays):
            other = solve(arrays)
            compare(sol, other)
            for col, attr in (("CPARAM", "gains"), ("FLAG", "flags"),
                              ("PARAMERR", "err"), ("SNR", "snr")):
                a = getattr(other, attr).transpose(0, 2, 1, 3).reshape(-1, 16, 2)
                assert same(np.asarray(table.main[col]), a), (prior, tag, col)

        replay(off, x, raw)
        replay(on, y, div)
        left, right = table_bytes(off), table_bytes(on)
        assert same(np.asarray(off.main["TIME"]), np.asarray(on.main["TIME"])), (prior, tag)
        report("B", prior, tag, x.settings["weights"], "gain", np.count_nonzero(x.gains != y.gains),
               changed(x.gains, y.gains), float(np.abs(x.gains - y.gains).max()),
               "err/snr", changed(x.err, y.err), changed(x.snr, y.snr),
               "flag", x.flags.sum(), y.flags.sum(), "kernel", x.kernel_flags.sum(),
               y.kernel_flags.sum(), "frac", x.converged_fraction, y.converged_fraction,
               "fill", x.filled.sum(), y.filled.sum(), "table=", left == right, "replay=2")
        if tag == "one":
            reference[prior] = (left, right)
            report("T", prior, "TIME", off.main["TIME"][0], "effective XX", model[0, 0, 0].item())
        if tag in ("c16", "subulp"):
            report("T", prior, tag, "vs-one", left == reference[prior][0], right == reference[prior][1])
        if prior == "KG" and tag in ("one", "holes", "fill2"):
            report("H", tag, *(hashlib.sha256(v).hexdigest() for v in (left, right)))
        if tag == "two" and prior == "-":
            ok = ~flag & (model != 0)
            assert same(div[0][ok], d[ok] * np.float32(0.5))
            assert same(div[2][ok], weight[ok] * np.float32(4))
            report("T two", ok.sum(), "D/2 W*4 verified")
        if tag == "holes":
            holes = np.zeros_like(flag)
            holes[:, 3:5, (0, 3)] = True
            assert same(div[0][holes], d[holes]) and same(div[1][holes], model[holes])
            assert div[3][holes].all() and (div[2][holes] == 0).all()
            report("Z", prior, "newflags", (div[3] & ~flag).sum(), "zeros", holes.sum(),
                   "bad-kernel-channels", np.flatnonzero(y.kernel_flags.any(axis=(0, 2))).tolist())
            for mask, zero in ((False, False), (False, True), (True, False), (True, True)):
                wt, fl = div[2].copy(), div[3].copy()
                if not mask:
                    fl[holes] = flag[holes]
                if not zero:
                    wt[holes] = raw[2][holes]
                z = solve((div[0], div[1], wt, fl))
                report("drop", prior, int(mask), int(zero), z.kernel_flags.sum(),
                       z.converged_fraction, changed(y.gains, z.gains))
        if prior == "KG" and tag == "one":
            arithmetic(raw, div, solve, x, y, weight)
            _, averaged, _ = b.bandpass(ms, model=sky.copy(), model_divided=True,
                                       **(kw | {"average_time": True}))
            report("A average-on", changed(y.gains, averaged.gains))
            # Dividing the original unit sky, then applying priors to it.
            pre = divide((d, sky, raw[2], f))
            before = solve((pre[0], model, pre[2], pre[3]))
            report("A before-priors", changed(x.gains, before.gains), changed(y.gains, before.gains))
        if prior == "-" and tag == "varied":
            for label, idx in (("data", 0), ("model", 1), ("weight", 2)):
                wide = list(raw)
                wide[idx] = wide[idx].astype("f8" if idx == 2 else "c16") * (1 + 2.0**-28)
                compare(x, solve(wide))
                compare(y, solve(divide(wide)))
                report("wide", label, "both-solutions=equal")

    holes = unit.copy()
    holes[:, 3:5] = 0
    one_hand = unit.copy()
    one_hand[:, 3:5, 0] = 0
    partial = unit.copy()
    partial[:15, 3:5] = 0
    rng = np.random.default_rng(27713)
    varied = unit * (rng.normal(size=SHAPE) + 1j * rng.normal(size=SHAPE)).astype("c8")
    for prior in ("-", "KG"):
        trial("one", prior, unit)
        trial("two", prior, unit * 2)
        trial("c16", prior, unit.astype("c16"))
        trial("subulp", prior, unit.astype("c16") * (1 + 2.0**-28))
        trial("varied", prior, varied)
        trial("holes", prior, holes)
        trial("fill2", prior, holes, gap=2)
        trial("XX", prior, one_hand)
        trial("first", prior, partial)
        trial("split", prior, unit, interval="int")
        trial("step1", prior, unit, steps=1)
    for prior in ("K", "G"):
        trial("one", prior, unit)


def check_cells(raw, div):
    # Compare each class against candidate results, including signed zeros.
    d, m, w, f = raw
    v, sky, wt, fl = div
    par = np.zeros(SHAPE, bool)
    par[..., (0, 3)] = True
    skipped = par & (f | (m == 0))
    good = par & ~skipped
    assert same(fl, f | (par & (m == 0)))
    assert same(v[skipped], d[skipped]) and same(sky[skipped], m[skipped])
    assert same(wt[skipped], np.zeros_like(w[skipped]))
    assert all(same(a[~par], b[~par]) for a, b in zip(raw, div, strict=True))
    u = m[good].astype("c16")
    assert same(v[good], (d[good].astype("c16") / u).astype("c8"))
    assert same(sky[good], np.ones_like(m[good]))
    assert same(wt[good], w[good] * (u.real**2 + u.imag**2).astype("f4"))


def arithmetic(raw, div, solve, x, y, weight):
    d, m, w, f = raw
    v, sky, wt, fl = div
    valid = ~f & (m != 0)
    a, u = d[valid], m[valid]
    z = u.astype("c16")
    q = (a.astype("c16") / z).astype("c8")
    power = (z.real**2 + z.imag**2).astype("f4")
    assert same(q, v[valid]) and same(power * w[valid], wt[valid])
    report("A", int(valid.sum()), "quot64/128", changed(v[valid], a / u), changed(v[valid], q),
           "power32/64", changed(wt[valid], u.real**2 + u.imag**2), changed(wt[valid], power))
    for label, data, weights in (
        ("quot64", a / u, power),
        ("power32", q, u.real**2 + u.imag**2),
        ("both32", a / u, u.real**2 + u.imag**2),
        ("no-scale", q, w[valid]),
    ):
        vv, ww = v.copy(), wt.copy()
        vv[valid], ww[valid] = data, weights
        alt = solve((vv, sky, ww, fl))
        report("A", label, "vs-on", changed(y.gains, alt.gains), changed(y.snr, alt.snr))
    wrong = (d, m, weight, f)
    for tag, sol, args in (("off", x, wrong), ("on", y, divide(wrong))):
        alt = solve(args)
        report("A WEIGHT", tag, changed(sol.gains, alt.gains), float(np.abs(sol.gains - alt.gains).max()))


def main():
    report("snel", snel.__version__, "NumPy", np.__version__)
    precision()
    cells()
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        ms = build_ms(Path(tmp) / "probe.ms", 27713, 6, 16, [(1, 0, 2)], ["CAL"])
        fixture(ms)
    # The first line identifies the installation, outside the compatibility gate.
    if OUT[1:] != EXPECTED.splitlines()[1:]:
        raise AssertionError("Results differ from the recorded 0.7.0 run")


EXPECTED = """\
snel 0.7.0 NumPy 2.5.5
P cells 864 types complex64 complex64 float32 bool
P base vs-base 0 0 0 0 quot 612 0 wt 172 227 0
P data vs-base 0 0 0 0 quot 466 466 wt 172 227 0
P model vs-base 0 0 0 0 quot 460 460 wt 412 412 337
P weight vs-base 0 0 0 0 quot 612 0 wt 337 291 229
P all vs-base 0 0 0 0 quot 563 563 wt 441 441 447
Q M component-words 0 521 960 960
Q iM component-words 0 521 960 960
Q 2M component-words 0 521 960 960
Q conj component-words 0 0 0 0
Q real component-words 0 0 0 0
Z 0 0 (1+2j) (1+0j) 3.0 False
Z 0 1 (0.5+1j) (1+0j) 12.0 False
Z 0 2 (1+2j) 0j 0.0 True
Z 0 3 (0.5+1j) (1+0j) 0.0 False
Z 0 4 (1+2j) (2+0j) 0.0 True
Z 0 5 (1+0j) (1+0j) 15.0 False
Z 0 6 (1.0000000138484279e+24+2.0000000276968557e+24j) (1+0j) 0.0 False
Z 3 0 (1+2j) (1+0j) 3.0 False
Z 3 1 (0.5+1j) (1+0j) 12.0 False
Z 3 2 (1+2j) 0j 0.0 True
Z 3 3 (0.5+1j) (1+0j) 0.0 False
Z 3 4 (1+2j) (2+0j) 0.0 True
Z 3 5 (1+0j) (1+0j) 15.0 False
Z 3 6 (1.0000000138484279e+24+2.0000000276968557e+24j) (1+0j) 0.0 False
Z range D [(1+2j), (inf+infj), (1.0000000138484279e+24+2.0000000276968557e+24j), (9.999999778196308e+21+1.9999999556392617e+22j), (1.0000000200408773e+20+2.0000000400817547e+20j), (999999995904+1999999991808j), (10000000+20000000j), (1.0000000328890079e-19+2.0000000657780158e-19j), (9.999999682655225e-21+1.999999936531045e-20j), (1.5+0.5j)]
Z range M [0j, (1+0j), (1+0j), (1+0j), (1+0j), (1+0j), (1+0j), (1+0j), (1+0j), (1+0j)]
Z range W [0.0, 0.0, 0.0, 2.942726775082116e-44, 2.999983830334428e-40, 3.0000001572320573e-24, 2.99999994735501e-14, 3.0000000054977558e+38, inf, 6.0]
Z range F [True, False, False, False, False, False, False, False, False, False]
Z 1 IndexError index 3 is out of bounds for axis 2 with size 1
Z 2 IndexError index 3 is out of bounds for axis 2 with size 2
W1 (30, 16, 4) flags 189 0
B - one WEIGHT gain 0 0 0.0 err/snr 0 0 flag 0 0 kernel 0 0 frac 0.0 0.0 fill 0 0 table= True replay=2
T - TIME 5000000003.925258 effective XX (1+0j)
B - two WEIGHT gain 0 0 0.0 err/snr 0 0 flag 0 0 kernel 0 0 frac 0.0 0.0 fill 0 0 table= True replay=2
T two 856 D/2 W*4 verified
B - c16 WEIGHT gain 0 0 0.0 err/snr 0 0 flag 0 0 kernel 0 0 frac 0.0 0.0 fill 0 0 table= True replay=2
T - c16 vs-one True True
B - subulp WEIGHT gain 0 0 0.0 err/snr 0 0 flag 0 0 kernel 0 0 frac 0.0 0.0 fill 0 0 table= True replay=2
T - subulp vs-one True True
B - varied WEIGHT gain 130 130 2.865500549160477e-17 err/snr 180 180 flag 0 0 kernel 0 0 frac 1.0 1.0 fill 0 0 table= False replay=2
wide data both-solutions=equal
wide model both-solutions=equal
wide weight both-solutions=equal
B - holes WEIGHT gain 0 0 0.0 err/snr 0 0 flag 24 24 kernel 0 12 frac 0.125 0.0 fill 0 0 table= True replay=2
Z - newflags 110 zeros 120 bad-kernel-channels [3, 4]
drop - 0 0 0 0.125 0
drop - 0 1 12 0.0 0
drop - 1 0 12 0.0 0
drop - 1 1 12 0.0 0
B - fill2 WEIGHT gain 0 0 0.0 err/snr 0 0 flag 0 0 kernel 0 12 frac 0.125 0.0 fill 24 24 table= True replay=2
B - XX WEIGHT gain 0 0 0.0 err/snr 12 12 flag 12 24 kernel 0 12 frac 0.125 0.0 fill 0 0 table= False replay=2
B - first WEIGHT gain 0 0 0.0 err/snr 24 24 flag 0 0 kernel 0 0 frac 0.0 0.0 fill 0 0 table= False replay=2
B - split WEIGHT gain 0 0 0.0 err/snr 0 0 flag 14 14 kernel 7 7 frac 0.0 0.0 fill 0 0 table= True replay=2
B - step1 WEIGHT gain 0 0 0.0 err/snr 0 0 flag 0 0 kernel 0 0 frac 0.0 0.0 fill 0 0 table= True replay=2
B KG one SIGMA gain 148 148 2.6973982585332124e-06 err/snr 84 88 flag 0 0 kernel 0 0 frac 0.0 0.0 fill 0 0 table= False replay=2
T KG TIME 5000000003.962617 effective XX (-0.4209737181663513-0.09746336191892624j)
H one 044f87449fbe18e3325c3716a68bb4c669938cec0112ec1f090a8efc9228f532 6da2655147dce36593c38940944c24636aa149d7c67e8c26149e2bbed0a67849
A 856 quot64/128 619 0 power32/64 224 0
A quot64 vs-on 173 111
A power32 vs-on 125 70
A both32 vs-on 171 109
A no-scale vs-on 192 192
A WEIGHT off 192 23.33358383178711
A WEIGHT on 192 23.33358383178711
A average-on 192
A before-priors 0 148
B KG two SIGMA gain 152 152 1.4502435305985273e-06 err/snr 78 88 flag 0 0 kernel 0 0 frac 0.0 0.0 fill 0 0 table= False replay=2
B KG c16 SIGMA gain 148 148 2.6973982585332124e-06 err/snr 84 88 flag 0 0 kernel 0 0 frac 0.0 0.0 fill 0 0 table= False replay=2
T KG c16 vs-one True True
B KG subulp SIGMA gain 148 148 2.6973982585332124e-06 err/snr 84 88 flag 0 0 kernel 0 0 frac 0.0 0.0 fill 0 0 table= False replay=2
T KG subulp vs-one True True
B KG varied SIGMA gain 73 73 5.331201577973843e-07 err/snr 186 183 flag 0 0 kernel 0 0 frac 0.2708333333333333 0.2708333333333333 fill 0 0 table= False replay=2
B KG holes SIGMA gain 129 129 2.6973982585332124e-06 err/snr 70 74 flag 24 24 kernel 0 12 frac 0.125 0.0 fill 0 0 table= False replay=2
H holes eb3c5e544053322ef64832321eb3261b10f829e3f56a25ebc154bee8630e1b19 36a6b6b0aaadb71402837d2dae417fa1bb0dbab6c7e8d578d48c8fd35328ec91
Z KG newflags 110 zeros 120 bad-kernel-channels [3, 4]
drop KG 0 0 0 0.125 0
drop KG 0 1 12 0.0 0
drop KG 1 0 12 0.0 0
drop KG 1 1 12 0.0 0
B KG fill2 SIGMA gain 141 141 2.6973982585332124e-06 err/snr 70 74 flag 0 0 kernel 0 12 frac 0.125 0.0 fill 24 24 table= False replay=2
H fill2 f9e647f825571442c29dfd0f8c4f9b5e43c8d341e0e50bb5e17fb05362211689 d99e5248f4d0ebdb7084feec070b079c804caeaaa37b9f944822ef2d8032c495
B KG XX SIGMA gain 129 129 2.6973982585332124e-06 err/snr 82 86 flag 12 24 kernel 0 12 frac 0.125 0.0 fill 0 0 table= False replay=2
B KG first SIGMA gain 147 147 2.6973982585332124e-06 err/snr 94 98 flag 0 0 kernel 0 0 frac 0.0 0.0 fill 0 0 table= False replay=2
B KG split SIGMA gain 292 292 4.785947112395661e-06 err/snr 119 135 flag 14 14 kernel 7 7 frac 0.0 0.0 fill 0 0 table= False replay=2
B KG step1 SIGMA gain 127 127 3.3717478231665154e-07 err/snr 17 38 flag 0 0 kernel 0 0 frac 0.0 0.0 fill 0 0 table= False replay=2
B K one SIGMA gain 154 154 1.952450247699744e-06 err/snr 67 84 flag 0 0 kernel 0 0 frac 0.0 0.0 fill 0 0 table= False replay=2
T K TIME 5000000003.962617 effective XX (0.172150120139122-0.9850707054138184j)
B G one SIGMA gain 143 143 4.5798715291311964e-06 err/snr 77 84 flag 0 0 kernel 0 0 frac 0.0 0.0 fill 0 0 table= False replay=2
T G TIME 5000000003.962617 effective XX (0.02353762835264206-0.431467205286026j)
"""


if __name__ == "__main__":
    try:
        import numpy as np
        import snel
        from snel import cal_apply, cal_delay, cal_gain, core_ms
        from snel import cal_bandpass as b

        sys.path.insert(0, str(HERE.parents[2] / "tools"))
        from agent_bench import build_ms

        main()
    except BaseException as exc:
        print(type(exc).__name__, str(exc))
        sys.exit(1)
