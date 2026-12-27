# SPDX-License-Identifier: MIT
"""The harness of research/multiscale-wsclean38-156.md: command lines and the frozen reading."""

import importlib.util
import json
import sys
from pathlib import Path

import pytest

HARNESS = (
    Path(__file__).resolve().parent.parent / "research/results/multiscale-156/ms156.py"
)


@pytest.fixture
def ms156(tmp_path, monkeypatch):
    if not HARNESS.exists():
        pytest.skip("research/ is not here (an installed package)")
    monkeypatch.setenv("MS156_T", str(tmp_path))
    before, had = list(sys.path), set(sys.modules)
    spec = importlib.util.spec_from_file_location("ms156", HARNESS)
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
        yield module
    finally:
        sys.path[:] = before
        for name in set(sys.modules) - had:
            if name in ("g7_nash", "compare", "image_terms", "dev_fixtures"):
                del sys.modules[name]


def _good(**change):
    return {"ring": 1.0, "inner": 1.0, "compact": 0.001, "flux": 0.0, "dirty": 1e-5,
            "compact_count": 20, **change}  # fmt: skip


def _runs(arm, walls, **end):
    end = {"threshold": True, "stop": "Threshold", "scales": [0, 13, 26], **end}
    return [
        {"name": f"P-{arm}-{i}", "wall_s": w, "end": end}
        for i, w in enumerate(walls, 1)
    ]


@pytest.mark.parametrize("case", ["P", "E"])
def test_both_imagers_get_the_same_cleaning_options(ms156, case):
    d, shm = Path("/d"), Path("/dev/shm/x")
    ours = [str(x) for x in ms156.command(case, "S", 16, d, "m.ms", shm, [])]
    theirs = [str(x) for x in ms156.command(case, "W", 16, d, "m.ms", shm, ["-x", "1"])]
    options = ms156.CASES[case]
    for argv in (ours, theirs):
        at = argv.index("-size")
        assert argv[at : at + len(options)] == options
        assert argv[-1] == "m.ms"
    assert theirs[theirs.index("-x") + 1] == "1"
    assert "-x" not in ours


def test_only_the_runs_of_the_plan(ms156):
    assert ms156.split("E-W-3") == ("E", "W", "3")
    assert ms156.split("E-w-both") == ("E", "w", "both")
    for bad in ("E-S-one", "P-S-4", "P-w-other", "Q-S-1"):
        with pytest.raises(SystemExit):
            ms156.split(bad)


def test_the_limits_count_both_ways(ms156):
    assert ms156.misses(_good()) == []
    assert ms156.misses(_good(ring=1.03)) == ["ring"]
    assert ms156.misses(_good(ring=0.97)) == ["ring"]
    assert ms156.misses(_good(inner=0.94, flux=-0.03)) == ["inner", "flux"]


def test_the_frozen_reading(ms156):
    s, w = _runs("S", [10, 11, 12]), _runs("W", [13, 14, 15])
    assert ms156.undecided(s, w, _good()) == []
    assert ms156.speed(s, w) == "faster"
    assert ms156.speed(w, s) == "slower"
    assert ms156.speed(s, _runs("W", [12, 14, 15])) == "level"
    assert ms156.undecided(s[:2], w, _good())
    assert ms156.undecided(s, _runs("W", [1, 1, 1], threshold=False), _good())
    assert ms156.undecided(s, _runs("W", [1, 1, 1], scales=[0, 13]), _good())
    assert ms156.undecided(s, _runs("W", [1, 1, 1], scales=[0, 14, 26]), _good()) == []
    assert ms156.undecided(s, w, _good(dirty=2e-3))
    assert "no speed claim" in ms156.reading([], ["flux"], "faster")
    assert ms156.reading(["x"], [], "faster").startswith("not decided")


def test_how_a_wsclean_run_ended(ms156, tmp_path):
    log = """Scale info:
- Scale 0, bias factor=1, psfpeak=1, gain=0.1, kernel peak=0.07
- Scale 10, bias factor=1.7, psfpeak=0.38, gain=0.25, kernel peak=0.03
- Scale 0, bias factor=1, psfpeak=1, gain=0.1, kernel peak=0.07
4 major iterations were performed.
Total: 925 components (80.82 Jy)
"""
    end = ms156.end_state("W", tmp_path, log, "P")
    assert end["threshold"]
    assert end["scales"] == [0, 10]
    assert (end["major_cycles"], end["components"]) == (4, 925)
    for bad in ("WARNING: Multiscale clean diverged.\n",
                "Maximum number of major iterations was reached: not continuing.\n"):  # fmt: skip
        assert not ms156.end_state("W", tmp_path, bad + log, "P")["threshold"]
    assert not ms156.end_state("W", tmp_path, "", "P")["threshold"]
    full = log.replace("925", "1000000")
    assert not ms156.end_state("W", tmp_path, full, "P")["threshold"]


def test_the_search_takes_the_fastest_setting_that_keeps_the_image(ms156, monkeypatch):
    def put(name, wall, flags):
        d = ms156.T / "runs" / name
        d.mkdir(parents=True)
        r = {"name": name, "wall_s": wall, "flags": flags, "valid": True, "rc": 0,
             "end": {"threshold": True}}  # fmt: skip
        (d / "result.json").write_text(json.dumps(r))

    for k, wall in (("base", 100), ("pd2048", 60), ("pd1024", 50)):
        put(f"P-w-{k}", wall, ms156.SEARCH[k])
    monkeypatch.setattr(
        ms156, "images", lambda n, b: _good(flux=0.05 if "1024" in n else 0.0)
    )
    ms156.pick("P")
    assert ms156.flags_for("P", "W", "1") == ms156.SEARCH["pd2048"]
    assert ms156.best_pd() == "pd2048"
    put("E-w-base", 100, [])
    put("E-w-pd2048", 99, ms156.SEARCH["pd2048"])  # under 2 %: does not count
    put("E-w-pg3", 90, ms156.SEARCH["pg3"])
    assert not ms156.wanted("E-w-both")
    assert not ms156.wanted("E-w-pd1024")
    ms156.pick("E")
    assert ms156.flags_for("E", "W", "2") == ms156.SEARCH["pg3"]
    assert ms156.flags_for("E", "S", "2") == []
