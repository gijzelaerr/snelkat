# SPDX-License-Identifier: MIT
"""Measurement Set reader errors and comparisons with python-casacore.

Only the comparisons need the archived oracle (research/core-e-ms-reader.md).
The error cases use newly written tables and temporary copies of msv2-edge.
"""

import errno
import json
import os
import shutil
from pathlib import Path

import numpy as np
import pytest
from snel import core_ms, core_ms_write

ROOT = Path(__file__).resolve().parents[1]
ORACLE = ROOT / "outputs/core-e-oracle-20261029-01"
EDGE = ROOT / "tests/data/msv2-edge"


def _skip_unless_available():
    if not core_ms.has_reader():
        pytest.skip("core library built without the Measurement Set reader")
    if not (ORACLE / "receipt.json").is_file():
        pytest.skip("oracle dump not present")


def _table(label):
    receipt = json.loads((ORACLE / "receipt.json").read_text())
    entry = receipt["tables"][label]
    path = ROOT / "outputs" / Path(*Path(entry["path"]).parts[2:])
    if not path.is_dir():
        pytest.skip(f"{path} not present")
    return path, entry


@pytest.mark.parametrize("label", ["ms0", "ms1"])
def test_main_columns_equal_the_oracle(label):
    _skip_unless_available()
    path, entry = _table(label)
    arrays = np.load(ORACLE / f"{label}.npz")
    with core_ms.open_table(path) as table:
        assert table.nrows == entry["nrows"]
        for name in (
            "TIME",
            "ANTENNA1",
            "UVW",
            "DATA",
            "FLAG",
            "FLAG_ROW",
            "WEIGHT_SPECTRUM",
        ):
            expected = arrays[name]
            actual = table.getcol(name)
            assert actual.dtype == expected.dtype
            assert actual.shape == expected.shape
            assert np.array_equal(actual.view(np.uint8), expected.view(np.uint8))
        assert np.array_equal(table.getcol("DATA", 3, 2), arrays["DATA"][3:5])


def test_subtable_strings_and_arrays():
    _skip_unless_available()
    path, _ = _table("ms1")
    strings = json.loads((ORACLE / "ms1.ANTENNA.strings.json").read_text())
    arrays = np.load(ORACLE / "ms1.ANTENNA.npz")
    with core_ms.open_table(path).subtable("ANTENNA") as antenna:
        assert antenna.getcol("NAME").tolist() == strings["NAME"]
        np.testing.assert_array_equal(antenna.getcol("POSITION"), arrays["POSITION"])


@pytest.fixture
def ms(tmp_path):
    path = tmp_path / "tiny.ms"
    with core_ms_write.default_ms(path) as table:
        table.addrows(2)
        table.putcol("TIME", np.array([1.0, 2.0]))
    return path


def test_errors_are_reported(ms):
    with pytest.raises(OSError, match=r"no-such-table.*table\.dat"):
        core_ms.open_table(ms / "no-such-table")
    with core_ms.open_table(ms) as table:
        with pytest.raises(OSError, match="column NO_SUCH_COLUMN does not exist"):
            table.getcol("NO_SUCH_COLUMN")
        with pytest.raises(OSError, match=r"rows 2\.\.3 exceed the 2 rows"):
            table.getcol("TIME", table.nrows, 1)


def test_bad_table_version(ms):
    # The big-endian AipsIO version immediately follows the object name.
    path = ms / "table.dat"
    header = bytearray(path.read_bytes())
    version = header.index(b"Table") + len(b"Table")
    header[version : version + 4] = (99).to_bytes(4, "big")
    path.write_bytes(header)
    with pytest.raises(OSError, match=r"table\.dat version 99 is not supported"):
        core_ms.open_table(ms)


def _cut_last_byte(path):
    os.truncate(path, path.stat().st_size - 1)


@pytest.mark.parametrize(
    "filename, message",
    [
        ("table.f0", r"read of \d+ bytes at \d+ failed: failed to fill whole buffer"),
        ("table.lock", r"truncated table\.lock sync record"),
    ],
    ids=["standard-index", "lock-sync"],
)
def test_truncated_file_fails_at_open(ms, filename, message):
    # A missing lock falls back to table.dat. Cut inside the declared record.
    _cut_last_byte(ms / filename)
    with pytest.raises(OSError, match=message):
        core_ms.open_table(ms)


def test_missing_standard_file_fails_at_open(ms):
    (ms / "table.f0").unlink()
    with pytest.raises(OSError, match=rf"table\.f0: .*os error {errno.ENOENT}\)"):
        core_ms.open_table(ms)


def _tiled_table(path, nrows):
    cols = [core_ms_write.makearrcoldesc("DATA", 0.0, ndim=1, valuetype="float")]
    manager = {
        "TYPE": "TiledShapeStMan",
        "NAME": "T",
        "COLUMNS": ["DATA"],
        "SPEC": {"DEFAULTTILESHAPE": [2, 1]},
    }
    with core_ms_write.create_table(path, cols, nrows, {"*1": manager}) as table:
        table.putcol("DATA", np.arange(nrows * 2, dtype=np.float32).reshape(nrows, 2))
    return path


def test_wrong_tiled_shape_header(tmp_path):
    path = _tiled_table(tmp_path / "two", 2)
    other = _tiled_table(tmp_path / "one", 1)
    shutil.copyfile(other / "table.f0", path / "table.f0")
    with pytest.raises(OSError, match=r"TiledStMan header of .*table\.f0 mismatches"):
        core_ms.open_table(path)


def test_cut_tile_does_not_return_a_partial_column(tmp_path):
    path = _tiled_table(tmp_path / "two", 2)
    (tiles,) = path.glob("table.f0_TSM*")
    _cut_last_byte(tiles)
    with core_ms.open_table(path) as table:
        np.testing.assert_array_equal(table.getcol("DATA", 0, 1), [[0.0, 1.0]])
        with pytest.raises(OSError, match="DATA: .*failed to fill whole buffer"):
            table.getcol("DATA")


@pytest.fixture
def ism_file(tmp_path):
    path = shutil.copytree(EDGE / "t06-ism", tmp_path / "ism")
    return path / "table.f0"


@pytest.mark.parametrize("cut", [128, 1024, -1], ids=["header", "bucket", "index"])
def test_truncated_incremental_file(ism_file, cut):
    # The index follows one 32768-byte bucket at byte 512. A cut inside
    # the bucket used to underflow the index length at open (#751).
    ism_file.write_bytes(ism_file.read_bytes()[:cut])
    # An unreadable manager reports its error at the first column read.
    with (
        core_ms.open_table(ism_file.parent) as table,
        pytest.raises(OSError, match=r"ARR: .*table\.f0: .*truncated"),
    ):
        table.getcol("ARR", 0, 1)


@pytest.mark.parametrize(
    "damage", ["bucket-count", "used-count", "first-row", "bucket-number"]
)
def test_damaged_incremental_index(ism_file, damage):
    raw = bytearray(ism_file.read_bytes())
    # This little-endian fixture has one bucket, numbered 0.
    if damage == "bucket-count":
        # After the version, endian flag and bucket size.
        at = raw.index(b"IncrementalStMan") + len(b"IncrementalStMan") + 4 + 1 + 4
    elif damage == "used-count":
        at = raw.index(b"ISMIndex") + len(b"ISMIndex") + 4
    elif damage == "first-row":
        # The first block holds the bucket start rows, beginning at zero.
        at = raw.index(b"Block", raw.index(b"ISMIndex")) + len(b"Block") + 4 + 4
    else:
        at = len(raw) - 4
    raw[at : at + 4] = (2).to_bytes(4, "little")
    ism_file.write_bytes(raw)
    with (
        core_ms.open_table(ism_file.parent) as table,
        pytest.raises(OSError, match=r"I32: .*table\.f0: .*(truncated|damaged)"),
    ):
        table.getcol("I32", 0, 1)


@pytest.mark.parametrize("damage", ["interval-count", "value-offset", "string-length"])
def test_damaged_incremental_bucket(ism_file, damage):
    raw = bytearray(ism_file.read_bytes())
    # I32 is first in the bucket index. Its interval count is followed
    # by the local rows and then the offsets relative to the data at 516.
    index = 512 + int.from_bytes(raw[512:516], "little")
    if damage == "interval-count":
        raw[index : index + 4] = (4096).to_bytes(4, "little")  # exceeds the bucket
    elif damage == "value-offset":
        n = int.from_bytes(raw[index : index + 4], "little")
        at = index + 4 + 4 * n
        raw[at : at + 4] = (index - 516).to_bytes(4, "little")  # points into index
    else:
        at = raw.index(b"value 1") - 4
        raw[at : at + 4] = (index - at + 1).to_bytes(4, "little")  # crosses into index
    ism_file.write_bytes(raw)
    column = "S" if damage == "string-length" else "I32"
    with (
        core_ms.open_table(ism_file.parent) as table,
        pytest.raises(OSError, match=rf"{column}: .*table\.f0: .*(truncated|damaged)"),
    ):
        table.getcol(column, 0, 1)


@pytest.mark.parametrize(
    "fixture, column, filename",
    [
        ("t05-tcellsm", "F32", "table.f0_TSM0"),
        ("t06-ism", "ARR", "table.f0i"),
    ],
)
@pytest.mark.parametrize("damage", ["cut", "missing"])
def test_damaged_data_file(tmp_path, fixture, column, filename, damage):
    """In 0.7.0 tile and indirect array files are first read by getcol."""
    path = shutil.copytree(EDGE / fixture, tmp_path / fixture)
    if damage == "cut":
        _cut_last_byte(path / filename)
        message = rf"{column}: .*failed to fill whole buffer"
    else:
        (path / filename).unlink()
        message = rf"{column}: .*os error {errno.ENOENT}\)"

    with core_ms.open_table(path) as table:
        if damage == "cut":
            assert len(table.getcol(column, 0, 1)) == 1
        with pytest.raises(OSError, match=message):
            table.getcol(column, table.nrows - 1, 1)
