# SPDX-License-Identifier: MIT
"""The reading of research/cube-throughput-222.md: anything missing, changed or not finite is undecided."""

import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest
from astropy.io import fits

pytest.importorskip("resource")  # the runner is for nash; Windows has no such module

RUNNER = Path(__file__).resolve().parents[1] / "research/results/cube-222/cube222.py"
KINDS = {"D": ("dirty", "psf"), "C": ("residual", "image")}


@pytest.fixture
def cube(tmp_path, monkeypatch):
    """The runner on a finished set of rounds in which snelkat is faster and the products are equal."""
    monkeypatch.setenv("ROOT222", str(tmp_path))
    monkeypatch.setenv("CHANNELS222", "2")
    spec = importlib.util.spec_from_file_location("cube222", RUNNER)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    m.MS.mkdir(parents=True)
    (m.MS / "table.dat").write_text("x")
    (tmp_path / "input.json").write_text(json.dumps(m.hashes(m.MS)))
    noise = np.random.default_rng(1).normal(size=(8, 8))
    for job, kinds in KINDS.items():
        for j in (m.JMAX, 1):
            for tool, wall in (("snelkat", 10.0), ("wsclean", 20.0)):
                for rep in (1, 2, 3):
                    d = tmp_path / "rounds" / f"{tool}-{job}-j{j}-r{rep}"
                    d.mkdir(parents=True)
                    r = {"tool": tool, "job": job, "j": j, "rep": rep, "dir": str(d), "valid": True,
                         "wall_s": wall + rep, "cpu_s": 1.0, "memory_gb": 1.0,
                         "channels_per_core_hour": 1.0}  # fmt: skip
                    (d / "result.json").write_text(json.dumps(r))
                    for k in range(2 if rep == 1 else 0):
                        for kind in kinds:
                            fits.writeto(d / f"{tool[0]}-{k:04d}-{kind}.fits", noise)
    return m


def _read(m):
    """`score` and `table`: each job's verdict, and S2's."""
    m.score()
    m.table()
    lines = (m.R / "table.md").read_text().splitlines()
    cells = [x.split(" | ") for x in lines if x.startswith(("| D", "| C"))]
    return {f"{c[0][2:]}{c[1]}": c[2] for c in cells}, lines[-1]


def _planes(m, tool, job, kind, j=1):
    return sorted((m.R / f"rounds/{tool}-{job}-j{j}-r1").glob(f"*-{kind}.fits"))


def _edit(path, change):
    x = fits.getdata(path).astype(float)
    fits.writeto(path, change(x), overwrite=True)


def test_a_whole_set_is_decided(cube):
    verdicts, s2 = _read(cube)
    assert len(verdicts) == 4
    assert set(verdicts.values()) == {"snelkat faster"}
    assert s2.startswith("S2: a gain")


def _offset(m):
    """An rms ratio of 1.414 with the same standard deviation."""
    for p in _planes(m, "snelkat", "C", "residual"):
        _edit(p, lambda x: x + np.sqrt(np.mean(x**2)))


def _nan(m):
    def one(x):
        x[0, 0] = np.nan
        return x

    _edit(_planes(m, "wsclean", "C", "residual")[1], one)


def _nan_image(m):
    _edit(_planes(m, "snelkat", "C", "image")[0], lambda x: x * np.nan)


def _all_empty(m):
    for tool in ("snelkat", "wsclean"):
        for p in _planes(m, tool, "C", "residual"):
            _edit(p, lambda x: x * 0)


def _no_plane(m):
    _planes(m, "snelkat", "C", "residual")[0].unlink()


def _no_pair(m):
    (m.R / "rounds/wsclean-C-j1-r2/result.json").unlink()


def _no_runs(m):
    for p in m.R.glob("rounds/*-C-j1-*/result.json"):
        p.unlink()


def _no_wall(m):
    p = m.R / "rounds/wsclean-C-j1-r3/result.json"
    p.write_text(json.dumps(json.loads(p.read_text()) | {"wall_s": float("nan")}))


@pytest.mark.parametrize(
    "fault",
    [_offset, _nan, _nan_image, _all_empty, _no_plane, _no_pair, _no_runs, _no_wall],
)
def test_a_fault_leaves_its_job_undecided(cube, fault):
    fault(cube)
    verdicts, s2 = _read(cube)
    assert verdicts.pop("C1").startswith("undecided")
    assert len(verdicts) == 3
    assert set(verdicts.values()) == {"snelkat faster"}
    assert s2 == "S2: undecided"


@pytest.mark.parametrize("change", ["contents", "record"])
def test_a_changed_input_leaves_everything_undecided(cube, change):
    if change == "contents":
        (cube.MS / "table.dat").write_text("y")
    else:
        (cube.R / "input.json").unlink()
    verdicts, s2 = _read(cube)
    assert len(verdicts) == 4
    assert all(v.startswith("undecided") for v in verdicts.values())
    assert s2 == "S2: undecided"


def test_every_job_gets_three_pairs(cube, monkeypatch):
    runs = []

    def run(group, tool, job, setting, j, rep):
        runs.append((tool, job, j, rep))
        return {"dir": str(cube.R / "none")}

    monkeypatch.setattr(cube, "run", run)
    won = {f"{t}-{job}": {"setting": "x"} for t in cube.SETTINGS for job in cube.JOBS}
    (cube.R / "choice.json").write_text(json.dumps(won))
    cube.rounds()
    assert len(runs) == len(set(runs)) == 2 * 2 * 2 * 3


def test_one_thread_means_one(cube, tmp_path):
    for setting in cube.SETTINGS["wsclean"]:
        cmd, _ = cube.command("wsclean", "D", setting, 1, tmp_path, 2)
        assert "-parallel-gridding" not in cmd
        assert cmd[cmd.index("-parallel-reordering") + 1] == "1"
        assert cmd.count("-parallel-reordering") == 1
