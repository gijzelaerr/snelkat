# SPDX-License-Identifier: MIT
"""The arithmetic of research/results/k-b-defaults-94/timing94.py (issue #94)."""

import importlib.util
from pathlib import Path

import numpy as np
import pytest

PATH = (
    Path(__file__).resolve().parents[1] / "research/results/k-b-defaults-94/timing94.py"
)


@pytest.fixture(scope="module")
def timing94():
    spec = importlib.util.spec_from_file_location("timing94", PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def bench(wall, **files):
    return {
        "stages": {
            "calibrate": {"seconds": wall, "rc": 0, "sha256": files, "ms_sha256": {}}
        }
    }


def test_ratios_need_both_runs_of_a_pair(timing94):
    got = {"off-1": bench(100.0), "on-1": bench(104.0), "on-2": bench(103.0)}
    assert timing94.ratios(got, "seconds") == [1.04]
    assert timing94.spread([1.04]) == float("inf")


def test_a_changed_added_or_missing_file_differs(timing94):
    a, b = bench(1, x="1", y="2"), bench(1, x="1", y="3", z="4")
    assert timing94.differing(a, a) == []
    assert timing94.differing(a, b) == ["y", "z"]


def test_k_changes_separates_kept_intervals_from_others(timing94):
    off = {(0, float(t)): np.zeros((3, 2)) for t in range(4)}
    on = {k: v.copy() for k, v in off.items()}
    on[0, 1.0][2, 0] = -2335.0
    listed, other = timing94.k_changes(off, on, {0: [1]})
    assert listed == [
        {"field": 0, "interval": 1, "flags_changed": False, "max_change_ns": 2335.0}
    ]
    assert other == []
    on[0, 3.0][0, 1] = 1e-9
    assert timing94.k_changes(off, on, {0: [1]})[1] == [{"field": 0, "interval": 3}]
    off[0, 2.0][0, 0] = on[0, 2.0][0, 0] = np.nan  # flagged in both: no change
    assert len(timing94.k_changes(off, on, {0: [1]})[1]) == 1


def test_the_frozen_reading(timing94):
    def read(avg, full, rss=1.0, ok=True):
        m = {"avg": [rss, rss], "full": [rss, rss]}
        return timing94.reading(ok, {"avg": avg, "full": full}, m)

    assert read([1.01, 1.02], [1.04, 1.05]) == "recommend on"
    assert read([1.01, 1.02], [1.10, 1.10]).startswith("to the owner")
    assert read([1.01, 1.02], [1.01, 1.02], rss=1.06).startswith("to the owner")
    assert read([1.01, 1.02], [1.20, 1.20]) == "keep off"
    assert read([1.01, 1.02], [1.01, 1.02], ok=False).startswith("no recommendation")
    assert read([1.01, 1.04], [1.01, 1.02]).startswith(
        "not decided"
    )  # no third pair yet
    assert read([1.01, 1.04, 1.02], [1.01, 1.02]) == "recommend on"
    assert read([1.01, 1.06, 1.02], [1.01, 1.02]).startswith("not decided")
