# SPDX-License-Identifier: MIT
"""Issue #539 (research/grid-align-539.md): `common_grid`'s alignment. The
default (`extreme`, CARACal's changrid auto) is unchanged; `mean` and `rms`
grids lie inside its span at the mean factor's channel width, `mean`'s
channels at the input channels times the mean factor, `rms` shifted from
it by at most half a channel."""

import numpy as np
import pytest
import test_line_regrid as t226
from snel import core_ms_write, line_regrid

pytestmark = pytest.mark.skipif(
    not core_ms_write.has_creator(), reason="extension built without the table writer"
)


def _grid(ms, align=None):
    args = () if align is None else (None, align)
    n, start, width = line_regrid.common_grid(str(ms), "BARY", *args)
    return int(n), line_regrid._quantity(start)[0], line_regrid._quantity(width)[0]


def test_alignments(tmp_path):
    ms, freq, _ = t226.make_ms(tmp_path / "a.ms", spectrum=False)
    k = line_regrid.row_factors(str(ms), "BARY")
    default = line_regrid.common_grid(str(ms), "BARY")
    assert default == line_regrid.common_grid(str(ms), "BARY", None, "extreme")
    n0, s0, w0 = _grid(ms)
    end0 = s0 + (n0 - 1) * w0
    for align in ("mean", "rms"):
        n, s, w = _grid(ms, align)
        assert w == pytest.approx(t226.WIDTH * k.mean(), abs=1e-3)
        assert s >= s0 - 1e-3 and s + (n - 1) * w <= end0 + 1e-3
        assert n >= n0 - 1
        # Channel positions relative to the input channels at the mean factor.
        phase = ((s - freq[0] * k.mean()) / w + 0.5) % 1 - 0.5
        if align == "mean":
            assert abs(phase) < 1e-3
        else:
            assert abs(phase) <= 0.5
    with pytest.raises(line_regrid.RegridError):
        line_regrid.common_grid(str(ms), "BARY", None, "middle")


def _set_channels(ms, freq, width):
    with core_ms_write.open_table(ms / "SPECTRAL_WINDOW", readonly=False) as s:
        s.putcell("CHAN_FREQ", 0, freq)
        s.putcell("CHAN_WIDTH", 0, width)


def test_the_default_grid_is_that_of_the_version_before(tmp_path):
    """The strings main 1887024e, without `align`, gave for these factors. The
    regridded MS as a whole was compared with that version's once
    (research/results/mask-cube-210/against_main.py)."""
    ms, freq, _ = t226.make_ms(tmp_path / "a.ms", spectrum=False)
    factors = 1 + np.linspace(3.59e-5, 3.82e-5, 7)
    want = ("61", "1419080329.845Hz", "26124.045Hz")
    assert line_regrid.common_grid(ms, "BARY", _factors=factors) == want
    _set_channels(ms, freq[::-1].copy(), np.full(len(freq), t226.WIDTH))
    want = ("61", "1420670629.091Hz", "-26124.045Hz")
    assert line_regrid.common_grid(ms, "BARY", _factors=factors) == want


def test_uneven_channels_are_refused(tmp_path):
    """Contiguous channels of 800 and 1000 Hz have no common phase; a gap
    neither. The default grid still takes them."""
    ms, freq, _ = t226.make_ms(tmp_path / "a.ms", spectrum=False)
    width = np.where(np.arange(len(freq)) % 2, 1000.0, 800.0)
    gap = freq + np.where(np.arange(len(freq)) > 40, 0.5 * t226.WIDTH, 0.0)
    for f, w in (
        (freq[0] + np.cumsum(width) - width / 2, width),
        (gap, np.full(len(freq), t226.WIDTH)),
    ):
        _set_channels(ms, f, w)
        line_regrid.common_grid(ms, "BARY")
        for align in ("mean", "rms"):
            with pytest.raises(line_regrid.RegridError, match="not evenly spaced"):
                line_regrid.common_grid(ms, "BARY", None, align)
    # Descending channels, with negative widths or not, are even.
    for sign in (1, -1):
        _set_channels(ms, freq[::-1].copy(), np.full(len(freq), sign * t226.WIDTH))
        line_regrid.common_grid(ms, "BARY", None, "rms")


def test_rms_phase_is_the_mean_for_a_small_drift_and_folds_a_large_one():
    step, f = 1.0e3, 1.4e9
    small = 1 + np.linspace(0, 0.2, 101) * step / f  # 0.2 channel drift
    assert line_regrid._rms_phase(small, f, small.mean(), step) == pytest.approx(
        0.0, abs=1e-3
    )
    # A drift of one channel dwelling at its ends (a sine track): the ends
    # fold together half a channel from the mean.
    track = 1 + 0.5 * (1 + np.sin(np.linspace(-np.pi / 2, np.pi / 2, 401))) * step / f
    phase = line_regrid._rms_phase(track, f, track.mean(), step)
    assert abs(abs(phase) - 0.5) < 0.02
