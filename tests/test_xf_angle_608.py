# SPDX-License-Identifier: MIT
"""Issue #608: the two reports on a polarised calibrator's cross-hand solves,
`snel.cal_polcheck`. A KCROSS delay on a side peak and an Xf solution on the
wrong half turn are named; no solution changes."""

import json
import warnings
from contextlib import nullcontext
from pathlib import Path

import numpy as np
import pytest
from snel import cal_pol, cal_polcheck, calmodels, simtruth
from test_w3b_chainchunks import budget, cal_ms, pol_ms, unit  # noqa: F401

pytest.importorskip("snel._core")

FEED = -np.pi / 2
UHF = 544e6 + 544e6 * (np.arange(256) + 0.5) / 256
LBAND = 856e6 + 856e6 * (np.arange(256) + 0.5) / 256


def _case(source, freq, scans, noise=0.05, delay_ns=0.13, seed=608):
    """`(Loaded, true x, model rows)`: a calibrator with the published angle and
    fraction seen through a smooth cross-hand phase, solved against the `nrao`
    model. `scans`: `(parallactic angle in degrees, RM)` of each."""
    rng = np.random.default_rng(seed)
    nant, ntime = 8, 5
    p, q = np.triu_indices(nant, 1)
    nbl, nchan = len(p), len(freq)
    a1, a2 = np.tile(p, ntime * len(scans)), np.tile(q, ntime * len(scans))
    scan = np.repeat(np.arange(len(scans)) + 1, ntime * nbl)
    step = np.repeat(np.tile(np.arange(ntime), len(scans)), nbl)
    psi = np.array([s[0] for s in scans])[scan - 1] + 0.3 * step
    angle = np.radians(psi) + FEED
    stokes = calmodels.nrao_xcal(source).stokes(freq)
    hands = calmodels.correlations(stokes, [9, 10, 11, 12])
    sky = np.broadcast_to(hands, (len(a1), nchan, 4))
    p_true = cal_polcheck.polarised_fractions(source, freq)
    p_true = p_true[len(p_true) // 2]
    data = np.empty((len(a1), nchan, 4), complex)
    for k, (_, rm) in enumerate(scans):
        chi = cal_polcheck.intrinsic_angle(source, freq)
        chi = chi + rm * (cal_polcheck.C / freq) ** 2
        i = stokes[:, 0]
        true = np.stack(
            [i, i * p_true * np.cos(2 * chi), i * p_true * np.sin(2 * chi), 0 * i], -1
        )
        data[scan == k + 1] = calmodels.correlations(true, [9, 10, 11, 12])
    model = simtruth.rotate(np.array(sky), angle, angle)
    data = simtruth.rotate(data, angle, angle)
    x = np.exp(1j * (0.7 + 2 * np.pi * delay_ns * 1e-9 * (freq - freq.mean())))
    data[..., 1] *= x
    data[..., 2] *= np.conj(x)
    data += noise * (rng.normal(size=data.shape) + 1j * rng.normal(size=data.shape))
    ld = cal_pol.Loaded(
        ms=Path("unit.ms"),
        field_id=0,
        rows=np.arange(len(a1)),
        cols={
            "ANTENNA1": a1,
            "ANTENNA2": a2,
            "TIME": 1e4 * scan + 8.0 * step,
            "SCAN_NUMBER": scan,
        },
        data=np.ascontiguousarray(data, np.complex64),
        model=np.ascontiguousarray(model, np.complex64),
        weights=np.full(data.shape, 1 / max(noise, 0.01) ** 2, np.float32),
        flag=np.zeros(data.shape, bool),
        flag_row=np.zeros(len(a1), bool),
        freq=freq,
        nant=nant,
        names=[f"m{a:03d}" for a in range(nant)],
        positions=np.zeros((nant, 3)),
        time_bin=np.zeros(len(a1), np.int64),
        keys=[(0, 0)],
        angles=(angle, angle),
    )
    return ld, x, sky


class _Field:
    def __init__(self, source):
        self.direction = np.radians(cal_polcheck.POSITIONS.get(source, (10.0, -30.0)))

    def getcol(self, name, *args):
        assert name == "PHASE_DIR"
        return self.direction.reshape(1, 1, 2)


def _xf(monkeypatch, ld, sky, source):
    monkeypatch.setattr(cal_pol, "_chunked", lambda *a, **k: (ld, None))
    monkeypatch.setattr(cal_pol, "_table", lambda *a, **k: None)  # no MS here
    monkeypatch.setattr(
        cal_pol.core_ms, "open_table", lambda *a, **k: nullcontext(_Field(source))
    )
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        _, sol, _ = cal_pol.xf(Path("unit.ms"), field_id=0, model=sky)
    said = [w for w in caught if w.category is cal_polcheck.XfBranchDoubt]
    return sol, said


def _truly_wrong(sol, x):
    return np.abs(np.angle(sol.x[0] * np.conj(x))) > np.pi / 2


# (source, band, scan (angle, RM), verdict)
CASES = {
    "nearly the whole UHF band": ("3C138", UHF, (-132.5, -3.5), "wrong_branch"),
    "the lower part of UHF": ("3C286", UHF, (146.0, -5.6), "mixed"),
    "the bottom of L band": ("3C138", LBAND, (-137.8, -4.1), "mixed"),
    "L band, right": ("3C286", LBAND, (172.0, -0.3), "passed"),
    "UHF, right": ("3C286", UHF, (172.0, -0.2), "passed"),
}


@pytest.mark.parametrize("name", CASES)
def test_the_verdict_is_the_injected_truth(monkeypatch, name):
    source, freq, scan, verdict = CASES[name]
    ld, x, sky = _case(source, freq, [scan])
    alone = cal_pol.xf_solve(ld)
    sol, said = _xf(monkeypatch, ld, sky, source)
    (got,) = sol.settings["branch_check"]
    assert got["verdict"] == verdict, got
    assert got["source"] == source and got["scan"] == 1
    assert got["rm"] == pytest.approx(scan[1], abs=0.5)
    used = cal_polcheck._usable(source, freq)
    wrong = _truly_wrong(sol, x) & used
    assert wrong.any() == (verdict != "passed")
    assert len(said) == (verdict != "passed")
    if said:
        lo, hi = got["wrong_mhz"]
        at = freq[wrong] / 1e6
        assert lo == pytest.approx(at.min(), abs=5)
        assert hi == pytest.approx(at.max(), abs=40)  # near a turn U is weak
        assert f"scan 1 {lo:.0f}-{hi:.0f} MHz" in str(said[0].message)
        assert "The solution is unchanged" in str(said[0].message)
    assert np.array_equal(sol.x, alone.x)
    assert np.array_equal(sol.err, alone.err)
    json.dumps(sol.settings["branch_check"])


def test_a_calibrator_on_the_feed_axis_is_undecided(monkeypatch):
    # Parallactic angle -147 degrees puts 3C 286's 33 degrees on the axis.
    ld, _, sky = _case("3C286", UHF, [(-147.6, -5.0)])
    sol, said = _xf(monkeypatch, ld, sky, "3C286")
    (got,) = sol.settings["branch_check"]
    assert got["verdict"] == "undecided" and "feed axis" in got["reason"]
    assert not said


def test_scans_combined_in_one_solution_are_judged_apart(monkeypatch):
    ld, _, sky = _case("3C286", UHF, [(-120.0, -0.2), (146.0, -5.6)])
    sol, _ = _xf(monkeypatch, ld, sky, "3C286")
    got = sol.settings["branch_check"]
    assert [c["scan"] for c in got] == [1, 2]
    assert got[1]["rm"] == pytest.approx(-5.6, abs=0.5)


def test_other_fields_and_models_are_left_alone(monkeypatch):
    ld, _, sky = _case("3C286", UHF, [(146.0, -5.6)])
    sol, said = _xf(monkeypatch, ld, sky, "a target")
    assert "branch_check" not in sol.settings and not said
    extended = np.array(sky)
    extended[-1] *= 1.5  # not one point source
    sol, said = _xf(monkeypatch, ld, extended, "3C286")
    assert "branch_check" not in sol.settings and not said


def test_noise_is_no_verdict_against_the_solution(monkeypatch):
    ld, _, sky = _case("3C286", UHF, [(172.0, -0.3)], noise=300.0)
    sol, said = _xf(monkeypatch, ld, sky, "3C286")
    assert sol.settings["branch_check"][0]["verdict"] in ("undecided", "model_failure")
    assert not said


def test_chunks_and_averages_give_the_same_spectra(pol_ms, monkeypatch):  # noqa: F811
    seen = []

    def spy(source, spectrum, *args):
        seen.append((spectrum, args))
        return {"source": source, "verdict": "undecided"}

    monkeypatch.setattr(cal_polcheck, "calibrator_at", lambda *a: "3C286")
    monkeypatch.setattr(cal_polcheck, "branch_check", spy)
    kw = {
        "field_id": 1,
        "combine": "scan",
        "weight_column": "WEIGHT",
        "model": unit(pol_ms, 1, (1.0, 0.05, 0.08, 0.0)),
    }
    for more in ({}, {"budget": budget(1200)}, {"budget": budget(10_000, rows=7)}):
        cal_pol.xf(pol_ms, **kw, **more)
    cal_pol.xf(pol_ms, average_time=True, **kw)
    assert len(seen) == 4 and np.any(seen[0][0] != 0)
    for spectrum, args in seen[1:3]:
        assert np.allclose(spectrum, seen[0][0], rtol=1e-12, atol=1e-12)
        assert np.array_equal(args[3], seen[0][1][3])
    # An average holds a small span of the angle, so it is close, not equal.
    assert np.allclose(seen[3][0], seen[0][0], rtol=2e-2, atol=2e-2)


def _spectrum(freq, delay, sign):
    return sign * np.exp(2j * np.pi * delay * 1e-9 * freq)


def test_a_delay_on_a_side_peak_is_doubtful():
    freq = 544e6 + 531250.0 * np.arange(1024)
    turned = _spectrum(freq, 0.13, np.where(freq < 800e6, -1.0, 1.0))
    good = _spectrum(freq, 0.13, 1.0)
    s = np.stack([turned, good, np.zeros_like(good)])
    df = freq[1] - freq[0]
    delays = [cal_polcheck._peak_delay(v, df)[0] for v in s]
    got = cal_polcheck.delay_check(s, freq, delays, np.array([True, True, False]))
    assert [c["verdict"] for c in got] == ["doubtful", "passed"]
    assert abs(got[0]["delay_ns"] - 0.13) > 0.5
    assert got[0]["squared_ns"] == pytest.approx(0.13, abs=0.01)
    message = cal_polcheck.delay_message(got, 3)
    assert "1 delay(s)" in message and "interval 0" in message
    assert cal_polcheck.delay_message(got[1:], 3) is None
    json.dumps(got)


def test_a_wholly_reversed_band_passes_the_delay_check():
    # Its limit: the square has no sign, so this case needs the angle check.
    freq = 544e6 + 531250.0 * np.arange(1024)
    s = _spectrum(freq, 0.13, -1.0)[None]
    (got,) = cal_polcheck.delay_check(s, freq, [0.13], np.array([True]))
    assert got["verdict"] == "passed"


def test_a_delay_the_square_cannot_hold_is_undecided():
    freq = 544e6 + 531250.0 * np.arange(1024)
    s = _spectrum(freq, 600.0, 1.0)[None]
    (got,) = cal_polcheck.delay_check(s, freq, [600.0], np.array([True]))
    assert got["verdict"] == "undecided"


def test_kcross_records_and_warns_without_changing_the_delay(monkeypatch):
    ld, _, _ = _case("3C286", UHF, [(146.0, -5.6)])
    alone = cal_pol.kcross_solve(ld)
    monkeypatch.setattr(cal_pol, "_chunked", lambda *a, **k: (ld, None))
    monkeypatch.setattr(cal_pol, "_table", lambda *a, **k: None)
    with pytest.warns(cal_polcheck.KcrossDelayDoubt, match="KCROSS field 0"):
        _, sol, _ = cal_pol.kcross(Path("unit.ms"), field_id=0)
    assert np.array_equal(sol.delay_ns, alone.delay_ns)
    assert abs(sol.delay_ns[0] - 0.13) > 0.5
    assert sol.settings["delay_check"][0]["squared_ns"] == pytest.approx(0.13, abs=0.2)


def test_the_published_curves():
    # Perley et al. (2026): the two pieces meet at 1 GHz to 0.1 degrees; 3C 286
    # is polarised at "only 2%" at 540 MHz and "about 8.5%" at 1 GHz.
    for source in ("3C286", "3C138"):
        below, above = np.degrees(
            cal_polcheck.intrinsic_angle(source, [0.9999999e9, 1e9])
        )
        assert abs(below - above) < 0.11
    p = cal_polcheck.polarised_fractions("3C286", [0.58e9, 1.0e9])[0]
    assert p[0] == pytest.approx(0.02, abs=0.003)
    assert p[1] == pytest.approx(0.085, abs=0.003)
    assert cal_polcheck.calibrator_at(202.7845, 30.5092) == "3C286"
    assert cal_polcheck.calibrator_at(-157.2155, 30.5092) == "3C286"
    assert cal_polcheck.calibrator_at(80.29, 16.65) is None
