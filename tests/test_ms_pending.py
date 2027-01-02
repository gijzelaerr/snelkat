# SPDX-License-Identifier: MIT
"""#682, #690. MAIN read guards, SnelClean model repair and apply interruptions."""

import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from snel import (
    applycal,
    cal_gain,
    core,
    core_fieldcache,
    core_model,
    core_ms,
    core_ms_write,
    core_pipeline,
    core_writeback,
    lightcurve,
    line_stage,
)
from snel.formats import _aipsio, flagversions, weightversions
from test_c4b_applycal import NROW, g_table, make_ms
from test_g6_model import write_fits
from test_g8_snelclean import tiny_ms
from test_spectrum_columns_592 import w1


@pytest.fixture
def ms(tmp_path):
    return w1.make_ms(tmp_path / "tiny.ms", 32, 8, ncorr=4, seed=682)


def column(name="DATA", dtype=9, shape=(4, 8)):
    return {"name": name, "dtype": dtype, "shape": list(shape)}


def record(*columns):
    return {
        "version": 1,
        "nrows": 32,
        "row_digest": "0" * 64,
        "attempts": [{"id": "A7", "operation": "apply", "columns": list(columns)}],
    }


def mark(ms, value):
    with core_ms_write.open_table(ms, readonly=False) as t:
        t.putkeyword(
            "SNEL_PENDING", json.dumps(value) if isinstance(value, dict) else value
        )


def same(a, b):
    assert a.shape == b.shape and a.dtype == b.dtype and a.tobytes() == b.tobytes()


@pytest.mark.parametrize("name,dtype", [("DATA", 9), ("FLAG", 0)])
def test_tiled_and_standard_reads(ms, name, dtype):
    with core_ms.open_table(ms) as t:
        time = t.getcol("TIME")
    mark(ms, record(column(name, dtype)))
    other = shutil.copytree(ms, ms.with_name("copy.ms"))
    match = rf"copy.ms.*SNEL_PENDING.*apply to {name}.*A7.*snel apply.*from DATA"
    for readonly in (True, False):
        with core_ms_write.open_table(other, readonly=readonly) as t:
            with pytest.raises(OSError, match=match):
                t.getcol(name)
            with pytest.raises(OSError, match=match):
                t.getcol_rows(name, [5, 7, 2, 2])
            with pytest.raises(OSError, match=match):
                t.getcol(name, 3, chans=slice(4, 6))
            with pytest.raises(OSError, match=match):
                core_ms.read_array(other, t.getcol, name, 2, 1, allow_undefined=True)
            if not readonly:
                with pytest.raises(OSError, match=match):
                    t.getcell(name, 2)
            same(t.getcol("TIME"), time)
            with pytest.raises(OSError, match=match):
                t.getcol(name, 3, 2)
            with pytest.raises(OSError, match=match):
                t.getcol_rows(name, [])
            for cut in (slice(0, 3), slice(-2, None), slice(0, 8, 6), slice(1, 1)):
                with pytest.raises(OSError, match=match):
                    t.getcol(name, chans=cut)
                with pytest.raises(OSError, match=match):
                    t.getcol_rows(name, [8, 3, 3, 4], cut)
            with pytest.raises(OSError, match=match):
                t.iscelldefined(name, 3)
    with pytest.raises(OSError, match=match):
        core_ms_write.read_cells(other, name, 3)


def test_extension_correlation_slices_and_to_end(ms):
    mark(ms, record(column()))
    t = core.extension().MsTable(str(ms))
    for cut in ([(2, 1), (0, -1)], [(1, 1), (2, -1)]):
        with pytest.raises(OSError, match="A7"):
            t.read("DATA", 2, 1, cut)
        with pytest.raises(OSError, match="A7"):
            t.read_rows("DATA", np.array([2], np.uint64), cut)


def test_field_cache_hit_and_fill(ms):
    rows = np.arange(32)
    with core_fieldcache.active(ms, rows, rows * 0, {"DATA"}) as cache:
        with core_ms.open_table(ms) as t:
            t.getcol_rows("DATA", rows)
        assert cache.stats["hits"] == 1
        mark(ms, record(column()))
        for readonly in (True, False):
            with core_ms_write.open_table(ms, readonly=readonly) as t:
                with pytest.raises(OSError, match="A7"):
                    t.getcol("DATA", 2, 1)
                with pytest.raises(OSError, match="A7"):
                    t.getcol_rows("DATA", [5])
                with pytest.raises(OSError, match="A7"):
                    t.getcol("DATA", 2, 1, slice(5, 8))
                with pytest.raises(OSError, match="A7"):
                    cache.prefill(t, ["DATA"], [0])
        assert cache.stats["hits"] == 1
    with (
        core_fieldcache.active(ms, rows, rows * 0, {"DATA"}),
        core_ms.open_table(ms) as t,
        pytest.raises(OSError, match="A7"),
    ):
        t.getcol_rows("DATA", [3])


def test_only_prefilled_polarisation_flags_survive_a_concurrent_mark(ms):
    rows = np.arange(30)
    with core_fieldcache.active(ms, rows, rows // 10, {"FLAG", "FLAG_ROW"}) as cache:
        with core_ms.known_rows(ms):
            with core_ms.open_table(ms) as t:
                flags = t.getcol("FLAG")
                t.getcol_rows("FLAG", [10])  # cached, outside the snapshot
                assert cache.prefill(t, ("FLAG", "FLAG_ROW"), [0])
            mark(ms, record(column("FLAG", 0)))
            with core_ms.open_table(ms) as t:
                same(t.getcol("FLAG", 2, 3), flags[2:5])
                same(t.getcol_rows("FLAG", [6, 1], slice(2, 5)), flags[[6, 1], 2:5])
                for pick in ([10], [0, 10], [20], [31]):
                    with pytest.raises(OSError, match="A7"):
                        t.getcol_rows("FLAG", pick)
                with pytest.raises(OSError, match="A7"):
                    t.getcol("FLAG")
                with pytest.raises(OSError, match="A7"):
                    cache.prefill(t, ("FLAG", "FLAG_ROW"), [0])
            with (
                core_ms_write.open_table(ms, readonly=False) as w,
                pytest.raises(OSError, match="A7"),
            ):
                w.getcol_rows("FLAG", [0])
        with core_ms.open_table(ms) as t, pytest.raises(OSError, match="A7"):
            t.getcol_rows("FLAG", [0])


def test_missing_column_is_not_a_default(ms):
    mark(ms, record(column("CORRECTED_DATA"), column("WEIGHT_SPECTRUM", 7)))
    for readonly in (True, False):
        with core_ms_write.open_table(ms, readonly=readonly) as t:
            assert "CORRECTED_DATA" not in t.colnames()
            for name in ("CORRECTED_DATA", "WEIGHT_SPECTRUM"):
                with pytest.raises(OSError, match=f"{name}.*A7"):
                    t.getcol(name)
                with pytest.raises(OSError, match=f"{name}.*A7"):
                    t.iscelldefined(name, 2)
                if not readonly:
                    with pytest.raises(OSError, match=f"{name}.*A7"):
                        t.getcell(name, 2)
            assert t.getcol("DATA").shape == (32, 8, 4)
    with pytest.raises(OSError, match="CORRECTED_DATA.*A7"):
        core_ms_write.read_cells(ms, "CORRECTED_DATA", 2)
    with pytest.raises(OSError, match="CORRECTED_DATA.*A7"):
        line_stage._image_data_column(ms)
    with pytest.raises(OSError, match="CORRECTED_DATA.*A7"):
        lightcurve._columns(ms, None, None)
    with pytest.raises(OSError, match="WEIGHT_SPECTRUM.*A7"):
        core_writeback.solve_column(ms, "WEIGHT_SPECTRUM")
    with pytest.raises(OSError, match="WEIGHT_SPECTRUM.*A7"):
        core_pipeline.inspect_ms(ms)
    assert lightcurve._columns(ms, "DATA", None, "unit") == ("DATA", None, None)


def test_undefined_sample_cannot_authorise_weight_fallback(ms):
    with core_ms_write.open_table(ms, readonly=False) as t:
        t.addcols(
            core_ms_write.makearrcoldesc(
                "WEIGHT_SPECTRUM", 0.0, ndim=2, valuetype="float"
            )
        )
    mark(ms, record(column("WEIGHT_SPECTRUM", 7)))
    with core_ms.open_table(ms) as t:
        with pytest.raises(OSError, match="WEIGHT_SPECTRUM.*A7"):
            t.iscelldefined("WEIGHT_SPECTRUM", 0)
        with pytest.raises(OSError, match="WEIGHT_SPECTRUM.*A7"):
            core_pipeline._weight_spectrum_state(ms, t, np.zeros(32), (8, 4))
    with pytest.raises(OSError, match="WEIGHT_SPECTRUM.*A7"):
        core_writeback.solve_column(ms, "WEIGHT_SPECTRUM")


def test_weighted_apply_checks_planned_spectrum_before_fallback(tmp_path):
    path = make_ms(tmp_path / "weighted.ms")
    gain = g_table(path)
    mark(path, record(column("SIGMA_SPECTRUM", 7)) | {"nrows": NROW})
    with pytest.raises(OSError, match="SIGMA_SPECTRUM.*A7"):
        applycal.applycal(path, [gain], calwt=[True])
    with core_ms.open_table(path) as t:
        assert "CORRECTED_DATA" not in t.colnames()


def test_only_public_main_keyword_counts(ms):
    with core_ms.open_table(ms) as t:
        before = t.getcol("DATA")
    with core_ms_write.open_table(ms, readonly=False) as t:
        t.putcolkeyword("DATA", "SNEL_PENDING", "{")
        t.putkeyword("UNRELATED", {"SNEL_PENDING": "not a mark"})
    with core_ms.open_table(ms) as t:
        same(t.getcol("DATA"), before)


def test_multifile_cell_reader_and_sliced_retry(tmp_path):
    path = tmp_path / "container.ms"
    data = (
        np.arange(32 * 8 * 4, dtype=np.float32).astype(np.complex64).reshape(32, 8, 4)
    )
    desc = core_ms_write.makearrcoldesc("DATA", 0j, ndim=2, valuetype="complex")
    with core_ms_write.create_table(path, [desc], nrow=32, multifile=True) as t:
        t.putcol("DATA", data)
    mark(path, record(column()))
    with pytest.raises(OSError, match="container.ms.*A7"):
        core_ms_write.read_cells(path, "DATA", 2)
    with core_ms_write.open_table(path, readonly=False) as t:
        with pytest.raises(OSError, match="container.ms.*A7"):
            t.getcol("DATA")
        with pytest.raises(OSError, match="container.ms.*A7"):
            t.getcol("DATA", 2, 2, slice(0, 2))


def test_row_weights_and_scalar_flags(ms):
    mark(ms, record(column("WEIGHT", 7, [4]), column("FLAG_ROW", 0, [])))
    with core_ms.open_table(ms) as t:
        for name in ("WEIGHT", "FLAG_ROW"):
            with pytest.raises(OSError, match="A7"):
                t.getcol(name, 3, 1)
        with pytest.raises(OSError, match="A7"):
            t.getcol("WEIGHT", chans=slice(2, 4))


@pytest.mark.parametrize(
    "value,why",
    [
        (123, "string"),
        ("{", "SNEL_PENDING"),
        ({"version": 99}, "unknown version"),
        (record(column()) | {"nrows": 31}, "row count"),
        (record(column()) | {"row_digest": ""}, "row_digest"),
        (record(column(dtype=7)), "type"),
        (record(column(shape=[4, 9])), "shape"),
        (record(column(), column()), "duplicate"),
        (record(column() | {"runs": []}), "unknown field"),
        (record(column(shape=[0, 8])), "invalid shape"),
        (record(column(shape=[4, 8, 1])), "invalid shape"),
        (record(column(dtype=-1)), "SNEL_PENDING"),
        (record(column("")), "empty"),
        (record(), "missing"),
        (record() | {"attempts": []}, "no attempts"),
        (record(column()) | {"row_digest": "F" * 64}, "row_digest"),
        (" " * 65536, "64 KiB"),
    ],
)
def test_invalid_keyword_fails_closed(ms, value, why):
    mark(ms, value)
    with pytest.raises(OSError, match=why):
        core_ms.open_table(ms)
    with pytest.raises(OSError, match=why):
        core_ms_write.read_cells(ms, "TIME")


@pytest.mark.parametrize(
    "second",
    [
        {"id": "A7", "operation": "test", "columns": [column("OTHER")]},
        {"id": "A8", "operation": "test", "columns": [column()]},
        {"id": "A8", "operation": " ", "columns": [column("OTHER")]},
    ],
)
def test_invalid_attempts(ms, second):
    p = record(column())
    p["attempts"].append(second)
    mark(ms, p)
    with pytest.raises(OSError, match="SNEL_PENDING"):
        core_ms.open_table(ms)


ROW_IDS = [
    "TIME",
    "ANTENNA1",
    "ANTENNA2",
    "FIELD_ID",
    "DATA_DESC_ID",
    "SCAN_NUMBER",
    "ARRAY_ID",
    "OBSERVATION_ID",
    "FEED1",
    "FEED2",
]


def _row_digest(ms):
    names = ROW_IDS
    with core_ms.open_table(ms) as t:
        rows = np.empty(
            t.nrows, dtype=[(n, "<f8" if n == "TIME" else "<i4") for n in names]
        )
        for name in names:
            rows[name] = t.getcol(name)
    return hashlib.sha256(rows.tobytes()).hexdigest()


def test_python_model_requires_matching_rerun(tmp_path, monkeypatch):
    ms = tiny_ms(tmp_path / "x.ms")
    sky = tmp_path / "sky"
    image = np.zeros((32, 32))
    image[16, 16] = 1.5
    write_fits(f"{sky}-model.fits", image, 2.0 / 3600, (0.0, -1.0))
    with core_ms_write.open_table(ms, readonly=False) as t:
        n = t.nrows()
        t.putcol("SCAN_NUMBER", np.arange(n, dtype=np.int32) % 2 + 1)
    old = np.full((n, 8, 4), 5 + 7j, np.complex64)
    with core_writeback.WriteBack(ms, stage="test") as w:
        w.ensure_column("MODEL_DATA", init="zero")
        w.write("MODEL_DATA", 0, old)

    def predict(scan=1, hi=7):
        core_model.write_model_data(
            ms, sky, 0, scans=[scan], channel_range=(1, hi), chunk_rows=24
        )

    # Construct a retry record independently from the Rust encoder. Use
    # the actual Python call text and selection from the uninterrupted run.
    p = record(column("MODEL_DATA")) | {"nrows": n, "row_digest": _row_digest(ms)}
    write = core_model._write_session

    def capture(w, pred, rows, *args):
        selection = np.array([len(rows), *rows, *pred["mapped"]], dtype="<u8")
        key = hashlib.sha256(selection.tobytes()).hexdigest()
        p["attempts"][0]["operation"] = f"model update {key} | {args[-1]}"
        return write(w, pred, rows, *args)

    with monkeypatch.context() as patch:
        patch.setattr(core_model, "_write_session", capture)
        predict()
    with core_ms.open_table(ms) as t:
        expected = t.getcol("MODEL_DATA")
    assert np.all(expected[::2, 1:7, 1:3] == 0)
    assert np.allclose(expected[::2, 1:7, 0], 1.5, atol=1e-5)
    same(expected[1::2], old[1::2])
    same(expected[:, [0, 7]], old[:, [0, 7]])
    with core_ms_write.open_table(ms, readonly=False) as t:
        t.putcol("MODEL_DATA", old[24:], 24)
    mark(ms, p)
    with pytest.raises(OSError, match=r"MODEL_DATA.*rerun .*write_model_data.*sky"):
        cal_gain.gaincal(ms, weight_column=None)
    for opts in ({"scan": 2}, {"hi": 4}):
        with pytest.raises(OSError, match="MODEL_DATA.*A7"):
            predict(**opts)
        assert json.loads(_aipsio.table_keywords(ms)["SNEL_PENDING"]) == p
    predict()
    kw = _aipsio.table_keywords(ms)
    assert kw["SNEL_REV"] == 4 and "SNEL_PENDING" not in kw
    with core_ms.open_table(ms) as t:
        same(t.getcol("MODEL_DATA"), expected)


@pytest.mark.parametrize("name", ROW_IDS)
def test_python_model_rejects_changed_row_identity_before_add(tmp_path, name):
    ms = tiny_ms(tmp_path / "a.ms")
    sky = tmp_path / "sky"
    write_fits(f"{sky}-model.fits", np.eye(32), 2.0 / 3600, (0.0, -1.0))
    with core_ms.open_table(ms) as t:
        n = t.nrows
        last = t.getcol(name, n - 1, 1)
    p = record(column("OTHER", shape=[4, 8])) | {
        "nrows": n,
        "row_digest": _row_digest(ms),
    }
    mark(ms, p)
    with core_ms_write.open_table(ms, readonly=False) as t:
        t.putcol(name, last + 1, n - 1)
    before = (ms / "table.dat").read_bytes()
    # A row of an unknown data description is refused before the digest is read.
    unknown = (core_writeback.UnsupportedLayout, "no DATA_DESCRIPTION row")
    changed = (OSError, "ordered row identifiers changed")
    error, match = unknown if name == "DATA_DESC_ID" else changed
    with pytest.raises(error, match=match):
        core_model.write_model_data(ms, sky, 0, column="ALT_SKY")
    assert (ms / "table.dat").read_bytes() == before
    with core_ms_write.open_table(ms, readonly=False) as t:
        t.putcol(name, last, n - 1)
    core_model.write_model_data(ms, sky, 0, column="ALT_SKY")
    kw = _aipsio.table_keywords(ms)
    assert kw["SNEL_REV"] == 2 and json.loads(kw["SNEL_PENDING"]) == p
    with core_ms.open_table(ms) as t:
        assert np.any(t.getcol("ALT_SKY") != 0)


def test_joint_preflight_before_mark_or_add(tmp_path):
    a = tiny_ms(tmp_path / "a.ms")
    b = shutil.copytree(a, tmp_path / "b.ms")
    image = np.eye(32)
    write_fits(tmp_path / "m-model.fits", image, 2.0 / 3600, (0.0, -1.0))
    opts = [
        "-predict",
        "-name",
        str(tmp_path / "m"),
        "-model-column",
        "CUSTOM",
        "-j",
        "1",
        str(a),
    ]
    with core_ms_write.open_table(b, readonly=False) as t:
        t.addcols(
            core_ms_write.makearrcoldesc("CUSTOM", 0.0, shape=[8, 4], valuetype="float")
        )
    before = [
        (ms / file).read_bytes()
        for ms in (a, b)
        for file in ("table.dat", "table.lock")
    ]
    for bad in (str(b), str(a) + "/."):
        assert core.extension().snelclean_main([*opts, bad]) == 2
        assert before == [
            (ms / file).read_bytes()
            for ms in (a, b)
            for file in ("table.dat", "table.lock")
        ]


def _kill_model(args, at, hit=1):
    _kill_at(
        "snelclean::predict::tests::interrupted_child",
        at,
        hit,
        MODEL_TEST_ARGS=json.dumps(args),
    )


def _kill_at(test, at, hit=1, **env):
    with subprocess.Popen(
        [
            os.environ["MODEL_TEST_BIN"],
            "--exact",
            test,
            "--nocapture",
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        env=dict(
            os.environ,
            **env,
            MODEL_KILL_AT=at,
            MODEL_HIT=str(hit),
        ),
    ) as child:
        try:
            for line in child.stdout:
                if line.strip().endswith("MODEL PAUSED"):
                    break
            else:
                pytest.fail(f"did not reach {at} {hit}")
        finally:
            child.kill()
            child.wait(timeout=15)


needs_test_bin = pytest.mark.skipif(
    not os.environ.get("MODEL_TEST_BIN"),
    reason="set MODEL_TEST_BIN to the cargo test --lib executable for cross-language kills",
)


@needs_test_bin
@pytest.mark.parametrize("existing", [True, False])
@pytest.mark.parametrize("predict_only", [True, False])
def test_killed_snelclean_refuses_gaincal(tmp_path, existing, predict_only):
    """Use the Rust unit test's barrier. No fault injection in shipped binaries."""
    seed = tiny_ms(tmp_path / "seed.ms")
    ms = tmp_path / "live.ms"
    sky = tmp_path / "sky"
    image = np.zeros((64, 64))
    image[32, 32] = 1.5
    write_fits(f"{sky}-model.fits", image, 4.0 / 3600, (0.0, -1.0))
    args = (
        ["-predict"]
        if predict_only
        else [
            "-size",
            "64",
            "64",
            "-scale",
            "4asec",
            "-niter",
            "2",
            "-weight",
            "natural",
        ]
    )
    args += ["-j", "1", "-name", str(sky), "-channel-range", "1", "5", str(ms)]
    with core_ms_write.open_table(seed, readonly=False) as t:
        n = t.nrows()
        ant = t.getcol("ANTENNA2").copy()
        ant[0] = t.getcol("ANTENNA1", 0, 1)[0]
        t.putcol("ANTENNA2", ant)
    if existing:
        with core_writeback.WriteBack(seed, stage="test") as w:
            w.ensure_column("MODEL_DATA", init="zero")
            w.write("MODEL_DATA", 0, np.full((n, 8, 4), 5 + 7j, np.complex64))
    with core_ms.open_table(seed) as t:
        data = t.getcol("DATA")
    shutil.copytree(seed, ms)
    assert core.extension().snelclean_main(args) == 0
    with core_ms.open_table(ms) as t:
        expected = t.getcol("MODEL_DATA")
    cuts = [
        ("begin after rename", 1),
        ("finish before rename", 1),
        ("data before sync", 1),
        ("data after sync", 1),
    ]
    if not existing:
        cuts.extend(
            (at, 1)
            for at in (
                "add before",
                "add after",
                "schema before flush",
                "schema before rename",
                "schema after rename",
                "schema after flush",
            )
        )
    last = (n - 1 + 31) // 32 + int(not existing)
    for hit in (1, last):
        cuts.extend(
            (at, hit)
            for at in (
                "put before",
                "put after",
                "chunk before flush",
                "chunk after flush",
            )
        )
    for at, hit in cuts:
        shutil.rmtree(ms)
        shutil.copytree(seed, ms)
        _kill_model(args, at, hit)
        assert (
            _row_digest(ms)
            == json.loads(_aipsio.table_keywords(ms)["SNEL_PENDING"])["row_digest"]
        )
        with pytest.raises(
            OSError, match=r"MODEL_DATA.*rerun .snelclean .*channel-range 1 5"
        ):
            cal_gain.gaincal(ms, weight_column=None)
        with core_ms.open_table(ms) as t:
            with pytest.raises(OSError, match="SNEL_PENDING"):
                t.getcol("MODEL_DATA", 1, 1, slice(1, 2))
            with pytest.raises(OSError, match="SNEL_PENDING"):
                t.getcol("MODEL_DATA", 0, 1)
            with pytest.raises(OSError, match="SNEL_PENDING"):
                t.getcol("MODEL_DATA", chans=slice(5, 8))
            same(t.getcol("DATA"), data)
        assert core.extension().snelclean_main(args) == 0
        with core_ms.open_table(ms) as t:
            same(t.getcol("MODEL_DATA"), expected)
            same(t.getcol("DATA"), data)
        assert "SNEL_PENDING" not in _aipsio.table_keywords(ms)


@needs_test_bin
def test_joint_retry_checks_unselected_initialization_before_mark(tmp_path, capfd):
    """#669 and #682. A created column still needs every row zeroed on retry."""
    a = tiny_ms(tmp_path / "a.ms")
    b = shutil.copytree(a, tmp_path / "b.ms")
    with core_ms_write.open_table(b, readonly=False) as t:
        t.putcol("FIELD_ID", np.ones(t.nrows(), np.int32))
    sky = tmp_path / "sky"
    write_fits(f"{sky}-model.fits", np.eye(32), 2.0 / 3600, (0.0, -1.0))
    args = ["-predict", "-name", str(sky), "-field", "0", "-j", "1", str(a), str(b)]
    old = set(b.glob("table.f*_TSM*"))
    _kill_model(args, "schema after flush", 2)
    (tile,) = set(b.glob("table.f*_TSM*")) - old

    def snapshot():
        return {
            p: p.read_bytes() for ms in (a, b) for p in ms.rglob("*") if p.is_file()
        }

    before = snapshot()
    mode = tile.stat().st_mode
    tile.chmod(0o444)
    try:
        if os.access(tile, os.W_OK):
            pytest.skip("read-only tile is writable by this user")
        capfd.readouterr()
        assert core.extension().snelclean_main(args) == 2
        assert tile.name in capfd.readouterr().err
        assert snapshot() == before
    finally:
        tile.chmod(mode)
    assert core.extension().snelclean_main(args) == 0
    for ms in (a, b):
        assert "SNEL_PENDING" not in _aipsio.table_keywords(ms)
    with core_ms.open_table(b) as t:
        assert not t.getcol("MODEL_DATA").any()


@needs_test_bin
def test_joint_kill_local_rows_and_gaincal(tmp_path):
    seed = tiny_ms(tmp_path / "seed.ms")
    a, b = tmp_path / "a.ms", tmp_path / "b.ms"
    sky = tmp_path / "two fields"
    image = np.zeros((64, 64))
    image[32, 32] = 1.5
    write_fits(f"{sky}-model.fits", image, 4.0 / 3600, (0.0, -1.0))
    args = ["-predict", "-name", str(sky), "-j", "1", str(a), str(b)]
    with core_writeback.WriteBack(seed, stage="test") as w:
        w.ensure_column("MODEL_DATA", init="zero")
    expected = {}
    for cut in (None, "begin after rename", "finish after rename"):
        for skip, ms in enumerate((a, b)):
            if ms.exists():
                shutil.rmtree(ms)
            shutil.copytree(seed, ms)
            with core_ms_write.open_table(ms, readonly=False) as t:
                one = t.getcol("ANTENNA1", skip, 1)
                t.putcol("ANTENNA2", one, skip)
        if cut:
            _kill_model(args, cut, 2 if cut.startswith("begin") else 1)
            ids = set()
            for skip, ms in enumerate((a, b)):
                if cut.startswith("finish") and ms == a:
                    with core_ms.open_table(ms) as t:
                        same(t.getcol("MODEL_DATA"), expected[ms])
                    continue
                p = json.loads(_aipsio.table_keywords(ms)["SNEL_PENDING"])
                ids.add(p["attempts"][0]["id"])
                with pytest.raises(OSError, match="SNEL_PENDING.*a.ms.*b.ms"):
                    cal_gain.gaincal(ms, weight_column=None)
                with core_ms.open_table(ms) as t:
                    with pytest.raises(OSError, match="SNEL_PENDING"):
                        t.getcol("MODEL_DATA", skip, 1)
                    with pytest.raises(OSError, match="SNEL_PENDING"):
                        t.getcol("MODEL_DATA", 1 - skip, 1)
            assert len(ids) == 1
        assert core.extension().snelclean_main(args) == 0
        for ms in (a, b):
            assert "SNEL_PENDING" not in _aipsio.table_keywords(ms)
            with core_ms.open_table(ms) as t:
                result = t.getcol("MODEL_DATA")
                if cut:
                    same(result, expected[ms])
                else:
                    expected[ms] = result


def _prepare_command(root, kind):
    from test_c2e_calibrate import CONFIG, calibrator_ms
    from test_selfcal_io import selfcal_fixture
    from test_w2_commands import STRATEGY, cli, write_config
    from test_w2_commands import make_ms as pipeline_ms

    root.mkdir(exist_ok=True)
    ms = root / "x.ms"
    config = root / "config.yaml"
    if kind == "fused":
        selfcal_fixture(root)
        return
    if kind in ("casa", "calibrate"):
        calibrator_ms(ms)
        text = CONFIG
        if kind == "casa":
            with core_writeback.WriteBack(ms) as w:
                w.ensure_column("WEIGHT_SPECTRUM")
            text = text.replace("      - {type: A, name: A}\n", "")
            text = text.replace(
                "apply:\n", "apply:\n  calwt: true\n  column: MY_CORRECTED\n"
            )
        (root / "strategy.yaml").write_text(STRATEGY)
        config.write_text(text + "data: {chunk_rows: 20}\n")
        if kind == "calibrate":
            return
    else:
        pipeline_ms(ms)
        extra = "data: {chunk_rows: 20}\n"
        if kind in ("chain", "inplace"):
            extra += "apply: {targets: [{field: [CAL], tables: [complex, complex]}]}\n"
        write_config(root, extra)
    cli("calibrate", config, ms)


def _run_command(root, kind):
    from test_selfcal_io import run_selfcal
    from test_w2_commands import cli

    if kind == "fused":
        return run_selfcal(root)
    stage = "calibrate" if kind == "calibrate" else "apply"
    return cli(stage, root / "config.yaml", root / "x.ms")


def _apply_child(root, kind, at):
    """Die at the requested WriteBack put without running cleanup."""
    root = Path(root)
    if at != "abandon":
        _prepare_command(root, kind)
    with core_ms.open_table(root / "x.ms") as t:
        nrows = t.nrows
    output = "MY_CORRECTED" if kind == "casa" else "CORRECTED_DATA"
    if kind == "casa":
        last = ("WEIGHT_SPECTRUM", nrows)
    elif kind == "fused":
        last = ("FLAG", nrows)
    elif kind == "inplace":
        # Only CAL has solutions. The second term never writes the tail.
        last = ("FLAG", 120)
    else:
        last = (output, nrows)  # the first term also initialises the tail

    def kill_here():
        # A Windows venv's python.exe is a launcher. Killing and waiting for
        # it can leave this interpreter holding the run lock. Kill the writer
        # itself (os.kill with SIGTERM uses TerminateProcess on Windows).
        print("APPLY KILL", flush=True)
        os.kill(os.getpid(), signal.SIGTERM if os.name == "nt" else signal.SIGKILL)

    put = core_writeback.WriteBack._put
    passes = 0

    def watched(w, name, start, values):
        nonlocal passes
        if not w._apply_columns:
            return put(w, name, start, values)
        if at == "abandon":
            put(w, name, start, values)
            if name == output and start == 0:
                kill_here()
            return
        if name == output and start == 0:
            passes += 1
            if at == "between terms" and passes == 2:
                kill_here()
        if kind == "inplace" and passes != 2:
            return put(w, name, start, values)
        if at == "first":
            kill_here()
        put(w, name, start, values)  # includes flush
        chunk_end = "WEIGHT_SPECTRUM" if kind == "casa" else "FLAG"
        if at == "between" and name == chunk_end and start == 0:
            kill_here()
        if at == "last" and (name, start + len(values)) == last:
            kill_here()

    core_writeback.WriteBack._put = watched
    if at == "abandon":
        from test_w2_commands import cli

        core_writeback.chunk_rows_for = lambda cell: 10
        cli("flagversions", root / "x.ms", "abandon")
    else:
        _run_command(root, kind)


def _kill_apply(tmp_path, kind, at):
    script = (
        "import sys; sys.path.insert(0, sys.argv[1]); "
        "from test_ms_pending import _apply_child; _apply_child(*sys.argv[2:])"
    )
    done = subprocess.run(
        [
            sys.executable,
            "-c",
            script,
            str(Path(__file__).parent),
            str(tmp_path),
            kind,
            at,
        ],
        stdout=subprocess.PIPE,
        text=True,
        check=False,
    )
    assert "APPLY KILL" in done.stdout.splitlines(), f"{kind} did not reach {at}"
    assert done.returncode == (signal.SIGTERM if os.name == "nt" else -signal.SIGKILL)


@pytest.mark.parametrize(
    "kind,at",
    [
        (kind, at)
        for kind in ("apply", "casa", "inplace", "chain", "fused", "calibrate")
        for at in ("first", "between", "last")
    ]
    + [
        ("chain", "between terms"),
        pytest.param("apply", "finish", marks=needs_test_bin),
    ],
)
def test_killed_apply_blocks_whole_columns_and_replays(tmp_path, kind, at):
    ms = tmp_path / "x.ms"
    if at == "finish":
        _kill_apply(tmp_path, kind, "last")
        _kill_at(
            "ms_write::tests::interrupted_apply_finish_child",
            "finish before rename",
            APPLY_TEST_MS=str(ms),
        )
    else:
        _kill_apply(tmp_path, kind, at)
    # Neither the sibling journal nor a selfcal checkpoint travels with it.
    copy = shutil.copytree(ms, tmp_path / "copy.ms")
    kw = _aipsio.table_keywords(copy)
    assert kw["SNEL_REV"] == (2 if at == "finish" else 1)
    pending = json.loads(kw["SNEL_PENDING"])
    assert pending["row_digest"] == _row_digest(copy)
    (attempt,) = pending["attempts"]
    names = {"CORRECTED_DATA", "FLAG"}
    if kind == "casa":
        names = {"MY_CORRECTED", "FLAG", "WEIGHT", "WEIGHT_SPECTRUM"}
    elif kind == "fused":
        names.add("CORRECTED_1GC")
    assert {c["name"] for c in attempt["columns"]} == names
    with core_ms.open_table(copy) as t:
        for name in names:
            for row in (0, t.nrows - 1):
                with pytest.raises(
                    OSError, match=f"SNEL_PENDING.*{name}.*{attempt['id']}"
                ):
                    t.getcol(name, row, 1)
        t.getcol("DATA")
        t.getcol("FLAG_ROW")
        if kind != "casa":
            t.getcol("WEIGHT")
    if kind == "inplace":
        # The standalone second term cannot safely use the mixed prefix.
        run = core_pipeline.default_run_dir(ms)
        table = json.loads((run / "calibrate/summary.json").read_text())["tables"][0]
        with pytest.raises(core_writeback.InterruptedWriteBack, match="SNEL_PENDING"):
            applycal.apply_complex(
                ms,
                table["store"],
                table["name"],
                (table["solint"], table["freqint"]),
                input_column="CORRECTED_DATA",
            )
        assert _aipsio.table_keywords(ms)["SNEL_PENDING"] == kw["SNEL_PENDING"]

    control = tmp_path / "control"
    _prepare_command(control, kind)
    _run_command(control, kind)
    _run_command(tmp_path, kind)
    assert "SNEL_PENDING" not in _aipsio.table_keywords(ms)
    with (
        core_ms.open_table(control / "x.ms") as expected,
        core_ms.open_table(ms) as actual,
    ):
        for name in names | {"DATA", "FLAG_ROW", "WEIGHT", "SIGMA"}:
            same(actual.getcol(name), expected.getcol(name))


@pytest.mark.parametrize("lost", [False, True])
def test_abandon_then_new_apply(tmp_path, capsys, lost):
    from test_w2_commands import cli

    # The old apply wrote CAL first. The new one never selects those rows
    # and does not write either weight column.
    _kill_apply(tmp_path, "casa", "between")
    ms, cfg = tmp_path / "x.ms", tmp_path / "config.yaml"
    run = core_pipeline.default_run_dir(ms)
    journal = core_writeback.read_journal(ms)
    corrected = (
        cfg.read_text()
        .replace("calwt: true", "calwt: false")
        .replace("    - {field: [CAL], tables: [K, G, B]}\n", "")
    )
    cfg.write_text(corrected)
    if lost:
        shutil.rmtree(run)
        core_writeback.restore_flags(ms, journal["flag_backup"])
    with pytest.raises(SystemExit, match="2"):
        cli("calibrate" if lost else "apply", cfg, ms)
    assert "snel flagversions MS abandon" in capsys.readouterr().err
    if lost:
        # The refused command created a lock and a receipt. Abandon must
        # also work without even that directory.
        assert not (run / "state.json").exists()
        shutil.rmtree(run)
    cli("flagversions", ms, "abandon")
    assert "SNEL_PENDING" not in _aipsio.table_keywords(ms)
    with core_ms.open_table(ms) as t:
        same(t.getcol("MY_CORRECTED"), t.getcol("DATA"))
    if lost:
        assert not run.exists()
        cli("calibrate", cfg, ms)
    cli("apply", cfg, ms)

    control = tmp_path / "control"
    _prepare_command(control, "casa")
    (control / "config.yaml").write_text(corrected)
    _run_command(control, "casa")
    with (
        core_ms.open_table(control / "x.ms") as expected,
        core_ms.open_table(ms) as actual,
    ):
        for name in (
            "MY_CORRECTED",
            "DATA",
            "FLAG",
            "FLAG_ROW",
            "WEIGHT",
            "WEIGHT_SPECTRUM",
            "SIGMA",
        ):
            same(actual.getcol(name), expected.getcol(name))


@pytest.mark.parametrize("backup", ["flag", "weight"])
@pytest.mark.parametrize("damage", ["missing", "truncated"])
def test_abandon_requires_complete_backups_before_any_write(
    tmp_path, capsys, backup, damage
):
    from test_w2_commands import cli

    _kill_apply(tmp_path, "casa", "between")
    ms = tmp_path / "x.ms"
    journal = core_writeback.read_journal(ms)
    if backup == "flag":
        path = flagversions.root(ms) / f"flags.{journal['flag_backup']}"
    else:
        path = weightversions.path(ms, journal["weight_backup"])
    if damage == "missing":
        path.rename(tmp_path / "removed")
    else:
        # Keep the header, column descriptors and row count intact.
        tiles = max(path.glob("table.f*_TSM*"))
        tiles.write_bytes(tiles.read_bytes()[:-1])

    def snapshot():
        return {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}

    before = snapshot()
    with pytest.raises(SystemExit, match="2"):
        cli("flagversions", ms, "abandon")
    assert "missing or incomplete backup" in capsys.readouterr().err
    assert snapshot() == before


@pytest.mark.parametrize("kind", ["casa", "fused"])
def test_killed_abandon_repeats(tmp_path, kind, capsys):
    from test_w2_commands import cli

    _kill_apply(tmp_path, kind, "last")
    ms = tmp_path / "x.ms"
    journal = core_writeback.read_journal(ms)
    original = dict(
        zip(
            ("FLAG", "FLAG_ROW"),
            flagversions.load(ms, journal["flag_backup"]),
            strict=True,
        )
    )
    if kind == "casa":
        for name in ("WEIGHT", "WEIGHT_SPECTRUM", "SIGMA"):
            original[name] = weightversions.load(ms, journal["weight_backup"], name)
        outputs = ["MY_CORRECTED"]
    else:
        outputs = ["CORRECTED_1GC", "CORRECTED_DATA"]
    with core_ms.open_table(ms) as t:
        original["DATA"] = t.getcol("DATA")
    _kill_apply(tmp_path, kind, "abandon")
    pending = core_writeback.pending_apply(ms, core_writeback.read_journal(ms))
    assert pending["id"] == journal["apply_id"]
    with core_ms.open_table(ms) as t:
        for name in [*outputs, "FLAG"]:
            with pytest.raises(OSError, match="snel flagversions MS abandon"):
                t.getcol(name)
    with pytest.raises(SystemExit, match="2"):
        _run_command(tmp_path, kind)
    refusal = capsys.readouterr().err
    assert "snel flagversions MS abandon" in refusal
    cli("flagversions", ms, "abandon")
    assert "SNEL_PENDING" not in _aipsio.table_keywords(ms)
    with core_ms.open_table(ms) as t:
        for name, expected in original.items():
            same(t.getcol(name), expected)
        for name in outputs:
            same(t.getcol(name), original["DATA"])
    if kind == "fused":
        assert "start selfcal from a new apply" in refusal
        assert "new apply" in capsys.readouterr().out
        with pytest.raises(SystemExit):
            _run_command(tmp_path, kind)
        assert "Run `snel apply` first" in capsys.readouterr().err


def test_abandon_before_add_preserves_other_marks(tmp_path, monkeypatch, capsys):
    from test_w2_commands import cli

    ms = make_ms(tmp_path / "x.ms")
    previous = record(column("MODEL_DATA")) | {
        "nrows": NROW,
        "row_digest": _row_digest(ms),
    }
    mark(ms, previous)

    def stop(*args):
        raise OSError("before add")

    with monkeypatch.context() as patch, pytest.raises(OSError, match="before add"):
        patch.setattr(core_ms_write.Table, "addcols", stop)
        applycal.applycal(ms, [g_table(ms)], column="CUSTOM")
    with core_ms.open_table(ms) as t:
        assert "CUSTOM" not in t.colnames()
    run = tmp_path / "custom-run"
    run.mkdir()
    with core_pipeline.hold_run_dir(run), pytest.raises(SystemExit, match="2"):
        cli("flagversions", ms, "abandon", "--run-dir", run)
    assert "in use" in capsys.readouterr().err
    cli("flagversions", ms, "abandon", "--run-dir", run)
    with core_ms.open_table(ms) as t:
        same(t.getcol("CUSTOM"), t.getcol("DATA"))
    assert json.loads(_aipsio.table_keywords(ms)["SNEL_PENDING"]) == previous
    before = (ms / "table.dat").read_bytes()
    with pytest.raises(SystemExit, match="2"):
        cli("flagversions", ms, "abandon")
    assert "no interrupted apply" in capsys.readouterr().err
    assert (ms / "table.dat").read_bytes() == before


def test_abandon_restores_weights_from_before_spectrum_was_added(tmp_path):
    from snel import initweights
    from test_w2_commands import cli

    ms = make_ms(tmp_path / "x.ms")
    with core_ms.open_table(ms) as t:
        weights = t.getcol("WEIGHT")
        data = t.getcol("DATA")
    with (
        pytest.raises(OSError, match="after weights"),
        core_writeback.WriteBack(ms) as w,
    ):
        initweights.ones(w)
        with w.applying(["CUSTOM", "FLAG", "WEIGHT", "WEIGHT_SPECTRUM"]):
            w.ensure_column("CUSTOM", init="zero")
            raise OSError("after weights")
    cli("flagversions", ms, "abandon")
    with core_ms.open_table(ms) as t:
        same(t.getcol("WEIGHT"), weights)
        same(
            t.getcol("WEIGHT_SPECTRUM"),
            np.repeat(weights[:, None, :], data.shape[1], axis=1),
        )
        same(t.getcol("CUSTOM"), data)


def test_stale_calibrate_names_pending_apply(tmp_path, monkeypatch, capsys):
    from snel import core_cli
    from test_w2_commands import cli

    _kill_apply(tmp_path, "apply", "between")
    ms, cfg = tmp_path / "x.ms", tmp_path / "config.yaml"
    state = core_pipeline.default_run_dir(ms) / "state.json"
    record = json.loads(state.read_text())
    record["stages"]["calibrate"]["code"]["snelkat"] = "0.6.0"
    state.write_text(json.dumps(record))
    monkeypatch.setattr(core_cli, "_distribution_version", lambda: "0.7.0")
    with pytest.raises(SystemExit, match="2"):
        cli("calibrate", cfg, ms)
    assert "run `snel apply` first" in capsys.readouterr().err
    cli("apply", cfg, ms)
    cli("calibrate", cfg, ms)
    assert "SNEL_PENDING" not in _aipsio.table_keywords(ms)


@pytest.mark.parametrize("existing", [False, True])
@pytest.mark.parametrize("kind", ["casa", "complex"])
def test_first_compute_failure_leaves_no_mark(tmp_path, monkeypatch, existing, kind):
    from snel import core_tasks
    from test_apply_session_646 import _complex_store

    ms = make_ms(tmp_path / "x.ms")
    if existing:
        with core_writeback.WriteBack(ms) as w:
            w.ensure_column("CORRECTED_DATA")
    before = (ms / "table.dat").read_bytes()

    def fail(*args):
        raise MemoryError("before first put")

    with pytest.raises(MemoryError, match="before first put"):
        if kind == "casa":
            monkeypatch.setattr(applycal, "_compute_chunk", fail)
            applycal.applycal(ms, [g_table(ms)], chunk_rows=13)
        else:
            store = _complex_store(ms, tmp_path / "g.qc")
            monkeypatch.setattr(core_tasks, "run", fail)
            applycal.apply_complex(ms, store, "G", (100, 8), chunk_rows=13)
    assert (ms / "table.dat").read_bytes() == before
    assert core_writeback.read_journal(ms)["written"] == []
    with core_ms.open_table(ms) as t:
        t.getcol("FLAG")
        t.check_fallback("CORRECTED_DATA")
        if existing:
            same(t.getcol("CORRECTED_DATA"), t.getcol("DATA"))


def test_only_the_original_stage_can_recover_an_apply(tmp_path, monkeypatch, capsys):
    from test_w2_commands import cli

    _prepare_command(tmp_path, "apply")
    ms, cfg = tmp_path / "x.ms", tmp_path / "config.yaml"
    with core_ms.open_table(ms) as t:
        flags = t.getcol("FLAG")
    put = core_writeback.WriteBack._put

    def stop(w, name, start, values):
        put(w, name, start, values)
        if name == "FLAG":
            raise OSError("interrupted after FLAG")

    with monkeypatch.context() as patch, pytest.raises(SystemExit):
        patch.setattr(core_writeback.WriteBack, "_put", stop)
        cli("apply", cfg, ms)
    assert "interrupted after FLAG" in capsys.readouterr().err
    journal = core_writeback.read_journal(ms)
    raw = _aipsio.table_keywords(ms)["SNEL_PENDING"]
    with pytest.raises(core_writeback.InterruptedWriteBack, match="flag backup"):
        core_writeback.restore_flags(ms, "snel_original")
    other = tmp_path / "other.yaml"
    other.write_text(cfg.read_text() + "apply: {column: OTHER}\n")
    with pytest.raises(SystemExit):
        cli("apply", other, ms)
    assert "SNEL_PENDING" in capsys.readouterr().err
    assert _aipsio.table_keywords(ms)["SNEL_PENDING"] == raw
    assert core_writeback.read_journal(ms) == journal
    core_writeback.restore_flags(ms, journal["flag_backup"])
    with core_ms.open_table(ms) as t, pytest.raises(OSError, match="SNEL_PENDING"):
        t.getcol("CORRECTED_DATA")

    # A second stop between recovery and replay must leave only the
    # still-mixed output blocked.
    def during_replay(*args, **kwargs):
        with core_ms.open_table(ms) as t:
            same(t.getcol("FLAG"), flags)
            with pytest.raises(OSError, match="SNEL_PENDING"):
                t.getcol("CORRECTED_DATA")
        raise OSError("before replay")

    with monkeypatch.context() as patch, pytest.raises(SystemExit):
        patch.setattr(applycal, "apply_complex", during_replay)
        cli("apply", cfg, ms)
    assert "before replay" in capsys.readouterr().err
    cli("apply", cfg, ms)
    assert "SNEL_PENDING" not in _aipsio.table_keywords(ms)


def test_calwt_restores_both_weights_before_replay(tmp_path, monkeypatch, capsys):
    _prepare_command(tmp_path, "casa")
    ms = tmp_path / "x.ms"
    with core_ms.open_table(ms) as t:
        before = {
            name: t.getcol(name) for name in ("FLAG", "WEIGHT", "WEIGHT_SPECTRUM")
        }
    put = core_writeback.WriteBack._put

    def stop(w, name, start, values):
        put(w, name, start, values)
        if name == "WEIGHT_SPECTRUM":
            raise OSError("after calwt")

    with monkeypatch.context() as patch, pytest.raises(SystemExit):
        patch.setattr(core_writeback.WriteBack, "_put", stop)
        _run_command(tmp_path, "casa")
    assert "after calwt" in capsys.readouterr().err
    apply = applycal.applycal_groups
    checked = []

    def watch(*args, **kwargs):
        # A comparison only at the end could miss calwt recomputing the
        # right weights from SIGMA despite a missing restore.
        with core_ms.open_table(ms) as t:
            for name, values in before.items():
                same(t.getcol(name), values)
            with pytest.raises(OSError, match="SNEL_PENDING"):
                t.getcol("MY_CORRECTED")
        checked.append(True)
        return apply(*args, **kwargs)

    monkeypatch.setattr(applycal, "applycal_groups", watch)
    _run_command(tmp_path, "casa")
    assert checked == [True]


def test_restore_rechecks_row_identity_before_writing(tmp_path, monkeypatch):
    ms = make_ms(tmp_path / "x.ms")
    table = g_table(ms)
    put = core_writeback.WriteBack._put

    def stop(w, name, start, values):
        put(w, name, start, values)
        raise OSError("after first put")

    monkeypatch.setattr(core_writeback.WriteBack, "_put", stop)
    with pytest.raises(OSError, match="after first put"):
        applycal.applycal(ms, [table], chunk_rows=13)
    with core_ms_write.open_table(ms, readonly=False) as t:
        t.putcol("TIME", t.getcol("TIME", 0, 1) + 1.0, 0)
    before = (ms / "table.dat").read_bytes()
    with pytest.raises(OSError, match="ordered row identifiers"):
        core_writeback.restore_flags(ms)
    assert (ms / "table.dat").read_bytes() == before


def test_apply_marks_before_add_and_keeps_an_unrelated_attempt(tmp_path, monkeypatch):
    ms = make_ms(tmp_path / "x.ms")
    previous = record(column("MODEL_DATA")) | {
        "nrows": NROW,
        "row_digest": _row_digest(ms),
    }
    mark(ms, previous)
    table = g_table(ms)
    add = core_ms_write.Table.addcols

    def watched(t, *args, **kwargs):
        kw = _aipsio.table_keywords(ms)
        assert kw["SNEL_REV"] == 1
        old, active = json.loads(kw["SNEL_PENDING"])["attempts"]
        assert old == previous["attempts"][0]
        assert {c["name"] for c in active["columns"]} == {"CUSTOM", "FLAG"}
        with core_ms.open_table(ms) as reader:
            assert "CUSTOM" not in reader.colnames()
            with pytest.raises(OSError, match="SNEL_PENDING.*CUSTOM"):
                reader.check_fallback("CUSTOM")
        with pytest.raises(OSError, match="MODEL_DATA.*A7"):
            t.check_fallback("MODEL_DATA")
        return add(t, *args, **kwargs)

    with core_writeback.WriteBack(ms) as w:
        monkeypatch.setattr(core_ms_write.Table, "addcols", watched)
        applycal.applycal(ms, [table], session=w, column="CUSTOM")
        kw = _aipsio.table_keywords(ms)
        assert kw["SNEL_REV"] == 2
        assert json.loads(kw["SNEL_PENDING"]) == previous
        with core_ms.open_table(ms) as reader:
            same(reader.getcol("CUSTOM"), w.read("CUSTOM", 0, NROW))


def test_failed_spectrum_put_revokes_borrowed_writer_access(tmp_path, monkeypatch):
    ms = make_ms(tmp_path / "x.ms")
    table = g_table(ms)
    with core_writeback.WriteBack(ms) as w:
        w.ensure_column("WEIGHT_SPECTRUM")
        put = w.table.putcol

        def fail(name, values, start):
            if name == "WEIGHT_SPECTRUM":
                raise OSError("second weight put")
            put(name, values, start)

        monkeypatch.setattr(w.table, "putcol", fail)
        with pytest.raises(OSError, match="second weight put"):
            applycal.applycal(ms, [table], session=w, calwt=True, chunk_rows=13)
        for name in ["FLAG", "CORRECTED_DATA", "WEIGHT", "WEIGHT_SPECTRUM"]:
            with pytest.raises(OSError, match=f"SNEL_PENDING.*{name}"):
                w.read(name, 0, 1)
    assert _aipsio.table_keywords(ms)["SNEL_REV"] == 1


def test_apply_drains_deferred_flags_while_marked(tmp_path, monkeypatch):
    ms = make_ms(tmp_path / "x.ms")
    table = g_table(ms, flag=np.ones((1, 4, 1, 2), bool))
    with core_ms.open_table(ms) as t:
        fields, before = t.getcol("FIELD_ID"), t.getcol("FLAG")
    monkeypatch.setenv("SNEL_FIELD_CACHE", "1")
    with (
        core_fieldcache.active(
            ms, np.arange(NROW), fields, {"FLAG"}, defer={"FLAG"}
        ) as cache,
        core_writeback.WriteBack(ms) as w,
    ):
        flush = cache._write_dirty
        seen = []

        def watched(names, writer):
            seen.append(_aipsio.table_keywords(ms)["SNEL_REV"])
            flush(names, writer)

        monkeypatch.setattr(cache, "_write_dirty", watched)
        applycal.applycal(ms, [table], session=w, chunk_rows=13)
        assert seen == [1]
        assert "SNEL_PENDING" not in _aipsio.table_keywords(ms)
        with core_ms.open_table(ms) as reader:
            raw = reader._getcol_rows("FLAG", np.arange(NROW), _raw=True)
            assert not np.array_equal(raw, before)
            same(raw, w.read("FLAG", 0, NROW))


def test_apply_failed_finish_is_not_retried_at_close(tmp_path):
    ms = make_ms(tmp_path / "x.ms")
    table = g_table(ms)
    candidate = ms / "table.dat_tmp"

    def block_finish(event, column, start, n):
        # Schema is already published. Prevent creation of the finish
        # candidate until after the error reaches the borrower.
        if event == "flushed" and column == "FLAG":
            candidate.mkdir()

    with core_writeback.WriteBack(ms, on_chunk=block_finish) as w:
        with pytest.raises(OSError):
            applycal.applycal(ms, [table], session=w, chunk_rows=NROW)
        candidate.rmdir()
        assert core_writeback.read_journal(ms)["written"] == ["CORRECTED_DATA", "FLAG"]
        with pytest.raises(OSError, match="SNEL_PENDING.*FLAG"):
            w.read("FLAG", 0, 1)
    assert _aipsio.table_keywords(ms)["SNEL_REV"] == 1
    with core_ms.open_table(ms) as t, pytest.raises(OSError, match="SNEL_PENDING"):
        t.getcol("CORRECTED_DATA")


@pytest.mark.parametrize("fresh", [False, True])
def test_fused_imager_apply_marks_only_changed_columns(tmp_path, fresh):
    from snel import cal_selfcal
    from test_selfcal_io import two_copies

    _, ms, sol = two_copies(tmp_path)
    output = "NEW_OUT" if fresh else "CORRECTED_DATA"
    seen = []

    def copied(rows):
        if not seen:
            pending = json.loads(_aipsio.table_keywords(ms)["SNEL_PENDING"])
            (attempt,) = pending["attempts"]
            seen.extend(c["name"] for c in attempt["columns"])

    with core_writeback.WriteBack(ms) as w:
        cal_selfcal.apply(
            w,
            sol,
            input_column="CORRECTED_DATA",
            output_column=output,
            chunk_rows=11,
            copy_to="CORRECTED_1GC",
            on_copied=copied,
            write_output=False,
        )
    assert set(seen) == {"FLAG", "CORRECTED_1GC"} | ({output} if fresh else set())
    assert "SNEL_PENDING" not in _aipsio.table_keywords(ms)
    with core_ms.open_table(ms) as reader:
        same(reader.getcol("CORRECTED_1GC"), reader.getcol("CORRECTED_DATA"))
        same(reader.getcol(output), reader.getcol("DATA"))


def test_apply_chain_publishes_once_and_matches_two_passes(tmp_path, monkeypatch):
    """Including an in-place second pass dispatched to worker processes."""
    from snel import core_tasks
    from test_apply_session_646 import _complex_store

    control = make_ms(tmp_path / "control.ms")
    ms = shutil.copytree(control, tmp_path / "x.ms")
    store = _complex_store(control, tmp_path / "g.qc")

    def term(path, source, **kw):
        applycal.apply_complex(
            path, store, "G", (100, 8), input_column=source, chunk_rows=13, **kw
        )

    out = "CORRECTED_DATA"
    term(control, "DATA")
    term(control, out)
    with (
        core_tasks.executor({"data": {"processes": 2, "threads": 2}}) as ex,
        core_writeback.WriteBack(ms) as w,
    ):
        submit = ex.map

        def readonly_results(specs, source):
            for part in submit(specs, source):
                # Transports may expose an immutable buffer to the writer.
                part["out"].flags.writeable = False
                yield part

        monkeypatch.setattr(ex, "map", readonly_results)
        with applycal.apply_chain(w, out, [None]):
            term(ms, "DATA", session=w, executor=ex)
            with (
                core_ms.open_table(ms) as t,
                pytest.raises(OSError, match="SNEL_PENDING"),
            ):
                t.getcol(out)
            term(ms, out, session=w, executor=ex)
        assert _aipsio.table_keywords(ms)["SNEL_REV"] == 2
    with core_ms.open_table(control) as a, core_ms.open_table(ms) as b:
        for name in (out, "FLAG", "FLAG_ROW", "DATA", "WEIGHT"):
            same(a.getcol(name), b.getcol(name))
