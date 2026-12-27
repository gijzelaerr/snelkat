# SPDX-License-Identifier: MIT
"""The script of research/contsub-quality-224.md: each recipe removes a smooth
continuum, what a line loses is measured, the real arm reproduces `snel line`,
and the rule reads as frozen."""

import importlib.util
import json
import math
import shutil
from pathlib import Path

import numpy as np
import pytest
from snel import core_ms, core_ms_write, gemclean, line, line_fit

ROOT = Path(__file__).resolve().parents[1]


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


recipes = _load("recipes_224", "research/results/contsub-quality-224/recipes.py")
writer = pytest.mark.skipif(
    not core_ms_write.has_creator(), reason="extension built without the table writer"
)


def test_the_median_filter_leaves_a_line_and_removes_a_slope():
    rng, x = np.random.default_rng(1), np.arange(200.0)
    noise = 0.05 * rng.normal(size=(6, 200))
    bump = np.exp(-0.5 * ((x - 90) / 5) ** 2)
    slope = 2 + 5e-4 * x
    fit = recipes.median_smooth(x, slope + bump + noise, 31, 16)
    assert np.abs(fit - slope).max() < 0.1
    # channels without data, and channels that are masked by hand
    holed = slope + noise
    holed[:, 60:70] = np.nan
    forced = (x >= 100) & (x < 110)
    odd = holed + np.where(forced, 9.0, 0.0)
    fit = recipes.median_smooth(x, odd, 9, 4, forced)
    assert np.isfinite(fit).all() and np.abs(fit - slope).max() < 0.15
    assert np.isnan(recipes.median_smooth(x, np.full((2, 200), np.nan), 9, 4)).all()


def test_a_point_is_imaged_where_it_was_put():
    uvw, a1, a2, at = recipes.tracks([-0.1, 0.0, 0.1])
    assert len(uvw) == 3 * 2016 and at.max() == 2 and (a1 < a2).all()
    assert 7000 < np.hypot(*uvw[:, :2].T).max() < 8000
    freq, setup = np.array([1.42e9]), {"size": 512, "scale": 3.0}
    y, x = 300, 180
    step = 3.0 * recipes.ARCSEC
    vis = recipes.wave(uvw, freq, -(x - 256) * step, (y - 256) * step)
    ((_, (picture,)),) = recipes.planes(uvw, freq, [vis], np.ones(vis.shape), setup)
    assert picture[y, x] == pytest.approx(1.0, abs=1e-4)
    assert np.unravel_index(picture.argmax(), picture.shape) == (y, x)


@pytest.fixture
def narrow(monkeypatch):
    """Small discs, so that twenty fit in a small image."""
    monkeypatch.setattr(recipes, "RADIUS", 60.0)
    monkeypatch.setattr(recipes, "APART", 130.0)
    small = {"size": 640, "scale": 3.0, "window": 9, "grow": 4, "segments": 4000.0}
    monkeypatch.setattr(recipes, "REAL", small)
    return small


def test_simulation(narrow):
    setup = {**narrow, "segments": 1000.0, "window": 31, "grow": 16}
    out = recipes.simulate(None, 120, 6, setup)
    json.dumps(out)
    r = {name: v["r"] for name, v in out["residual"].items()}
    assert r["M"] > r["MU"] and r["M"] > r["MF"]
    kept = out["line_flux"]
    assert kept["M"]["all"] == pytest.approx(1, abs=1e-6)
    assert kept["MU"]["all"] < 1  # a line in the fitted channels is taken in part
    assert len(out["lines"]) == 20 and sum(v["near"] for v in out["lines"]) == 10


@writer
def test_real_arm_is_snel_line(narrow, tmp_path):
    # this simulation's channels are 5 times as wide as the real cut's
    narrow["segments"] = 20_000.0
    sim = _load("ts_p1_sim_224", "examples/ts_p1_sim.py")
    argv = ["tsp1-held2", str(tmp_path / "sim"), "--ntime", "120", "--nant", "7"]
    (tmp_path / "sim").mkdir()
    ms = Path(sim.main([*argv, "--nchan", "96"]))
    other = tmp_path / "other.ms"
    shutil.copytree(ms, other)
    line.subtract_model(other)
    line.uv_contsub(other, fitspw=recipes.FIT, order=1)
    field = ["--field", "3"]
    a, b = tmp_path / "a", tmp_path / "b"
    assert recipes.main(["real", str(ms), *field, "--out", str(a)]) == 0
    assert recipes.main(["casa", str(ms), str(other), *field, "--out", str(b)]) == 0
    one, two = (json.loads((p / "result.json").read_text()) for p in (a, b))
    for name in recipes.RECIPES:
        assert one["held_out"][name]["r"] == pytest.approx(
            two["held_out"][name]["r"], rel=1e-3
        )
    # the deciding run: a model cleaned without the held-out channels
    blind = tmp_path / "blind.ms"
    shutil.copytree(ms, blind)
    assert recipes.main(["hold-out", str(blind)]) == 0
    with core_ms.open_table(blind) as t, core_ms.open_table(ms) as u:
        flag, before = t.getcol("FLAG"), u.getcol("FLAG")
    assert flag[:, 60:70].all() and np.array_equal(flag[:, :60], before[:, :60])
    argv = "-size 256 256 -scale 6asec -weight briggs 0.5 -niter 100 -mgain 0.8"
    argv += " -channels-out 2 -data-column CORRECTED_DATA -field 3 -name"
    assert not gemclean.main([*argv.split(), str(tmp_path / "m"), str(blind)])
    c = tmp_path / "c"
    model = ["--model", str(tmp_path / "m"), "--channels-out", "2"]
    assert recipes.main(["real", str(ms), *field, *model, "--out", str(c)]) == 0
    three = json.loads((c / "result.json").read_text())
    assert three["model"] != "MODEL_DATA" == one["model"]
    assert three["held_out"]["M"]["r"] != one["held_out"]["M"]["r"]
    fitted = line_fit.channel_selection(recipes.FIT, np.arange(96.0))
    assert not fitted[60:70].any() and not fitted[37:46].any() and fitted.sum() == 77
    # contsub's place taken by our own spline: the check itself passes at 1
    assert recipes.main(["contsub", str(a), str(a / "stamp-snel-line.fits")]) == 0
    assert json.loads((a / "contsub.json").read_text())["rms_ratio"] == 1


def test_rule():
    def real(**r):
        return {
            k: {"r": v, "r_per_source": [v + 0.001 * i for i in range(10)]}
            for k, v in r.items()
        }

    good = {n: {"all": 1.0, "near": 1.0} for n in recipes.RECIPES}
    ok = (True, True)

    def judge(kept=good, checks=ok, **r):
        return recipes.judge(real(M=3, **r), kept, checks)

    read = judge(MU=1.3, MUI=1.28, MF=1.27)
    assert read["verdict"] == "null: no difference between MF, MU, MUI"
    read = judge(MU=1.5, MUI=1.05, MF=1.2)
    assert read["verdict"] == "MUI is best, before MF" and read["at_the_noise"]["MUI"]
    eaten = {**good, "MUI": {"all": 1.0, "near": 0.9}}
    read = judge(eaten, MU=1.5, MUI=1.05, MF=1.2)
    assert read["verdict"] == "MF is best, before MU"
    # equal residuals do not hide that one of them eats the line
    read = judge(eaten, MU=1.3, MUI=1.28, MF=1.27)
    assert read["advised_against"] == ["MUI"]
    assert read["verdict"] == "null: no difference between MF, MU"
    only = {**eaten, "MU": {"all": 0.5, "near": 1.0}}
    assert judge(only, MU=1.3, MUI=1.2, MF=1.4)["verdict"].startswith("MF: the only")
    none = {**only, "MF": {"all": 0.0, "near": 0.0}}
    assert judge(none, MU=1, MUI=1, MF=1)["verdict"] == "no recipe keeps the line"
    assert judge(MU=3, MUI=2.99, MF=3.4)["verdict"].startswith("null: nothing gained")
    assert judge(MU=1.5, MUI=1.17, MF=1.2)["verdict"].startswith("not decided")
    read = judge(checks=(True, False), MU=1.5, MUI=1.05, MF=1.2)
    assert read["verdict"].startswith("void")
    assert math.isclose(read["r"]["MF"], 1.2)
