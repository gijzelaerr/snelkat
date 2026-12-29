# SPDX-License-Identifier: MIT
"""Compare probe calls at their array boundaries, including values omitted from stdout."""

import sys
from collections import deque
from pathlib import Path

import numpy as np

sys.tracebacklimit = 0
sys.path.insert(0, str(Path(__file__).resolve().parent))

import probes


def words(values):
    return (
        np.ascontiguousarray(values, dtype="<c8").view("<u4").reshape(*values.shape, 2)
    )


def same(name, got, want):
    a, b = np.asarray(got), np.asarray(want)
    if a.dtype != b.dtype or a.shape != b.shape:
        raise AssertionError(f"{name} dtype or shape")
    if a.dtype == object:
        if a.tolist() != b.tolist():
            raise AssertionError(f"{name} values")
    elif a.tobytes() != b.tobytes():
        raise AssertionError(f"{name} byte mismatch")


def check_fill(name, gains, flags, other, mask, before):
    """P16, P50. Permit sign variation only on newly computed NaN components."""
    same(name + " flags", flags, mask)
    if gains.shape != other.shape or gains.dtype != other.dtype:
        raise AssertionError(name + " gains type")
    u, v = words(gains).copy(), words(other).copy()
    nan = np.isnan(u.view("<f4"))
    same(name + " nan mask", nan, np.isnan(v.view("<f4")))
    computed = (np.asarray(before, bool) & ~np.asarray(flags, bool))[..., None]
    u[nan & computed] &= 0x7FFF_FFFF
    v[nan & computed] &= 0x7FFF_FFFF
    same(name + " words", u, v)


def record(solution):
    return {
        k: x.copy() if isinstance(x, np.ndarray) else x
        for k, x in vars(solution).items()
    }


class Capture:
    """Supply probe globals without patching the wheel or changing API inspection."""

    def __init__(self, b, core):
        self.b = b
        self.core = core
        self.results = deque()

    def fill_gaps(self, gains, flags, maxgap):
        before = np.array(flags, bool, copy=True)
        g, f = self.b.fill_gaps(gains, flags, maxgap)
        self.results.append(("fill", g.copy(), f.copy(), before))
        return g, f

    def cal_bandpass_fill_gaps(self, nrow, nchan, npar, maxgap, sol, flag):
        before = np.array(flag, bool, copy=True)
        out = self.core.cal_bandpass_fill_gaps(nrow, nchan, npar, maxgap, sol, flag)
        g = sol.reshape(-1).view("c8").reshape(flag.shape)
        self.results.append(("native", g.copy(), flag.copy(), before))
        return out

    def solve(self, *args, **kwargs):
        out = self.b.solve(*args, **kwargs)
        self.results.append(("solve", record(out)))
        return out

    def bandpass(self, *args, **kwargs):
        table, solution, info = self.b.bandpass(*args, **kwargs)
        self.results.append(("ms", record(solution)))
        self.store_table(table)
        for key in ("frequency", "time_bin"):
            self.results.append((key, info[key].copy()))
        return table, solution, info

    def store_table(self, table):
        for key, values in table.main.items():
            self.results.append((key, np.array(values)))

    def to_caltable(self, *args, **kwargs):
        table = self.b.to_caltable(*args, **kwargs)
        self.store_table(table)
        return table

    def table_solutions(self, *args):
        out = self.b.table_solutions(*args)
        for key, value in enumerate(out):
            self.results.append((f"read-{key}", value.copy()))
        return out

    def replay(self):
        import contextlib
        import io

        gaps, precision, solve, replay = probes.load()
        gaps.b = solve.b = replay.b = self
        gaps._core = precision._core = self
        with contextlib.redirect_stdout(io.StringIO()):
            gaps.edge()
            gaps.special()
            gaps.exceptional_words()
            gaps.random()
            precision.order()
            precision.angles()
            precision.asymmetric()
            solve.tables(solve.arrays())
            solve.paired_inputs()
            check_casa(self, replay)
        return self.results

    def filled_channels(self, table, filled=None):
        return self.b.filled_channels(table, filled)


def check_casa(b, replay):
    """C01–07 use solved input vectors, never a live CASA run."""
    lines = (
        (probes.SPEC / "casa-output-glacier-2.txt")
        .read_text(encoding="utf-8-sig")
        .splitlines()
    )
    tables = {}
    for line in lines:
        if line.startswith("M13 vector "):
            _, _, label, payload = line.split(maxsplit=3)
            tables[label] = replay.decode(payload)
    assert len(tables) == 14
    counts, mismatch = [], []
    for group, limits in replay.TRIALS.items():
        raw, flags = tables[group + "-g0.B"]
        for k in limits:
            label = f"{group}-g{k}.B"
            expected, mask = tables[label]
            g, f = b.fill_gaps(raw.copy(), flags.copy(), k)
            same(label, f, mask)
            assert not (f & ~flags).any()
            filled = flags & ~f
            same(label + " retained", g[~filled], raw[~filled])
            same(label + " CASA retained", g[~filled], expected[~filled])
            assert np.isfinite(g).all()
            assert np.abs(g.astype(complex) - expected).max() == 2**-24
            assert any(
                line.startswith(f"M13 delta {label} ")
                and line.endswith("added 0 other CPARAM/SNR/ERR same True True True")
                for line in lines
            )
            counts.append(int(filled.sum()))
            mismatch.append(int(np.count_nonzero(words(g) != words(expected))))
    assert counts == [14, 38, 74, 122, 122, 74, 73, 14, 2]
    assert mismatch == [1, 2, 2, 2, 2, 4, 1, 1, 1]
    assert tables["normal-n0-d0-g0.B"][1][0, 20, 2].tolist() == [True, True]
    assert tables["normal-n0-d1-g0.B"][1][0, 20, 2].tolist() == [False, True]
    assert tables["nan-n0-d0-g1.B"][1][0, 2:4].all()
    assert words(tables["zero-n0-d0-g1.B"][0])[0, 3, 1, 0].tolist() == [
        0xBF3504F3,
        0x3F3504F3,
    ]


def compare(got, want):
    if len(got) != len(want):
        raise AssertionError(f"event count {len(got)} vs {len(want)}")
    for i, (a, b) in enumerate(zip(got, want, strict=True)):
        name = f"{i} {a[0]}"
        assert a[0] == b[0], name
        if a[0] in ("native", "fill"):
            same(name + " input", a[3], b[3])
            check_fill(name, a[1], a[2], b[1], b[2], b[3])
        elif a[0] in ("solve", "ms"):
            assert a[1].keys() == b[1].keys(), name
            for key in a[1]:
                if key == "settings":
                    assert a[1][key] == b[1][key], name
                else:
                    same(name + " " + key, a[1][key], b[1][key])
        else:
            same(name, a[1], b[1])
    print(len(got), "array and solve events matched")


def baseline():
    from snel import _core, cal_bandpass

    return Capture(cal_bandpass, _core).replay()


if __name__ == "__main__":
    sys.tracebacklimit = 0
    try:
        result = baseline()
        print(len(result), "wheel events")
    except BaseException as exc:  # noqa: BLE001 - keep installed source out of errors
        print(type(exc).__name__, str(exc))
        sys.exit(1)
