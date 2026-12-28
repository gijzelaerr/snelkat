# SPDX-License-Identifier: MIT
"""The arithmetic of research/results/sd-step-real-534/sd534.py (issue #534)."""

import json
import os
import shutil
import subprocess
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


PAIR = {"q1_f": 1.0, "q2": 1.0, "flux_m1": 1.0, "flux_bdsf": 1.0}
SOLVE = {"flagged_fraction": 0.6, "converged_fraction": 0.992}
STILL = {"jumps": 0, "solutions": 5, "not_finite": 0}


def test_the_safety_points(sd534):
    stalled = {**SOLVE, "converged_fraction": 0.0}
    still, jump = [STILL] * 2, [STILL, {**STILL, "jumps": 1}]
    assert sd534.unsafe(PAIR, [SOLVE] * 2, [stalled] * 2, still) == []
    assert sd534.unsafe(PAIR, [stalled] * 2, [SOLVE] * 2, still) == [
        "convergence, round 1", "convergence, round 2"]  # fmt: skip
    assert sd534.unsafe(PAIR, [SOLVE] * 2, [SOLVE] * 2, jump) == ["delay jump"]
    better = {**PAIR, "q1_f": 0.998}
    assert sd534.unsafe(better, [SOLVE] * 2, [SOLVE] * 2, jump) == []
    worse = {"q1_f": 1.002, "q2": 1.02, "flux_m1": 0.997, "flux_bdsf": 1.0}
    assert sd534.unsafe(worse, [SOLVE] * 2, [SOLVE] * 2, still) == [
        "held-out residual", "image rms", "flux_m1"]  # fmt: skip


@pytest.mark.parametrize("value", [float("nan"), float("inf"), None])
def test_a_missing_or_non_finite_score_is_undecided(sd534, value):
    good, still = [SOLVE] * 2, [STILL] * 2
    for k in PAIR:
        assert sd534.unsafe({**PAIR, k: value}, good, good, still) is None
        assert sd534.unsafe({x: 1.0 for x in PAIR if x != k}, good, good, still) is None
    for k in SOLVE:
        bad = [SOLVE, {**SOLVE, k: value}]
        assert sd534.unsafe(PAIR, bad, good, still) is None
        assert sd534.unsafe(PAIR, good, bad, still) is None
    assert sd534.unsafe(PAIR, good, good, [STILL, {**STILL, "jumps": value}]) is None
    assert sd534.unsafe(PAIR, good, good, [STILL, {**STILL, "solutions": 0}]) is None
    assert sd534.unsafe(PAIR, good, good, [STILL, {**STILL, "not_finite": 1}]) is None
    assert sd534.unsafe(PAIR, good[:1], good[:1], still[:1]) is None
    assert sd534.informative({"D-1": {"F": 1.0, "N": value}}) is None
    assert sd534.informative({}) is None
    assert sd534.informative({"D-1": {"F": 1.0, "N": 1.1}}) is True


def test_a_delay_that_is_not_finite_is_counted(sd534):
    d = np.array([[[0.0, np.nan]]])
    ok = np.ones((1, 1, 2), bool)
    got = sd534.moved(d, 0 * d, np.zeros((1, 1, 2)), 0, ok, np.array([1.0e9, 1.5e9]))
    assert got["not_finite"] == 1


def test_the_frozen_reading(sd534):
    ok, one = {"B-1/D-1": [], "B-2/D-2": [], "B8-1/D8-1": []}, [1.0, 1.0]

    def read(inform=True, bad=ok, long=one, short=(1.0,), wall=one, solve=one, rss=one):
        return sd534.reading(inform, bad, long, list(short), wall, solve, rss)

    assert read(inform=False) == "not informative"
    assert read(bad={**ok, "B-2/D-2": ["image rms"]}).startswith("no rec")
    assert "no gain" in read(solve=[0.95, 0.95])
    assert read(wall=[0.98, 0.99], solve=[0.8, 0.8]).startswith("recommend")
    assert read(short=[0.99], wall=[1.05, 1.06]).startswith("recommend")
    assert "no gain" in read(long=[0.99, 1.0])  # a quality gain in one repeat only
    assert "costs too much" in read(short=[0.99], wall=[1.12, 1.12])
    assert "costs too much" in read(short=[0.99], rss=[1.03, 1.05])
    nan = float("nan")
    for miss in (
        {"inform": None}, {"bad": {**ok, "B-2/D-2": None}}, {"bad": {}}, {"long": [1.0, nan]},
        {"long": [1.0]}, {"short": [nan]}, {"short": []}, {"wall": [1.0]}, {"wall": [1.0, nan]},
        {"wall": [1.0, 1.03]}, {"solve": [nan, 0.8]}, {"rss": [1.0, None]}, {"rss": []},
    ):  # fmt: skip
        assert read(**miss).startswith("undecided"), miss


@pytest.fixture
def root(sd534, tmp_path, monkeypatch):
    """A run root with the first four timed runs and the untimed ones, all valid, and a D-2 whose
    images are not D-1's."""
    monkeypatch.setattr(sd534, "T", tmp_path)
    monkeypatch.setattr(sd534, "V", tmp_path / "venv")
    monkeypatch.setattr(sd534, "need", lambda gb: None)
    monkeypatch.setenv("SD534_COMMIT", "aaaaaaaa")
    (tmp_path / "venv").mkdir()
    build = {"commit": "a" * 40, "wheel_sha256": "w", "so_sha256": "s"}
    sd534.dump(tmp_path / "venv/BUILD", build)
    sd534.dump(tmp_path / "input-check.json", {"digest": "in"})
    for a in sd534.ARMS:
        (tmp_path / f"cfg-{a}.yaml").write_text(a)
    for n in sd534.TIMED[:4] + sd534.UNTIMED:
        (tmp_path / n).mkdir()
        r = {"valid": True, "identity": sd534.identity(n), "wall_s": 100.0, "solve_wall_s": 50.0,
             "cpu_s": 900.0, "peak_rss_gb": 20.0, "solves": [SOLVE] * 2,
             "fits": {"i.fits": n if n == "D-2" else n[0]}, "gains": {"g": "g"}}  # fmt: skip
        if same := sd534.same_as(n, r):
            r["same_as"] = same
        sd534.dump(tmp_path / n / "result.json", r)
    return tmp_path


def finish(sd534, root, q1_f):
    """Every product that `score` reads, with the F ratio of B-2 / D-2 given."""
    names = sd534.needed()
    G = root / "gains"
    sd534.claim(G, sd534.made_from(names))
    sd534.dump(G / "joint.json", {"valid_fraction": 0.4})
    two = sd534.compared(names)
    sd534.dump(G / "moves.json", {f"{a}/{b}": {1: STILL, 2: STILL} for a, b in two})
    for n in sd534.scored(names):
        (root / f"post-{n}/post").mkdir(parents=True)
        for k in ("F", "N", "cat"):
            sd534.dump(root / f"post-{n}/post/{k}-R.json", {"robust": 1.0 + (k == "N")})
    sd534.claim(root / "pairs", sd534.pairs_from(names)[1])
    got = {f"{a}/{b}": {**PAIR, "q1_f": q1_f if a == "B-2" else 1.0} for a, b in two}
    held = {n: {"F": 1.0, "N": 1.1} for n in names}
    sd534.dump(root / "pairs/pairs.json", {"pairs": got, "held_out": held})


def test_a_repeat_with_other_bytes_is_scored_itself(sd534, root):
    names = sd534.needed()
    assert sd534.source("B-2") == "B-1" and sd534.source("D-2") == "D-2"
    assert sd534.scored(names) == ["D-1", "B-1", "D-2", *sd534.UNTIMED]
    assert ("B-2", "D-2") in sd534.compared(names)


@pytest.mark.parametrize("q1_f, want", [(1.0, "keep"), (1.01, "no rec"), (float("nan"), "undecided")])  # fmt: skip
def test_the_second_repeat_counts(sd534, root, q1_f, want):
    finish(sd534, root, q1_f)
    sd534.score()
    assert json.loads((root / "result.json").read_text())["reading"].startswith(want)


def test_a_missing_run_stops_the_score(sd534, root):
    shutil.rmtree(root / "B8-1")
    with pytest.raises(SystemExit, match="B8-1"):
        sd534.score()


def test_results_of_another_build_or_setting_are_refused(sd534, root, monkeypatch):
    finish(sd534, root, 1.0)
    (root / "cfg-B.yaml").write_text("another solint")
    assert sd534.done("D-1")
    for call in (lambda: sd534.done("B-1"), lambda: sd534.run("B-1"), sd534.score):
        with pytest.raises(SystemExit) as e:
            call()
        assert e.value.code == sd534.REFUSED
    (root / "cfg-B.yaml").write_text("B")
    build = json.loads((root / "venv/BUILD").read_text())
    sd534.dump(root / "venv/BUILD", {**build, "commit": "b" * 40})
    for commit in ("aaaaaaaa", "bbbbbbbb"):
        monkeypatch.setenv("SD534_COMMIT", commit)
        with pytest.raises(SystemExit) as e:
            sd534.done("D-1")
        assert e.value.code == sd534.REFUSED


def test_scores_made_from_other_runs_are_refused(sd534, root):
    finish(sd534, root, 1.0)
    p = root / "D-1/result.json"
    sd534.dump(p, {**json.loads(p.read_text()), "wall_s": 101.0})
    for call in (sd534.gains, lambda: sd534.post("D-1"), sd534.pairs, sd534.score):
        with pytest.raises(SystemExit) as e:
            call()
        assert e.value.code == sd534.REFUSED


def test_only_its_own_result_is_overwritten(sd534, root):
    finish(sd534, root, 1.0)
    out = root / "result.json"
    for other in ({"reading": "of something else"}, []):
        sd534.dump(out, other)
        with pytest.raises(SystemExit) as e:
            sd534.score()
        assert e.value.code == sd534.REFUSED
        assert json.loads(out.read_text()) == other
    out.unlink()
    sd534.score()
    sd534.score()  # its own: made again


@pytest.fixture
def preparing(sd534, tmp_path, monkeypatch):
    """`prep` on a small input; the tools and archives that it only looks for are the input too.
    T/K is a plain directory: `prep` links it only when it is absent, and an ordinary Windows
    account cannot make links."""
    pytest.importorskip("yaml")
    T = tmp_path / "T"
    k = T / "K"
    ms = k / "target-flagged.ms"
    for d in (ms, k / "output/continuum", k / "post", k / "q37-1", T / "venv"):
        d.mkdir(parents=True)
    for f in (ms / "table.dat", k / "post/K.npz", k / "post/cat-K.json", k / "post/sources.json",
              k / "bounds.json"):  # fmt: skip
        f.write_text("x")
    sd534.dump(k / "input-check.json", {"sha256": sd534.fsd.fair.tree_sha(ms)})
    build = {"commit": "a" * 40, "wheel_sha256": "w", "so_sha256": "s"}
    sd534.dump(T / "venv/BUILD", build)
    monkeypatch.setenv("SD534_COMMIT", "aaaaaaaa")
    for name, value in {"T": T, "V": T / "venv", "K_FROM": [k], "OLD": k, "PY": k, "BPY": k,
                        "Q_NPZ": k, "need": lambda gb: None}.items():  # fmt: skip
        monkeypatch.setattr(sd534, name, value)
    monkeypatch.setattr(sd534.fsd, "A14", k)
    monkeypatch.setattr(sd534.fsd, "W38", k)
    monkeypatch.setattr(sd534.fsd.scatter, "R_POST", k)
    monkeypatch.setattr(sd534.fsd, "sh", lambda cmd, **_: None)
    return T


@pytest.mark.parametrize(
    "name", ["cfg-D.yaml", "cfg-L8.yaml", "input-check.json", "build.json"]
)
@pytest.mark.parametrize("first", [True, False])
def test_prep_overwrites_no_file_that_is_not_its_own(sd534, preparing, name, first):
    """FIRST: prep has run before, and the file was replaced since."""
    if first:
        sd534.prep()
        made = {p.name: p.read_bytes() for p in preparing.iterdir() if p.is_file()}
        assert len(made) == 8
        sd534.prep()  # a retry changes nothing
        assert made == {p.name: p.read_bytes() for p in preparing.iterdir() if p.is_file()}  # fmt: skip
    (preparing / name).write_text('{"commit": "somebody else"}')
    with pytest.raises(SystemExit) as e:
        sd534.prep()
    assert e.value.code == sd534.REFUSED
    assert (preparing / name).read_text() == '{"commit": "somebody else"}'


@pytest.fixture
def posting(sd534, root, monkeypatch):
    """`post("D-1")` up to post.sh, which is replaced: it fails while `state["rc"]` is 1. Only
    post.sh follows the links that `post` makes, so none are made (Windows)."""
    monkeypatch.setattr(Path, "symlink_to", lambda *_: None)
    names = sd534.needed()
    sd534.claim(root / "gains", sd534.made_from(names))
    for f in ("joint", "D-1-2"):
        (root / f"gains/{f}.npz").write_text(f)
    old = root / "old"
    (old / "post").mkdir(parents=True)
    for f in ("cat-K.json", "sources.json"):
        (old / "post" / f).write_text("{}")
    monkeypatch.setattr(sd534, "OLD", old)
    monkeypatch.setattr(sd534.fsd, "W38", old)
    state = {"rc": 1, "made": 0, "seen": []}
    sm = root / "post-D-1/post/score-R.ms"

    def prep65(cmd, **_):
        assert cmd[2] == "score" and cmd[-1] == sm
        sm.mkdir()
        state["made"] += 1

    def post_sh(cmd, **_):
        state["seen"].append((sm / "made-from.json").exists())
        if state.get("killed"):
            raise KeyboardInterrupt
        return subprocess.CompletedProcess(cmd, state["rc"])

    monkeypatch.setattr(sd534.fsd, "sh", prep65)
    monkeypatch.setattr(sd534.subprocess, "run", post_sh)
    return state, sm


def test_a_replacement_after_a_failed_post_is_not_deleted(sd534, posting):
    state, sm = posting
    with pytest.raises(SystemExit, match="rc=1"):
        sd534.post("D-1")
    assert state["seen"] == [True] and not sm.exists()
    sm.mkdir()
    (sm / "table.dat").write_text("somebody's")
    state["rc"] = 0
    with pytest.raises(SystemExit) as e:
        sd534.post("D-1")
    assert e.value.code == sd534.REFUSED
    assert (sm / "table.dat").read_text() == "somebody's" and state["made"] == 1
    shutil.rmtree(sm)
    sd534.post("D-1")
    assert state["made"] == 2 and not sm.exists()
    sd534.post("D-1")  # finished: nothing is made
    assert state["made"] == 2


def test_an_interrupted_post_starts_again_from_its_own_score_ms(sd534, posting):
    state, sm = posting
    state["killed"] = True
    with pytest.raises(KeyboardInterrupt):
        sd534.post("D-1")
    assert (sm / "made-from.json").exists()
    state.update(killed=False, rc=0)
    sd534.post("D-1")
    assert state["made"] == 2 and not sm.exists()


FAKE = """#!/bin/bash
# In place of the Python that chain.sh calls: -I sd534.py STEP [NAME], or -I -c for the build.
case "$3 $4" in "$FAIL") exit "$RC";; esac
case $3 in
  done) [ -e "$SD534_T/$4" ] || exit 10 ;;
  run) touch "$SD534_T/$4" ;;
  third) exit 10 ;;
  scored) echo D-1 ;;
  score) echo {} > "$SD534_T/result.json" ;;
esac
"""


@pytest.mark.skipif(
    os.name == "nt" or not (shutil.which("ionice") and shutil.which("timeout")),
    reason="the chain needs ionice and timeout",
)
@pytest.mark.parametrize("fail, rc, end", [
    ("none", 0, "CHAIN-DONE"), ("pairs ", 1, "STOPPED at pairs"), ("score ", 1, "STOPPED at score"),
    ("gains ", 1, "STOPPED at gains"), ("scored ", 1, "STOPPED at scored"),
    ("post D-1", 1, "STOPPED at post D-1"), ("run B-1", 1, "STOPPED at B-1"),
    ("run B-1", 5, "STOPPED at B-1"), ("done D-2", 6, "STOPPED at D-2"),
    ("done L-1", 1, "STOPPED at L-1"), ("third ", 1, "STOPPED at third"),
])  # fmt: skip
def test_the_chain_stops_at_a_step_that_fails(tmp_path, fail, rc, end):
    fake, t = tmp_path / "python", tmp_path / "T"
    fake.write_text(FAKE)
    fake.chmod(0o755)
    lock = tmp_path / "lock"
    lock.write_text(
        '#!/bin/bash\nwhile [ "$1" != -- ]; do shift; done; shift; exec "$@"\n'
    )
    lock.chmod(0o755)
    env = {**os.environ, "SD534_T": str(t), "SD534_PY": str(fake), "SD534_LOCK": str(lock),
           "SD534_WAIT": "0", "FAIL": fail, "RC": str(rc)}  # fmt: skip
    got = subprocess.run(
        ["bash", str(HERE / "chain.sh"), "aaaaaaaa"], env=env, check=False
    )
    assert end in (t / "DONE").read_text()
    assert (got.returncode == 0) == (fail == "none")
