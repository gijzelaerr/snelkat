# SPDX-License-Identifier: MIT
"""Issue #608: a KCROSS delay on a side peak is named (`snel.cal_polcheck`) and
no solution changes."""

import json
import warnings

import numpy as np
import pytest
from snel import cal_pol, cal_polcheck
from test_w3b_chainchunks import budget, cal_ms, pol_ms, unit  # noqa: F401

pytest.importorskip("snel._core")

FREQ = 544e6 + 531250.0 * np.arange(1024)
DF = FREQ[1] - FREQ[0]


def _spectrum(delay, sign=1.0):
    return sign * np.exp(2j * np.pi * delay * 1e-9 * FREQ)


def _solved(s):
    """The delay the solve would give, from its own peak rule."""
    return [cal_polcheck._peak_delay(v, DF)[0] for v in s]


def test_a_delay_on_a_side_peak_is_doubtful():
    turned = _spectrum(0.13, np.where(FREQ < 800e6, -1.0, 1.0))
    s = np.stack([turned, _spectrum(0.13), np.zeros(1024)])
    got = cal_polcheck.delay_check(s, FREQ, _solved(s), np.array([True, True, False]))
    assert [c["verdict"] for c in got] == ["doubtful", "passed", "undecided"]
    assert abs(got[0]["delay_ns"] - 0.13) > 0.5
    assert got[0]["squared_ns"] == pytest.approx(0.13, abs=0.01)
    message = cal_polcheck.delay_message(got, 3)
    assert "1 delay(s)" in message and "interval 0" in message
    assert cal_polcheck.delay_message(got[1:], 3) is None
    json.dumps(got)


def test_a_wholly_reversed_band_passes():
    # Its limit: the delay is right, only the sign of U and V is not.
    s = _spectrum(0.13, -1.0)[None]
    (got,) = cal_polcheck.delay_check(s, FREQ, _solved(s), np.array([True]))
    assert got["verdict"] == "passed"


def test_a_delay_the_square_cannot_hold_is_undecided():
    s = _spectrum(600.0)[None]
    (got,) = cal_polcheck.delay_check(s, FREQ, _solved(s), np.array([True]))
    assert got["verdict"] == "undecided"


def test_the_peak_is_the_kernels(pol_ms):  # noqa: F811
    _, sol, ld = cal_pol.kcross(pol_ms, **_options(pol_ms))
    ours = [
        cal_polcheck._peak_delay(s, ld.freq[1] - ld.freq[0])[0] for s in sol.spectrum
    ]
    assert np.allclose(ours, sol.delay_ns, rtol=1e-9, atol=1e-9)


def _options(ms):
    return {
        "field_id": 1,
        "combine": "scan",
        "weight_column": "WEIGHT",
        "model": unit(ms, 1, (1.0, 0.05, 0.08, 0.0)),
    }


@pytest.mark.parametrize("estimator", ["casa", "refined"])
def test_kcross_records_and_warns_without_changing_the_delay(
    pol_ms,  # noqa: F811
    monkeypatch,
    estimator,
):
    # Noise alone in each integration: some peaks and their squares disagree.
    kw = {**_options(pol_ms), "estimator": estimator, "solint": "int"}

    def solve(**more):
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            _, sol, _ = cal_pol.kcross(pol_ms, **kw, **more)
        return sol, [w for w in caught if w.category is cal_polcheck.KcrossDelayDoubt]

    sol, said = solve()
    assert len(said) == 1 and "KCROSS field 1" in str(said[0].message)
    checks = sol.settings["delay_check"]
    assert len(checks) == len(sol.ok)
    assert "doubtful" in {c["verdict"] for c in checks}
    chunked, _ = solve(budget=budget(1200))
    assert chunked.settings["delay_check"] == checks
    monkeypatch.setattr(cal_polcheck, "DELAY_LIMIT_NS", 1e9)
    quiet, said = solve()
    assert not said
    assert np.array_equal(quiet.delay_ns, sol.delay_ns)
    assert np.array_equal(quiet.err_ns, sol.err_ns)
