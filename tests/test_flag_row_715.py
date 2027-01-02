# SPDX-License-Identifier: MIT
"""Issue #715 (research/wrong-results-090.md): a row flagged only in
FLAG_ROW is flagged for the flagger. Flagging such a Measurement Set gives
the same FLAG as one whose FLAG already holds those rows, in the flag stage
and residual flagging; apply counts them. FLAG_ROW itself is not written."""

import json
import shutil
from pathlib import Path

import numpy as np
import pytest
from snel import (
    applycal,
    core_chunks,
    core_ms,
    core_ms_write,
    core_writeback,
    flag_residual,
)
from test_asec_521 import src  # noqa: F401 (a fixture)
from test_w2_commands import cli, make_ms, write_config

pytestmark = pytest.mark.skipif(
    not core_ms_write.has_creator(), reason="extension built without the table writer"
)


def bad_rows(ms, rows, fold, factor=30):
    """Rows `rows` of `ms` made `factor` times brighter and flagged in
    FLAG_ROW, and in FLAG too with `fold`."""
    with core_ms_write.open_table(ms, readonly=False) as t:
        for name in ("DATA", "CORRECTED_DATA"):
            if name in t.colnames():
                data = t.getcol(name)
                data[rows] *= factor
                t.putcol(name, data)
        row = np.zeros(t.nrows(), bool)
        row[rows] = True
        t.putcol("FLAG_ROW", row)
        flag = t.getcol("FLAG")
        flag[rows] = bool(fold)
        t.putcol("FLAG", flag)
    return ms


def flags(ms):
    with core_ms.open_table(ms) as t:
        return t.getcol("FLAG"), t.getcol("FLAG_ROW")


def test_with_row_flags_copies_only_when_a_row_needs_it():
    flag = np.zeros((3, 2, 4), bool)
    flag[1] = True
    assert core_chunks.with_row_flags(flag, [False, True, False]) is flag
    out = core_chunks.with_row_flags(flag, [True, True, False])
    assert out is not flag and not flag[0].any()
    assert out[:2].all() and not out[2].any()


@pytest.mark.parametrize(
    "extra",
    ["", ", fields: [fcal]", ", line_safe: {protect: ['0~7'], growfreq: 100}"],
)
def test_the_flag_stage_leaves_them_out(tmp_path, extra):
    """Also with rows outside flag.fields and with protected channels."""
    config = write_config(tmp_path)
    text = config.read_text("utf-8")
    config.write_text(text.replace("strategy.yaml}", "strategy.yaml" + extra + "}"))
    got, counts = [], []
    for fold in (False, True):
        ms = make_ms(tmp_path / f"{fold}.ms")
        bad_rows(ms, [3, 40, 41, 100], fold)
        cli("flag", config, ms)
        got.append(flags(ms))
        run = ms.with_name(ms.name + ".snel-run") / "flag" / "summary.json"
        out = json.loads(run.read_text("utf-8"))
        counts.append([out["flagged_before"], out["flagged_after"]])
    assert counts[0] == counts[1] and counts[0][0] > 0
    if "fields" in extra:  # the rows left out keep their own FLAG
        return
    assert np.array_equal(got[0][0], got[1][0])
    assert got[0][0][[3, 40, 41, 100]].all()
    assert np.array_equal(got[0][1], got[1][1]) and got[0][1].sum() == 4


def test_the_counts_of_a_strategy_that_unflags(tmp_path):
    """FLAG is emptied; the rows of FLAG_ROW stay flagged and are counted,
    per group and for the whole Measurement Set."""
    config = write_config(tmp_path)
    (tmp_path / "strategy.yaml").write_text(
        "strategies:\n  - name: u\n    task: unflag\n", "utf-8"
    )
    text = config.read_text("utf-8")
    config.write_text(text.replace("strategy.yaml}", "strategy.yaml, write: replace}"))
    ms = bad_rows(make_ms(tmp_path / "x.ms"), list(range(48)), False)  # 48 of 240
    cli("flag", config, ms)
    flag, row = flags(ms)
    assert not flag.any() and row.sum() == 48
    run = ms.with_name(ms.name + ".snel-run") / "flag" / "summary.json"
    out = json.loads(run.read_text("utf-8"))
    assert out["flagged_after"] == 0.2
    after = [g["flagged_after"] * g["rows"] for g in out["groups"]]
    assert sum(after) == pytest.approx(48)


@pytest.mark.parametrize("fields", ["", ", fields: [CAL]"])
def test_a_store_counts_them_too(tmp_path, fields):
    """An MSv4 store: the same fractions as its Measurement Set, also with
    rows outside flag.fields."""
    from snel import msv4, msv4_convert

    if not msv4.has_msv4():
        pytest.skip("the [msv4] extra is absent")
    config = write_config(tmp_path)
    text = config.read_text("utf-8")
    config.write_text(text.replace("strategy.yaml}", f"strategy.yaml{fields}}}"))
    ms = bad_rows(make_ms(tmp_path / "x.ms"), [3, 40, 41, 100, 200, 201], False)
    store = tmp_path / "x.ps.zarr"
    msv4_convert.ms_to_store(ms, store)
    got = []
    for data in (ms, store):
        cli("flag", config, data)
        run = data.with_name(data.name + ".snel-run") / "flag" / "summary.json"
        out = json.loads(run.read_text("utf-8"))
        got.append([out["flagged_before"], out["flagged_after"]])
    assert got[0] == got[1] and got[0][0] > 0.1


@pytest.mark.parametrize("chunk_rows", [None, 17])
def test_applycal_counts_them_and_writes_what_casa_writes(tmp_path, src, chunk_rows):  # noqa: F811
    """Standalone apply: the counts take the rows of FLAG_ROW as flagged; the
    column, FLAG and FLAG_ROW are those of a run that does not know them, as
    CASA's applycal writes them (research/c4b-apply-ms.md)."""
    ms0, tables = src
    rows, got = [0, 24, 25, 26, 29], {}
    for how in ("none", "row", "both"):
        ms = Path(shutil.copytree(ms0, tmp_path / how / "x.ms"))
        # the simulated MS has rows of its own in FLAG_ROW: none of them left
        bad_rows(ms, [] if how == "none" else rows, how == "both", 1)
        out = applycal.applycal(
            ms, tables, interp=["linear"] * 2, gainfield=["0"] * 2, calwt=[False],
            field=[0], applymode="calflag", chunk_rows=chunk_rows,
        )  # fmt: skip
        with core_ms.open_table(ms) as t:
            got[how] = out, t.getcol("CORRECTED_DATA"), *flags(ms)
    with core_ms.open_table(ms0) as t:
        was = t.getcol("FLAG")[rows]
    for key in ("cells_flagged_before", "cells_flagged_after"):
        assert got["row"][0][key] == got["both"][0][key]
    extra = (
        got["row"][0]["cells_flagged_before"] - got["none"][0]["cells_flagged_before"]
    )
    assert extra == (~was).sum() > 0
    assert got["row"][1].tobytes() == got["none"][1].tobytes()
    keep = np.setdiff1d(np.arange(len(got["row"][2])), rows)
    assert np.array_equal(got["row"][2][keep], got["none"][2][keep])
    assert np.flatnonzero(got["row"][3]).tolist() == rows


def test_apply_complex_counts_them(tmp_path):
    ms0 = make_ms(tmp_path / "cal.ms")
    cli("calibrate", write_config(tmp_path), ms0)
    run = ms0.with_name("cal.ms.snel-run") / "calibrate" / "summary.json"
    table = json.loads(run.read_text("utf-8"))["tables"][0]
    got = []
    for fold in (False, True):
        ms = Path(shutil.copytree(ms0, tmp_path / f"{fold}.ms"))
        bad_rows(ms, [3, 40, 41, 100], fold, 1)
        out = applycal.apply_complex(ms, table["store"], table["name"], (4, 8))
        got.append((out, *flags(ms)))
    for key in ("cells_flagged_before", "cells_flagged_after"):
        assert got[0][0][key] == got[1][0][key] >= 4
    assert not got[0][1][[3, 40, 41, 100]].all()  # FLAG as CASA writes it
    assert np.array_equal(got[0][2], got[1][2])


def test_residual_flagging_leaves_them_out(tmp_path):
    cfg = {"method": "rang", "sigma": 5.0, "persist": 3.0, "guard": 0.5}
    got = []
    for fold in (False, True):
        ms = make_ms(tmp_path / f"{fold}.ms")
        bad_rows(ms, [3, 40, 41, 100], fold)
        with core_writeback.WriteBack(ms, flag_backup="t", stage="t") as w:
            rows = next(iter(flag_residual._rows_by_scan(w, [0]).values()))
            got.append(flag_residual.flag_block(w, rows, cfg, 4, "DATA", write=False))
    assert np.array_equal(got[0][1], got[1][1]) and got[0][0] == got[1][0]
