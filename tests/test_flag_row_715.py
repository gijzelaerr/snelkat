# SPDX-License-Identifier: MIT
"""Issue #715 (research/wrong-results-090.md): a row flagged only in
FLAG_ROW is flagged for the flagger. Flagging such a Measurement Set gives
the same FLAG as one whose FLAG already holds those rows, in the flag stage,
the A step (with and without `FlagAhead`) and residual flagging; FLAG_ROW
itself is not written."""

import shutil
from pathlib import Path

import numpy as np
import pytest
from snel import core_chunks, core_ms, core_ms_write, core_writeback, flag_residual
from test_asec_521 import (
    a_step,
    src,  # noqa: F401 (a fixture)
)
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


def test_the_flag_stage_leaves_them_out(tmp_path):
    got = []
    for fold in (False, True):
        ms = make_ms(tmp_path / f"{fold}.ms")
        bad_rows(ms, [3, 40, 41, 100], fold)
        cli("flag", write_config(tmp_path), ms)
        got.append(flags(ms))
    assert np.array_equal(got[0][0], got[1][0])
    assert got[0][0][[3, 40, 41, 100]].all()
    assert np.array_equal(got[0][1], got[1][1]) and got[0][1].sum() == 4


@pytest.mark.parametrize("how", ["off", "ahead"])
def test_the_a_step_leaves_them_out(src, tmp_path, how):  # noqa: F811
    ms0, tables = src
    got = []
    for fold in (False, True):
        ms = Path(shutil.copytree(ms0, tmp_path / f"{fold}" / "x.ms"))
        bad_rows(ms, [24, 54, 90, 118], fold, 1)  # nothing else to flag them for
        _, _, ahead = a_step(ms, tables, how)
        if how == "ahead":  # taken from the tap, not flagged a second time
            assert ahead.taken
        got.append(flags(ms))
    assert np.array_equal(got[0][0], got[1][0])
    assert got[0][0][[24, 54, 90, 118]].all() and got[0][1].sum() == 4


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
