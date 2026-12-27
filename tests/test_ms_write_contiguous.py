# SPDX-License-Identifier: MIT
"""Compare the entire MS, including padding, headers and lock counters."""

import os
import shutil
import stat

import numpy as np
import pytest
from snel import core_ms_write, core_writeback
from test_put_tiles_637 import LARGE, NCHAN, NCORR, make, small_puts, values
from test_w1_writeback import w1

pytestmark = pytest.mark.skipif(
    not core_ms_write.has_creator(), reason="extension built without the table writer"
)


@pytest.mark.parametrize("nchan", [1024, 1023])  # FLAG row boundary on/off a byte
def test_contiguous_apply_files(tmp_path, nchan):
    # Both ends are inside tiles. Cross several write blocks, with a short
    # final block, and leave a pending small put across the first edge.
    nrow = 655
    ms = w1.make_ms(tmp_path / "fast.ms", nrow, nchan, flag="tiled")
    with core_writeback.WriteBack(ms) as w:
        w.ensure_column("CORRECTED_DATA")
    ref = shutil.copytree(ms, tmp_path / "ref.ms")
    rng = np.random.default_rng(682)
    shape = (nrow, nchan, 4)
    # Include arbitrary float bit patterns, including NaN payloads.
    data = rng.integers(0, 2**64, shape, dtype=np.uint64).view(np.complex64)
    flag = rng.random(shape, dtype=np.float32) < 0.55
    for path, put in [(ms, core_ms_write.Table.putcol), (ref, small_puts)]:
        with core_ms_write.open_table(path, readonly=False) as t:
            for name, values in [("CORRECTED_DATA", data), ("FLAG", flag)]:
                t.putcol(name, values[:7], 0)
                put(t, name, values[3:-7], 3)
                t.flush()
                # No pending tiles this time.
                replacement = values[6:-5][::-1].copy()
                assert replacement.nbytes > 2 * LARGE
                put(t, name, replacement, 6)
                t.flush()

    def files(path):
        return {p.relative_to(path) for p in path.rglob("*") if p.is_file()}

    assert files(ms) == files(ref)
    for name in files(ms):
        assert (ms / name).read_bytes() == (ref / name).read_bytes(), name


@pytest.mark.parametrize("name", ["DATA", "FLAG"])
def test_missing_padding_still_fails(tmp_path, name):
    # All requested rows are present, but the final tile is one byte short.
    nrow = 5000
    table = make(tmp_path / "short.tab", [name], (NCORR, NCHAN, 64), nrow)
    (payload,) = table.glob("table.f*_TSM*")
    with payload.open("r+b") as f:
        f.truncate(payload.stat().st_size - 1)
    block = values(name, (nrow, NCHAN, NCORR), 682)
    assert block.nbytes >= LARGE
    with (
        core_ms_write.open_table(table, readonly=False) as t,
        pytest.raises(OSError, match="failed to fill whole buffer"),
    ):
        t.putcol(name, block)


@pytest.mark.parametrize("name", ["DATA", "FLAG"])
def test_contiguous_write_error_reaches_caller(tmp_path, name):
    table = make(tmp_path / "ro.tab", [name], (NCORR, NCHAN, 64), 9000)
    (payload,) = table.glob("table.f*_TSM*")
    mode = payload.stat().st_mode
    try:
        payload.chmod(stat.S_IREAD)
        if os.access(payload, os.W_OK):
            pytest.skip("process may write read-only files")
        block = values(name, (9000, NCHAN, NCORR), 682)
        with (
            core_ms_write.open_table(table, readonly=False) as t,
            pytest.raises(OSError, match="write of"),
        ):
            t.putcol(name, block)
    finally:
        payload.chmod(mode)
