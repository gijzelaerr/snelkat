# SPDX-License-Identifier: MIT
"""Field boundary checks for O06–09 on a disposable W1 synthetic MS."""

import sys
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np

sys.tracebacklimit = 0
sys.path.insert(0, str(Path(__file__).resolve().parent))

import probes
from compare import same


def field_inputs(ms):
    from snel import cal_delay, cal_gain

    model = np.zeros((30, 16, 4), "c8")
    model[..., (0, 3)] = 1
    common = {"model": model, "minsnr": 0.0, "minblperant": 2}
    k = cal_delay.gaincal(ms, **common)[0]
    g = cal_gain.gaincal(ms, gaintable=[k], **common)[0]
    return dict(common, gaintable=[k, g], fillgaps=2)


def equal_solve(a, b):
    import division as v4

    v4.np = np

    ta, sa, infoa = a
    tb, sb, infob = b
    assert ta.keywords == tb.keywords
    assert ta.main.keys() == tb.main.keys()
    for key in ta.main:
        same(key, ta.main[key], tb.main[key])
    assert v4.table_bytes(ta) == v4.table_bytes(tb)
    assert vars(sa).keys() == vars(sb).keys()
    for key, val in vars(sa).items():
        if isinstance(val, np.ndarray):
            same(key, val, getattr(sb, key))
        else:
            assert val == getattr(sb, key), key
    for key in ("time_bin", "frequency", "intervals", "rows"):
        same(key, infoa[key], infob[key])


def chunks(ms, b, options):
    from snel import cal_apply, cal_bandpass, cal_gain, core_chunks
    from stub import gain

    # Five channels per chunk or fewer, with a two-channel gap across a boundary.
    budget = core_chunks.ChainBudget(
        chunk_bytes=core_chunks.CHAIN_ROW_BYTES * 80
        + core_chunks.CELL_BYTES["chain"] * 600,
        chunk_rows=7,
    )
    model = options["model"].copy()
    for interval in ("inf", "int"):
        for avg, div in ((False, False), (False, True), (True, False), (True, True)):
            model[:] = options["model"]
            boundary = 5 if avg or interval == "int" else 4
            gap = slice(boundary - 1, boundary + 1)
            model[:, gap] = 0
            opts = dict(
                options,
                model=model,
                average_time=avg,
                model_divided=div,
                solint=interval,
            )
            # Observe the double's public calls without patching the installed modules.
            packed = Mock(wraps=cal_apply.pack)
            divided = Mock(wraps=cal_gain.model_divided)
            with (
                patch.object(
                    gain,
                    "cal_apply",
                    Mock(pack=packed, DIRECTIONS=cal_apply.DIRECTIONS),
                ),
                patch.object(
                    gain,
                    "cal_gain",
                    Mock(
                        wraps=cal_gain,
                        META_COLUMNS=cal_gain.META_COLUMNS,
                        model_divided=divided,
                    ),
                ),
            ):
                whole = b.bandpass(ms, **opts)
                assert divided.call_count == int(div)
                packed.reset_mock()
                split = b.bandpass(ms, **opts, budget=budget)
                packed.assert_called_once()
            equal_solve(whole, split)
            equal_solve(split, cal_bandpass.bandpass(ms, **opts, budget=budget))
            if interval == "inf":
                assert whole[1].filled[:, gap].all()
                assert whole[1].filled.sum() == 24
            else:
                # In the second bin antenna 0 also loses channel 6.
                assert whole[1].filled[:, gap].sum(axis=(2, 3)).tolist() == [
                    [12, 12],
                    [10, 10],
                ]
                assert whole[1].flags[1, 4:7, 0].all()
            print("O06/07", interval, avg, div, "one pack, table and diagnostics match")


def direct(ms, b, options):
    """O05/O08, match each observed setting to a public array solve."""
    from snel import cal_gain, core_ms

    with core_ms.open_table(ms) as t:
        v, w, f, fr, p, q = (
            t.getcol(col)
            for col in ("DATA", "WEIGHT", "FLAG", "FLAG_ROW", "ANTENNA1", "ANTENNA2")
        )
    with core_ms.open_table(ms / "ANTENNA") as ant:
        pos = ant.getcol("POSITION")
    model = options["model"].copy()
    model[:, 3:5] = 0
    cells = (v, model, cal_gain.over_channels(w, f.shape), f)
    for md in (False, True):
        _, sol, info = b.bandpass(
            ms,
            model=model,
            minsnr=0.0,
            minblperant=2,
            average_time=False,
            model_divided=md,
        )
        arr = cal_gain.model_divided(*cells) if md else cells
        reference = cal_gain.solve(
            *arr,
            fr,
            p,
            q,
            info["time_bin"],
            nant=len(pos),
            freq_bin=np.arange(16),
            positions=pos,
            minsnr=0.0,
            minblperant=2,
        )
        for name in ("gains", "flags", "err", "snr", "kernel_flags", "refant_used"):
            value = getattr(sol, name)
            same(name, value, getattr(reference, name).astype(value.dtype))
        assert sol.iterations == reference.iterations
        assert sol.converged_fraction == reference.converged_fraction
        print(
            "O05/O08 division", md, "matches direct gain solve", sol.converged_fraction
        )


def division(ms, b, options):
    # The direct MS default is off even when K and G change the effective sky.
    for tables in ([], options["gaintable"]):
        for holes in ([], [3, 4]):
            model = options["model"].copy()
            model[:, holes] = 0
            opts = dict(options, gaintable=tables, model=model, average_time=False)
            plain = b.bandpass(ms, **opts)
            divided = b.bandpass(ms, **opts, model_divided=True)
            equal_solve(plain, b.bandpass(ms, **opts, model_divided=False))
            a, d = plain[1], divided[1]
            expected = (141 if holes else 148) if tables else 0
            assert np.count_nonzero(a.gains != d.gains) == expected
            if holes:
                assert (a.converged_fraction, d.converged_fraction) == (0.125, 0.0)
            print(
                "O08",
                len(tables),
                "prior tables",
                holes,
                "zero channels",
                "different gains",
                np.count_nonzero(a.gains != d.gains),
                "max",
                float(np.max(np.abs(a.gains - d.gains))),
                "fractions",
                a.converged_fraction,
                d.converged_fraction,
            )


def rounds(ms, b, options):
    from snel import core_ms_write

    written = []

    def write(rows, new):
        with core_ms_write.open_table(ms, readonly=False) as t:
            flag = t.getcol("FLAG")
            flag[rows] |= new[..., None]
            t.putcol("FLAG", flag)
        written.append((rows.copy(), new.copy()))

    cfg = {
        "rounds": 1,
        "mode": "quartical",
        "sigma": 3.0,
        "global_sigma": 3.0,
        "persist": 3.0,
        "guard": 1.0,
        "min_cells": 0,
        "tripwire": 1.0,
    }
    model = options["model"].copy()
    model[:, 3:5] = 0
    opts = dict(options, model=model, gaintable=[])
    res = b.bandpass(ms, **opts, solver_flags={"cfg": cfg, "write": write})
    rec = res[2]["solver_flags"]
    assert (
        sum(m.sum() for _, m in written) == rec["added"] == 119 and rec["resolved"] == 1
    )
    equal_solve(res, b.bandpass(ms, **opts))
    print("O09", rec["added"], "added", rec["resolved"], "resolved")
    return res, written


def test_field():
    from snel import cal_bandpass

    from python.snel import cal_bandpass as b

    _, _, solve, _ = probes.load()
    with tempfile.TemporaryDirectory(dir=probes.WORK) as tmp:
        ms = solve.build_ms(Path(tmp) / "probe.ms", 27713, 6, 16, [(1, 0, 2)], ["CAL"])
        opts = field_inputs(ms)
        direct(ms, b, opts)
        chunks(ms, b, opts)
        division(ms, b, opts)
        got, writes = rounds(ms, b, opts)
        with tempfile.TemporaryDirectory(dir=probes.WORK) as other:
            copy = solve.build_ms(
                Path(other) / "probe.ms", 27713, 6, 16, [(1, 0, 2)], ["CAL"]
            )
            ref, expected = rounds(copy, cal_bandpass, opts)
            equal_solve(got, ref)
            for (rows, new), (r, n) in zip(writes, expected, strict=True):
                same("callback rows", rows, r)
                same("callback flags", new, n)


def test_selection():
    from snel import cal_bandpass

    from python.snel import cal_bandpass as b

    _, _, solve, _ = probes.load()
    with tempfile.TemporaryDirectory(dir=probes.WORK) as tmp:
        scans = [(5, 0, 2), (7, 1, 2), (9, 0, 2)]
        ms = solve.build_ms(
            Path(tmp) / "probe.ms", 27713, 6, 16, scans, ["CAL", "OTHER"]
        )
        for opts in (
            {},
            {"scan": [9]},
            {"field_id": 1},
            {"combine": ""},
            {"solint": "int"},
            {"solint": "10s"},
            {"uvrange": ">500m"},
            {"refant": ["m001", "m000"]},
        ):
            rows = 30 if "scan" in opts or "field_id" in opts else 60
            model = np.zeros((rows, 16, 4), "c8")
            model[..., (0, 3)] = 1
            kw = dict(opts, model=model, minsnr=0.0, minblperant=2)
            equal_solve(b.bandpass(ms, **kw), cal_bandpass.bandpass(ms, **kw))
        print("O07 eight selection and interval cases matched")


if __name__ == "__main__":
    try:
        test_field()
        test_selection()
    except BaseException as exc:  # noqa: BLE001 - no installed source in errors
        print(type(exc).__name__, str(exc))
        sys.exit(1)
