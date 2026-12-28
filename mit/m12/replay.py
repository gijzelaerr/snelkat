# SPDX-License-Identifier: MIT
"""M12 release probe driver. Run with the isolated interpreter and -I -B -W ignore."""

import ctypes as ct
import io
import sys
from contextlib import redirect_stdout
from pathlib import Path

sys.tracebacklimit = 0
try:
    import numpy as np
    from snel import _core, cal_bandpass, cal_gain
except BaseException as exc:  # noqa: BLE001 - never display installed source lines
    print(type(exc).__name__, str(exc))
    sys.exit(1)

HERE = Path(__file__).resolve().parent
PROBES = HERE.parents[1] / "research" / "results" / "mit-spec-m12"
SEED = 120275


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def same(actual, expected, label):
    check(
        actual.dtype == expected.dtype and actual.shape == expected.shape,
        label + " layout",
    )
    if actual.tobytes() != expected.tobytes():
        ix = np.flatnonzero(
            actual.view(np.uint8).ravel() != expected.view(np.uint8).ravel()
        )
        raise AssertionError(f"{label}: {len(ix)} bytes differ, first at {ix[0]}")


class Candidate:
    """Test-only Python array bridge to the standalone Rust build."""

    def __init__(self):
        name = {
            "win32": "probe.dll",
            "linux": "libprobe.so",
            "darwin": "libprobe.dylib",
        }[sys.platform]
        lib = ct.CDLL(str(HERE / "target" / "release" / "examples" / name))
        size = ct.c_size_t

        def array(dtype, write=False):
            flags = "C_CONTIGUOUS,ALIGNED" + (",WRITEABLE" if write else "")
            return np.ctypeslib.ndpointer(dtype, ndim=1, flags=flags)

        lib.baseline.argtypes = (
            [size] * 5
            + [array(np.float32)] * 3
            + [array(np.uint8)] * 2
            + [array(np.uint32)] * 4
            + [size, array(np.uint8, True)]
        )
        lib.baseline.restype = None
        lib.reference.argtypes = [size] * 4 + [
            array(np.float64, True),
            array(np.uint8, True),
            array(np.float64),
            array(np.uintp),
            size,
            ct.c_bool,
            array(np.int32, True),
            ct.c_char_p,
        ]
        lib.reference.restype = ct.c_int
        self.lib = lib

    def cal_gain_minblperant(
        self, r, c, t, f, a, d, w, m, fl, row, p, q, tb, fb, k, out
    ):
        if k < 0:
            raise OverflowError("can't convert negative int to unsigned")
        n = r * c
        arrays = d, w, m, fl, row, p, q, tb, fb, out
        check(
            tuple(map(len, arrays))
            == (8 * n, 4 * n, 8 * n, 4 * n, r, r, r, r, c, t * f * a),
            "baseline array lengths",
        )
        for ids, bound in [(p, a), (q, a), (tb, t), (fb, f)]:
            check(ids.size == 0 or ids.max() < bound, "antenna or bin index")
        self.lib.baseline(r, c, t, f, a, d, w, m, fl, row, p, q, tb, fb, k, out)

    def cal_gain_apply_refant(self, t, a, h, c, z, bad, xyz, refs, strict, used):
        n = t * a * h * c
        check(
            (len(z), len(bad), len(xyz), len(used)) == (2 * n, n, a * 3, t),
            "reference lengths",
        )
        ids = np.asarray(refs, np.uintp)
        error = ct.create_string_buffer(128)
        result = self.lib.reference(
            t, a, h, c, z, bad, xyz, ids, ids.size, strict, used, error
        )
        if result < 0:
            raise ValueError(error.value.decode())
        return bool(result)


class Compare:
    """Exercise both implementations on separate, identical output buffers."""

    def __init__(self, candidate):
        self.new = candidate
        self.baselines = self.references = self.complex_cells = 0

    def cal_gain_minblperant(self, *args):
        self.baselines += 1
        want = args[-1].copy()
        _core.cal_gain_minblperant(*args[:-1], want)
        self.new.cal_gain_minblperant(*args)
        same(args[-1], want, f"baseline {self.baselines}")

    def cal_gain_apply_refant(self, t, a, h, c, z, bad, xyz, refs, strict, used):
        self.references += 1
        label = f"reference {self.references} {(t, a, h, c)} {refs} {strict}"
        original = (z.copy(), bad.copy(), used.copy())

        def invoke(api, values):
            sol, flags, ids = values
            try:
                return api.cal_gain_apply_refant(
                    t, a, h, c, sol, flags, xyz, refs, strict, ids
                ), None
            except ValueError as exc:
                return None, str(exc)

        expected = tuple(x.copy() for x in original)
        want = invoke(_core, expected)
        got = invoke(self.new, (z, bad, used))
        check(got == want, f"{label} result {got} vs {want}")
        result, error = got
        for name, x, y, before in zip(
            ("gains", "flags", "used"), (z, bad, used), expected, original
        ):
            same(x, y, f"{label} {name}")
            if error is not None:
                same(x, before, f"{label} changed {name} on error")
        if error is not None:
            raise ValueError(error)
        self.complex_cells += z.size // 2
        return result


def script(name, bindings=None):
    # Bind only the local, supplied probe's import. No changes to the wheel.
    path = PROBES / (name + ".py")
    source = path.read_text(encoding="utf-8")
    scope = {"__name__": "__main__", "__file__": str(path)}
    if bindings:
        line = "from snel import " + ", ".join(bindings)
        check(source.count(line) == 1, "unexpected probe imports")
        source = source.replace(line, "")
        scope.update(bindings)
    with redirect_stdout(io.StringIO()) as output:
        exec(compile(source, str(path), "exec"), scope)  # noqa: S102 - frozen local probes only
    return output.getvalue().splitlines()


def replay(name, bindings):
    saved = (
        (PROBES / (name + "-output-glacier-windows.txt"))
        .read_text(encoding="utf-8-sig")
        .splitlines()
    )
    fresh = script(name)
    tested = script(name, bindings)
    for label, other in [("fresh", fresh), ("saved Windows", saved)]:
        diff = [i + 1 for i, (x, y) in enumerate(zip(tested, other)) if x != y]
        if diff or len(other) != len(tested):
            if label == "saved Windows" and sys.platform != "win32":
                print(name, label, "platform differences at", diff)
                continue
            raise AssertionError(
                f"{name} {label} lines {len(tested)}/{len(other)}, differing {diff}"
            )
    print(
        name,
        len(tested),
        "lines match fresh and saved"
        if sys.platform == "win32"
        else "lines match fresh",
    )
    if name == "reference":
        print(
            *(line for line in tested if line.startswith(("numpy", "continuity"))),
            sep="\n",
        )


def reference_args(z, bad, positions, refs, strict):
    return (
        *z.shape,
        z.view(np.float64).ravel(),
        bad.ravel(),
        positions.ravel(),
        refs,
        strict,
        np.full(len(z), -8, np.int32),
    )


def baseline_args(a, fb, d, m, w, fl, row, p, q, tb, cut):
    r, c, _ = d.shape
    times = int(tb.max()) + 1
    bins = int(fb.max()) + 1
    out = np.full(times * bins * a, 7, np.uint8)
    return (
        r,
        c,
        times,
        bins,
        a,
        d.view(np.float32).ravel(),
        w.ravel(),
        m.view(np.float32).ravel(),
        fl.astype(np.uint8).ravel(),
        row.astype(np.uint8),
        *(np.ascontiguousarray(x, np.uint32) for x in (p, q, tb, fb)),
        cut,
        out,
    )


def amendments(compare):
    # A first success (including after a leading failure) and a continuation
    # in one call. Cartesian product of reference and recipient axes.
    axes = [
        complex(x, y) for x in (0.0, -0.0, 1.0, -1.0) for y in (0.0, -0.0, 1.0, -1.0)
    ]
    pairs = np.array([(p, g) for p in axes for g in axes]).T.copy()
    for strict in (False, True):
        z = np.tile(pairs[None, :, None, :], (3, 1, 1, 1))
        flags = np.zeros(z.shape, np.uint8)
        flags[0] = 1
        args = reference_args(z, flags, np.zeros(6), [0], strict)
        compare.cal_gain_apply_refant(*args)
        check(args[-1].tolist() == [-1, 0, 0], "first success after gap")
    for y, expected in [(2.0**-26, 2), (0.0, 1)]:
        z = np.ones((1, 3, 1, 1), complex)
        pos = np.array([[0.0, 0.0, 0.0], [1.0, y, 0.0], [0.0, 0.0, 1.0]])
        args = reference_args(z, np.array([1, 0, 0], np.uint8), pos, [0], False)
        compare.cal_gain_apply_refant(*args)
        check(args[-1][0] == expected, "squared distance")
    for refs in [[], [0, 3]]:
        z = np.full((1, 2, 3, 1), 1j)
        args = reference_args(z, np.full(z.shape, 7, np.uint8), np.zeros(6), refs, True)
        try:
            compare.cal_gain_apply_refant(*args)
        except ValueError as exc:
            check(str(exc) == "refant list empty or out of range", "validation order")
        else:
            raise AssertionError("accepted invalid arguments")
    print(
        "review 3: signed axes, distances, error priority and untouched buffers passed"
    )


def random_cases(compare):
    rng = np.random.default_rng(SEED)
    mixed = np.random.default_rng(SEED + 1)
    for i in range(256):
        a = int(rng.choice([1, 2, 5, 6, 17, 63, 64, 65, 66, 129]))
        shape = (
            int(rng.integers(1, 10)),
            a,
            1 + (i // 2) % 2,
            int(rng.choice([1, 2, 5, 17])),
        )
        z = rng.standard_normal(shape) + 1j * rng.standard_normal(shape)
        z.ravel()[::47] = 1e-40j
        bad = (rng.random(shape) < 0.2) | (rng.random((*shape[:2], 1, 1)) < 0.36)
        pos = rng.integers(-5, 6, (a, 3)).astype(float)
        refs = rng.integers(a, size=int(rng.integers(1, 6))).tolist()
        compare.cal_gain_apply_refant(
            *reference_args(z, bad.astype(np.uint8) * 7, pos, refs, bool(i % 2))
        )

        r = a * int(rng.integers(1, 20))
        c = int(rng.integers(1, 9))
        p, q = rng.integers(a, size=(2, r))
        tb = np.sort(rng.integers(4, size=r))
        fb = rng.integers(1 + i % 4, size=c)
        d = np.ones((r, c, 4), np.complex64)
        d[rng.random(d.shape) < 0.07] = 0
        m = np.zeros_like(d)
        w = np.ones(d.shape, np.float32)
        w[rng.random(d.shape) < 0.07] = np.nan
        fl = (rng.random(d.shape) < 0.07).astype(np.uint8) * 3
        row = rng.random(r) < 0.12
        args = baseline_args(a, fb, d, m, w, fl, row, p, q, tb, i % 7)
        compare.cal_gain_minblperant(*args)

        # Keep the original sequence intact. Also exercise mixed signs
        # and returning bins together, with independent frequency masks.
        mixed.shuffle(tb)
        w = mixed.integers(-2, 6, d.shape).astype(np.float32)
        args = baseline_args(a, fb, d, m, w, fl, row, p, q, tb, 1 + i % 4)
        compare.cal_gain_minblperant(*args)
    print("random: 256 windows and 256 graphs passed, seed", SEED)
    print("random: 256 shuffled, mixed-weight graphs passed, seed", SEED + 1)


class SolveProbe:
    """Replay Q's public solve with the wheel as the external numerical solver."""

    def __init__(self, compare, kind):
        self.api = compare
        self.kind = kind
        self.staged = 0

    def solve(self, d, m, w, fl, row, p, q, tb, *, nant, **kwargs):
        # Only the public solve handles task-level defaults, invalid arguments
        # and the bypass. Its original response is the Q transcript.
        observed = self.kind.solve(d, m, w, fl, row, p, q, tb, nant=nant, **kwargs)
        if not kwargs.get("casa_rules", True):
            return observed
        nc = d.shape[1]
        band = self.kind is cal_bandpass
        fb = np.arange(nc) if band else np.zeros(nc, int)
        bl = baseline_args(
            nant, fb, d, m, w, fl, row, p, q, tb, kwargs.get("minblperant", 4)
        )
        self.api.cal_gain_minblperant(*bl)
        nt, nf, na = bl[2:5]
        ok = bl[-1].reshape(nt, nf, na).astype(bool)
        if not band:
            same(ok, observed.blperant_ok, "Q G baseline mask")

        # Independently exercise both M12 boundaries with fixed solver
        # settings from the MIT gain and bandpass tests. No installed code
        # is replaced. Compare the complete result with the matching solve.
        settings = {
            "max_iterations": 200,
            "stop_fraction": 1.0,
            "stop_criterion": 1e-12 if band else 1e-10,
        }
        control = self.kind.solve(
            d, m, w, fl, row, p, q, tb, nant=nant, **kwargs, **settings
        )
        mask = ok[tb[:, None], fb, p[:, None]] & ok[tb[:, None], fb, q[:, None]]
        flagged = fl | ~mask[..., None]
        raw = baseline_args(nant, fb, d, m, w, flagged, row, p, q, tb, 0)
        shape = (nt, nf, na)
        gains = np.empty((*shape, 2), np.complex128)
        flags = np.empty(shape, np.int8)
        snr = np.empty(gains.shape, np.float32)
        err = np.empty_like(snr)
        _core.cal_gain_solve(
            *raw[:-2],
            0,
            settings["max_iterations"],
            settings["stop_criterion"],
            settings["stop_fraction"],
            -1,
            gains.view(float).ravel(),
            flags.ravel(),
            snr.ravel(),
            err.ravel(),
        )
        bad = (
            (flags[..., None] != 0)
            | ~ok[..., None]
            | ~(snr > np.float32(kwargs.get("minsnr", 3)))
        )
        z = gains.transpose(0, 2, 3, 1).copy()
        bad = bad.transpose(0, 2, 3, 1).astype(np.uint8, order="C")
        pos = kwargs.get("positions")
        if pos is None:
            pos = np.zeros((na, 3))
        refs = np.atleast_1d(kwargs.get("refant", 0)).tolist()
        strict = kwargs.get("refantmode", "flex") == "strict"
        args = reference_args(z, bad, pos, refs, strict)
        alternate = self.api.cal_gain_apply_refant(*args)
        label = f"{'B' if band else 'G'} solve {self.staged}"
        same(snr, control.snr, label + " snr")
        same(bad.transpose(0, 3, 1, 2).astype(bool), control.flags, label + " flags")
        same(args[-1], control.refant_used, label + " IDs")
        check(alternate == control.used_alternate_refant, label + " alternate")
        same(
            z.transpose(0, 3, 1, 2).astype(control.gains.dtype),
            control.gains,
            label + " gains",
        )
        self.staged += 1
        return observed


def code_review_one(compare, g, b):
    # W7. One changed edge on K5 decides the entire mask at cut four.
    # Exercise the public binding directly, then both staged solve paths.
    p, q = np.triu_indices(5, 1)
    tb = np.zeros(len(p), int)
    pos = np.c_[np.arange(5), np.zeros((5, 2))]
    m = np.zeros((len(p), 2, 4), np.complex64)
    m[..., [0, 3]] = 1
    rng = np.random.default_rng(SEED)
    d = m.copy()
    d += 0.2 * (rng.normal(size=m.shape) + 1j * rng.normal(size=m.shape))
    fl = np.zeros(d.shape, bool)
    row = np.zeros(len(p), bool)
    for xx, yy, expected in [
        (-1, 5, True),
        (5, -1, True),
        (-1, 1, False),
        (0, 5, False),
        (np.nan, 1, False),
    ]:
        w = np.ones(d.shape, np.float32)
        w[0, :, 0] = xx
        w[0, :, 3] = yy
        inputs = d, m, w, fl, row, p, q, tb
        args = baseline_args(5, np.arange(2), *inputs, 4)
        compare.cal_gain_minblperant(*args)
        check(np.all(args[-1] == expected), f"W7 ({xx}, {yy})")
        for kind in (g, b):
            kind.solve(*inputs, nant=5, positions=pos, minblperant=4, minsnr=0)
        print("W7", (xx, yy), "mask", args[-1].tolist(), "G and B passed")

    # With a clean second channel G can keep an edge that B drops in
    # channel zero. Vary which edge and which parallel hand is negative.
    for seed in (SEED, SEED + 1):
        rng = np.random.default_rng(seed)
        for i in range(32):
            order = rng.permutation(len(p))
            w = rng.uniform(1, 5, d.shape).astype(np.float32)
            w[0, 0, 3 * (i % 2)] = -0.5 if i % 4 < 2 else -6
            inputs = d[order], m[order], w, fl, row, p[order], q[order], tb
            for kind in (g, b):
                kind.solve(*inputs, nant=5, positions=pos, minblperant=4, minsnr=0)
        print(
            "W7 shuffled rows, one negative channel: 32 G and 32 B passed, seed", seed
        )

    # Review P2. The three nonconsecutive edges in bin 2 form a triangle.
    d = np.ones((6, 1, 4), np.complex64)
    args = baseline_args(
        3,
        np.arange(1),
        d,
        d.copy(),
        np.ones(d.shape, np.float32),
        np.zeros(d.shape, bool),
        np.zeros(6, bool),
        [0, 0, 1, 1, 2, 1],
        [1, 1, 2, 2, 0, 0],
        np.array([2, 0, 2, 0, 2, 0]),
        2,
    )
    compare.cal_gain_minblperant(*args)
    check(args[-1].tolist() == [0] * 6 + [1] * 3, "interleaved bins")
    print("P2 interleaved bins passed")


def casa_cases(g, b):
    """Use C's in-memory synthetic columns and saved records, never a CASA install."""
    import ast
    import runpy
    from unittest.mock import Mock

    p, q = np.tile(np.triu_indices(6, 1), (1, 6))
    tb = np.repeat(np.arange(6), 15)
    columns = {}
    table = Mock()
    table.table().colnames.return_value = []
    table.table().putcol.side_effect = columns.__setitem__
    c = runpy.run_path(
        str(PROBES / "casa.py"), init_globals={"rows": (p, q, tb), "ct": table}
    )
    offsets = np.array([0.0, 2.0, -3.0, 4.0, -5.0, 6.0])
    pos = [5109224.0, 2006790.0, -3239100.0] + 150 * offsets[:, None] * [1.0, 0.5, 0.2]

    def solve(case, kind, k=3, refs=(0,), mode="flex", cut=0):
        c["populate"](case)
        d, f = [columns[key].T.copy() for key in ["DATA", "FLAG"]]
        w = np.repeat(columns["WEIGHT"].T[:, None], 4, axis=1)
        m = np.zeros_like(d)
        m[..., [0, 3]] = 1
        return kind.solve(
            d,
            m,
            w,
            f,
            columns["FLAG_ROW"],
            p,
            q,
            tb,
            nant=6,
            positions=pos,
            refant=list(refs),
            refantmode=mode,
            minblperant=k,
            minsnr=cut,
        )

    def mask(flags):
        return "/".join("".join(map(str, ch.ravel().astype(int))) for ch in flags)

    records = {}
    for line in (PROBES / "casa-output-glacier-1.txt").read_text().splitlines():
        if line.startswith("M12 "):
            _, name, *data = line.split()
            records.setdefault(name, []).append(data)
    check(sum(map(len, records.values())) == 128 and "done" in records, "C archive")
    slots = missing = noise = 0
    differences = []
    for tag, kind in [("G", g), ("B", b)]:
        cases = [
            ("drop", 3, [0], "flex", [0, 1, 2, 2, 2, 0]),
            ("drop", 3, [0, 5, 1], "flex", [0, 5, 5, 5, 5, 0]),
            ("exhaust", 3, [0, 5], "flex", [0, 5, 3, 3, 3, 0]),
            ("chan", 4, [0], "flex", None),
            ("cells", 5, [0], "flex", None),
            *(("graph", k, [0], "flex", None) for k in (1, 2, 3)),
        ]
        if tag == "G":
            cases.extend(
                [
                    ("drop", 3, [0, 5], "strict", [0, -1, -1, -1, 0, 0]),
                    ("start", 3, [0], "flex", [1, 1, 0, 0, 0, 0]),
                    ("gap", 3, [0], "flex", [0, 1, -1, 1, 0, 0]),
                    ("disjoint", 2, [0], "flex", [0, -1, 0, 0, 0, 0]),
                ]
            )
        else:
            cases.append(("partial", 3, [0], "flex", [0] * 6))
        for case, k, refs, mode, expected in cases:
            name = f"{case}{tag}{mode[0]}{k}" + "".join(f"m{r:03}" for r in refs)
            sol = solve(case, kind, k, refs, mode)
            if expected is not None:
                check(sol.refant_used.tolist() == expected, name + " IDs")
            rows = {int(line[0]): line[1:] for line in records[name]}
            for t, flags in enumerate(sol.flags):
                if t not in rows:
                    missing += 1
                    if not flags.all():
                        differences.append((name, t, "missing in CASA"))
                    continue
                slots += 1
                ids, saved, *phase = rows[t]
                check(ids == "012345", name + " antenna order")
                if mask(flags) != saved:
                    differences.append((name, t, "mask"))
                    continue
                valid = ~flags[0, :, 0]
                got = np.angle(sol.gains[t, 0, :, 0], deg=True)[valid]
                want = np.array(ast.literal_eval(" ".join(phase)))[valid]
                if not np.array_equal(np.round(got.astype(float), 3), want):
                    differences.append((name, t, "phase"))
        uncut = solve("noise", kind)
        level = uncut.snr[0, 0, 3, 0]
        print("C noise", tag, "wheel SNR", float(level))
        for suffix, cut in [
            ("", 0),
            ("below", np.nextafter(level, np.float32(0))),
            ("equal", level),
            ("above", np.nextafter(level, np.float32(np.inf))),
        ]:
            result = solve("noise", kind, cut=cut)
            name = f"noise{tag}f3m000{suffix}"
            saved = records[name][0][-1]
            if mask(result.flags[0]) != saved:
                differences.append((name, 0, "noise mask"))
            noise += 1
    print(
        "C archive:",
        slots,
        "slots compared,",
        missing,
        "missing slots,",
        noise,
        "noise records; 12 empty-string slots outside the array API",
    )
    print("C vs wheel differences", differences)
    expected = {
        *((f"cells{tag}f5m000", t, "mask") for tag in "GB" for t in [3, 4]),
        *(("graphGf1m000", t, "missing in CASA") for t in range(1, 5)),
        ("graphBf1m000", 1, "missing in CASA"),
        ("graphBf1m000", 2, "mask"),
        ("graphBf1m000", 3, "phase"),
        ("partialBf3m000", 1, "phase"),
    }
    check((slots, missing, noise) == (105, 21, 8), "C record count")
    if sys.platform == "win32":
        check(set(differences) == expected, "changed differences vs archived C")


def hand_sweep(compare):
    # T=2, A=2, H=2. Exhaust all 256 two-channel hand-0 patterns,
    # crossing them with all hand-1 patterns at C=1 and exactly zero
    # or one good hand-1 cell at C=2. Also exchange the hands.
    tested = exceptions = 0
    for c in (1, 2):
        n = 4 * c
        masks = (np.arange(2**n)[:, None] >> np.arange(n) & 1).astype(np.uint8)
        if c == 1:
            pairs = [(x, y) for x in masks for y in masks]
        else:
            sparse = masks[masks.sum(axis=1) >= n - 1]
            pairs = [(x, y) for x in masks for y in sparse] + [
                (y, x) for x in masks for y in sparse
            ]
        for x, y in pairs:
            flags = np.stack([x, y]).reshape(2, 2, 2, c).transpose(1, 2, 0, 3).copy()
            for strict in (True, False):
                tested += 1
                z = np.full(flags.shape, 3 + 4j)
                args = reference_args(z, flags.copy(), np.zeros(6), [0], strict)
                compare.cal_gain_apply_refant(*args)
                if y.all():
                    # Is selection identical to a real single-hand call?
                    one = reference_args(
                        z[:, :, :1].copy(),
                        flags[:, :, :1].copy(),
                        np.zeros(6),
                        [0],
                        strict,
                    )
                    _core.cal_gain_apply_refant(*one)
                    two = reference_args(
                        z.copy(), flags.copy(), np.zeros(6), [0], strict
                    )
                    _core.cal_gain_apply_refant(*two)
                    same(one[-1], two[-1], "W17 vs single hand")
                    exceptions += 1
    print("W17:", tested, "cases passed,", exceptions, "fully absent hand 1")


def timing(new):
    from statistics import median
    from time import perf_counter_ns

    def measure(label, prepare, method):
        samples = [[], []]
        for rep in range(13):
            for side in (rep % 2, 1 - rep % 2):
                fn = getattr((_core, new)[side], method)
                args = prepare()
                start = perf_counter_ns()
                fn(*args)
                elapsed = (perf_counter_ns() - start) / 1e6
                if rep >= 2:
                    samples[side].append(elapsed)
        for tag, values in zip(["0.7.0", "M12"], samples):
            print(
                label,
                tag,
                "ms",
                *(f"{v:.4f}" for v in values),
                "median",
                f"{median(values):.4f}",
            )

    rng = np.random.default_rng(SEED)
    compare = Compare(new)
    p, q = np.tile(np.triu_indices(64, 1), (1, 8))
    tb = np.repeat(np.arange(8), 2016)
    shape = (len(p), 64, 4)
    d = np.ones(shape, np.complex64)
    m = np.ones_like(d)
    w = np.ones(shape, np.float32)
    fl = rng.random(shape) < 0.025
    row = rng.random(len(p)) < 0.05
    for bins in [1, 64]:
        args = baseline_args(64, np.arange(64) % bins, d, m, w, fl, row, p, q, tb, 4)
        compare.cal_gain_minblperant(*args)
        measure(f"baseline-{bins}", lambda args=args: args, "cal_gain_minblperant")

    shape = (16, 64, 2, 257)
    z = rng.normal(size=shape) + 1j * rng.normal(size=shape)
    pos = rng.normal(size=(64, 3))
    flags = (rng.random(shape) < 0.05).astype(np.uint8)
    flags[4:7, 0] = 1
    flags[5:8, 1] = 1

    def prepare():
        return reference_args(z.copy(), flags.copy(), pos, [0, 1], False)

    compare.cal_gain_apply_refant(*prepare())
    measure("reference-flex", prepare, "cal_gain_apply_refant")


def main():
    new = Candidate()
    if sys.argv[1:] == ["--time"]:
        timing(new)
        return
    compare = Compare(new)
    for name in ["limits", "reference"]:
        replay(name, {"_core": compare})
    amendments(compare)
    random_cases(compare)
    hand_sweep(compare)
    g = SolveProbe(compare, cal_gain)
    b = SolveProbe(compare, cal_bandpass)
    replay("solve", {"cal_bandpass": b, "cal_gain": g})
    print("staged", g.staged, "G and", b.staged, "B")
    code_review_one(compare, g, b)
    casa_cases(g, b)
    print("staged total", g.staged, "G and", b.staged, "B")
    print(
        "checked",
        compare.baselines,
        "baseline calls,",
        compare.references,
        "reference calls,",
        compare.complex_cells,
        "complex outputs",
    )


if __name__ == "__main__":
    try:
        main()
    except BaseException as exc:  # noqa: BLE001 - never display installed source lines
        print(type(exc).__name__, str(exc))
        sys.exit(1)
