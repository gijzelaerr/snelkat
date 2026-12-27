# SPDX-License-Identifier: MIT
"""The arithmetic of research/results/sd-step-real-534/sd534.py (issue #534)."""

import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parents[1] / "research/results/sd-step-real-534"


@pytest.fixture(scope="module")
def sd534():
    before = list(sys.path)
    sys.path.insert(0, str(HERE))
    try:
        import sd534

        yield sd534
    finally:
        sys.path[:] = before


def test_the_arms_change_only_the_sd_terms(sd534):
    base = {
        "image": {"size": 1},
        "selfcal": {"rounds": 2, "terms": [{"type": "Sd", "solint": 120}] * 2},
    }
    assert sd534.config(base, "D") == base
    got = sd534.config(base, "B8")
    term = {"type": "Sd", "solint": 8, "start": "phase", "solver_step": "least_squares"}
    assert got["selfcal"]["terms"] == [term, term]
    assert {**got, "selfcal": base["selfcal"]} == base
    with pytest.raises(SystemExit):
        sd534.config(got, "D")


def test_the_mask_holds_only_what_every_arm_solved(sd534, tmp_path):
    """Two arms on different solution intervals: a row counts where both are valid."""
    rows = 12
    long = np.repeat([0, 1], 6)
    short = np.repeat([0, 1, 2, 3], 3)
    a, b = np.ones((2, 3, 2), bool), np.ones((4, 3, 2), bool)
    a[1, 0, 0] = False
    b[2, 2, 1] = False
    b[0, 1, 1] = False
    for name, bins, valid in (("a", long, a), ("b", short, b)):
        np.savez(tmp_path / name, bins=bins, valid=valid, freq=np.arange(3.0))
    sd534.joint([tmp_path / "a.npz", tmp_path / "b.npz"], tmp_path / "j.npz")
    j = np.load(tmp_path / "j.npz")
    assert len(j["bins"]) == rows
    np.testing.assert_array_equal(j["valid"][j["bins"]], a[long] & b[short])


def test_a_jump_is_half_way_to_the_first_sidelobe(sd534):
    freq = np.array([1.0e9, 1.5e9])  # 0.7 / bandwidth is 1.4 ns
    d = np.array([[[0.0, 1.3], [1.5, 9.0]]])
    ok = np.array([[[True, True], [True, False]]])
    got = sd534.moved(d, 0 * d, 0 * d + 2 * np.pi, 0 * d, ok, freq)
    assert got["jumps"] == 1 and got["solutions"] == 3
    assert got["phase_deg_50_95_max"][2] == pytest.approx(0, abs=1e-9)


def test_the_safety_points(sd534):
    pair = {"q1_f": 1.0, "q2": 1.0, "flux_m1": 1.0, "flux_bdsf": 1.0}
    solve = {"flagged_fraction": 0.6, "converged_fraction": 0.992}
    stalled = {**solve, "converged_fraction": 0.0}
    still, jump = [{"jumps": 0}] * 2, [{"jumps": 0}, {"jumps": 1}]
    assert sd534.unsafe(pair, [solve] * 2, [stalled] * 2, still) == []
    assert sd534.unsafe(pair, [stalled] * 2, [solve] * 2, still) == [
        "convergence, round 1", "convergence, round 2"]  # fmt: skip
    assert sd534.unsafe(pair, [solve] * 2, [solve] * 2, jump) == ["delay jump"]
    better = {**pair, "q1_f": 0.998}
    assert sd534.unsafe(better, [solve] * 2, [solve] * 2, jump) == []
    worse = {"q1_f": 1.002, "q2": 1.02, "flux_m1": 0.997, "flux_bdsf": 1.0}
    assert sd534.unsafe(worse, [solve] * 2, [solve] * 2, still) == [
        "held-out residual", "image rms", "flux_m1"]  # fmt: skip


def test_the_frozen_reading(sd534):
    ok, one = {"B": [], "B8": []}, [1.0, 1.0]
    read = sd534.reading
    assert read(False, ok, one, one, one, one) == "not informative"
    assert read(True, ok, one, [1.0], one, one) == "not informative"
    assert read(True, {"B": [], "B8": ["image rms"]}, one, one, one, one).startswith(
        "no rec"
    )
    assert "no gain" in read(True, ok, one, one, [0.95, 0.95], one)
    assert read(True, ok, one, [0.98, 0.99], [0.8, 0.8], one).startswith("recommend")
    assert read(True, ok, [1.0, 0.99], [1.05, 1.06], one, one).startswith("recommend")
    assert "costs too much" in read(True, ok, [1.0, 0.99], [1.12, 1.12], one, one)
    assert "costs too much" in read(True, ok, [1.0, 0.99], one, one, [1.03, 1.05])
