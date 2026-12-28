# SPDX-License-Identifier: MIT
"""The arithmetic of research/results/k-b-defaults-94/timing94.py (issue #94)."""

import importlib.util
import json
import shutil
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


def test_an_interval_that_only_one_run_has_is_a_change(timing94):
    off = {(0, float(t)): np.zeros((3, 2)) for t in range(3)}
    on = {k: v.copy() for k, v in off.items()}
    on[0, 3.0] = np.zeros((3, 2))
    assert timing94.k_changes(off, on, {})[1] == [{"field": 0, "interval": 3}]
    assert timing94.k_changes(on, off, {0: [3]})[1] == [{"field": 0, "interval": 3}]


def test_the_frozen_reading(timing94):
    def read(avg, full, rss=1.0, avg_ok=True, full_ok=True):
        m = {"avg": [rss, rss], "full": [rss, rss]}
        oks = {"avg": avg_ok, "full": full_ok}
        return timing94.reading(oks, {"avg": avg, "full": full}, m)

    flat = [1.01, 1.02]
    assert read(flat, [1.04, 1.05]) == "recommend on"
    assert read(flat, [1.10, 1.10]).startswith("to the owner")
    assert read(flat, flat, rss=1.06).startswith("to the owner")
    assert read(flat, [1.20, 1.20]) == "keep off"
    assert read(flat, [1.20, 1.20], rss=1.5) == "keep off"  # wall comes first
    assert read(flat, flat, full_ok=False).startswith("no recommendation")
    assert read([1.01, 1.04], flat).startswith("undecided")  # no third pair yet
    assert read([1.01, 1.04, 1.02], flat) == "recommend on"
    assert read([1.01, 1.06, 1.02], flat).startswith("undecided")


def test_a_missing_or_non_finite_value_is_undecided(timing94):
    fine, nan = {"avg": [1.0, 1.0], "full": [1.0, 1.0]}, float("nan")
    oks = {"avg": True, "full": True}
    assert timing94.reading(oks, fine, fine) == "recommend on"
    for x in ([1.0, nan], [1.0], [], [1.0, float("inf")]):
        bad = {**fine, "full": x}
        assert timing94.reading(oks, bad, fine).startswith("undecided")
        assert timing94.reading(oks, fine, bad).startswith("undecided")
    assert timing94.reading({"avg": True}, fine, fine).startswith("undecided")
    assert timing94.reading({**oks, "full": None}, fine, fine).startswith("undecided")
    got = {"off-1": bench(None), "on-1": bench(104.0)}
    assert not np.isfinite(timing94.ratios(got, "seconds")).any()


def test_the_unaveraged_chain_may_hold_the_largest_scan(timing94):
    """K solves a scan whole; both arms of a chain get the same limit and nothing else differs."""
    from snel import cal_chunks, core_chunks

    def plan(limit):
        budget = core_chunks.Budget(limit_gb=limit, nrows=558_558, cell=(1024, 4))
        one = np.zeros(148_428, int)
        return cal_chunks.plan(one, 1024, 4, budget.chain(), per_channel=False)

    with pytest.raises(core_chunks.MemoryLimitError):
        plan(core_chunks.DEFAULT_LIMIT_GB)
    sets = dict(x.split("=") for x in timing94.settings("full", "off-1"))
    assert plan(float(sets["data.memory_limit_gb"]))
    for chain in timing94.CHAINS:
        off, on = (timing94.settings(chain, n) for n in ("off-1", "on-1"))
        assert on == [*off, "calibrate.k_zero_start=true"]
        assert not any("solint" in x for x in on)


@pytest.fixture
def chain(timing94, tmp_path, monkeypatch):
    """Four finished runs of chain `avg` with K tables, as dev_bench.py leaves them."""
    build = {"commit": "a" * 40, "wheel_sha256": "w", "so_sha256": "s"}
    (tmp_path / "BUILD").write_text(json.dumps(build))
    for f in ("cfg", "manifest"):
        (tmp_path / f).write_text(f)
    monkeypatch.setattr(timing94, "BUILD", tmp_path / "BUILD")
    monkeypatch.setattr(
        timing94, "inputs", lambda: (tmp_path / "cfg", tmp_path / "manifest")
    )
    monkeypatch.setenv("K94_COMMIT", "aaaaaaaa")
    tables = {}
    monkeypatch.setattr(timing94, "delays", lambda p: (tables[p.parts[-4]], 0))
    for n in timing94.ORDER:
        d = tmp_path / "avg" / n
        (d / "run/calibrate").mkdir(parents=True)
        on = n.startswith("on")
        (d / "bench.json").write_text(
            json.dumps({"total_seconds": 1, **bench(1.0, K="on" if on else "off")})
        )
        step = {"name": "K", "solutions": [{"field_id": 0, "zero_start_intervals": [1]}]}  # fmt: skip
        summary = {"steps": [step], "tables": [{"type": "K", "name": "K", "path": "K"}]}
        (d / "run/calibrate/summary.json").write_text(json.dumps(summary))
        (d / "identity.json").write_text(json.dumps(timing94.identity("avg", n)))
        tables[n] = {(0, float(t)): np.full((3, 2), float(on and t == 1)) for t in range(3)}  # fmt: skip
    return tmp_path, tables


def test_every_on_run_is_checked(timing94, chain):
    root, tables = chain
    got = timing94.load(root, "avg")
    assert timing94.check(root, "avg", got)["ok"] is True
    tables["on-2"][0, 2.0][0, 0] = 5.0  # not an interval that the key kept
    c = timing94.check(root, "avg", got)
    assert c["ok"] is False
    assert c["on"]["on-2"]["changed_elsewhere"] == [
        {"table": "K", "field": 0, "interval": 2}
    ]
    del got["on-2"]
    assert timing94.check(root, "avg", got)["ok"] is None


def test_a_repeat_with_other_bytes_fails(timing94, chain):
    root, _ = chain
    got = timing94.load(root, "avg")
    got["on-2"]["stages"]["calibrate"]["sha256"]["K"] = "other"
    c = timing94.check(root, "avg", got)
    assert c["ok"] is False and c["repeats_differ"] == {"on-2": ["K"]}


def test_a_run_of_another_build_or_setting_is_refused(timing94, chain, monkeypatch):
    root, _ = chain
    timing94.one(root, "avg", "on-1")  # finished and its own: nothing is run
    (root / "cfg").write_text("another configuration")
    with pytest.raises(SystemExit, match="config_sha256"):
        timing94.load(root, "avg")
    (root / "cfg").write_text("cfg")
    build = json.loads((root / "BUILD").read_text())
    (root / "BUILD").write_text(json.dumps({**build, "commit": "b" * 40}))
    with pytest.raises(SystemExit, match="not aaaaaaaa"):
        timing94.one(root, "avg", "on-1")
    monkeypatch.setenv("K94_COMMIT", "bbbbbbbb")
    with pytest.raises(SystemExit, match="commit"):
        timing94.one(root, "avg", "on-1")
    (root / "avg/on-1/identity.json").unlink()
    with pytest.raises(SystemExit, match="REFUSED"):
        timing94.load(root, "avg")


def test_only_its_own_result_is_overwritten(timing94, chain):
    root, _ = chain
    out = root / "result.json"
    for other in ('{"reading": "of something else"}', "[]", "not json"):
        out.write_text(other)
        with pytest.raises(SystemExit, match="REFUSED"):
            timing94.score(root)
        assert out.read_text() == other
    out.unlink()
    timing94.score(root)  # `full` has no runs yet
    assert json.loads(out.read_text())["reading"].startswith("undecided")
    timing94.score(root)  # its own: made again


def test_no_result_is_written_without_a_run(timing94, chain):
    root, _ = chain
    shutil.rmtree(root / "avg")
    with pytest.raises(SystemExit, match="no finished run"):
        timing94.score(root)
    assert not (root / "result.json").exists()
