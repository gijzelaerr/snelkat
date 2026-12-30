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
from snel import core_ms, core_ms_write, line, line_fit, snelclean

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
    # CASA's uvcontsub leaves its result in DATA, and no CORRECTED_DATA
    t = core_ms_write.open_table(str(other), readonly=False)
    t.putcol("DATA", t.getcol("CORRECTED_DATA"))
    t.putcol("CORRECTED_DATA", np.full(t.getcol("DATA").shape, 7, np.complex64))
    t.close()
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
    assert not snelclean.main([*argv.split(), str(tmp_path / "m"), str(blind)])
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


def _real(step=0.001, **r):
    """report() with ten held-out channels, sources `step` apart around r."""
    return {
        k: {"each": (v + step * (np.arange(10) - 4.5)[:, None] * np.ones(10)).tolist()}
        for k, v in r.items()
    }


GOOD = {n: {"all": 1.0, "near": 1.0} for n in recipes.RECIPES}


def _judge(kept=GOOD, checks=(True, True), M=3, **r):
    return recipes.judge(_real(M=M, **r), kept, checks)


def test_rule():
    read = _judge(MU=1.3, MUI=1.28, MF=1.27)
    assert read["verdict"] == "null: no difference between MF, MU, MUI"
    read = _judge(MU=1.5, MUI=1.05, MF=1.2)
    assert read["verdict"] == "MUI is best, before MF" and read["at_the_noise"]["MUI"]
    eaten = {**GOOD, "MUI": {"all": 1.0, "near": 0.9}}
    read = _judge(eaten, MU=1.5, MUI=1.05, MF=1.2)
    assert read["verdict"] == "MF is best, before MU"
    # equal residuals do not hide that one of them eats the line
    read = _judge(eaten, MU=1.3, MUI=1.28, MF=1.27)
    assert read["advised_against"] == ["MUI"]
    assert read["verdict"] == "null: no difference between MF, MU"
    # the only step that keeps the line is still compared with taking no step
    only = {**eaten, "MU": {"all": 0.5, "near": 1.0}}
    assert _judge(only, MU=1.3, MUI=1.2, MF=1.4)["verdict"] == "MF is best, before M"
    assert _judge(only, MU=1, MUI=1, MF=2.97)["verdict"].startswith("null: nothing")
    assert _judge(MU=3, MUI=2.99, MF=3.4)["verdict"].startswith("null: nothing gained")
    read = _judge(checks=(True, False), MU=1.5, MUI=1.05, MF=1.2)
    assert read["verdict"].startswith("void")


def test_only_the_model_subtraction_keeps_the_line():
    eaten = {"all": 0.8, "near": 0.8}
    kept = {"M": GOOD["M"], "MU": eaten, "MUI": eaten, "MF": eaten}
    read = _judge(kept, MU=1.0, MUI=1.0, MF=1.0)
    assert read["verdict"] == "M: the only one that keeps the line"
    assert read["advised_against"] == ["MU", "MUI", "MF"]


def test_more_noise_everywhere_is_not_less_continuum():
    """MF leaves what M leaves near the sources and doubles the noise of the
    whole image: its own ratio falls from 3 to 1.8, and that is no gain."""
    rng = np.random.default_rng(6)
    plain = [rng.normal(size=(4000, 5)) for _ in range(20)]
    left = [2.83 * rng.normal(size=(4000, 5)) if k < 10 else 0 for k in range(20)]
    m = [a + b for a, b in zip(plain, left, strict=True)]
    more = [v + math.sqrt(3) * rng.normal(size=v.shape) for v in m]
    cubes = {"M": m, "MU": m, "MUI": m, "MF": more}
    held = np.ones(5, bool)
    read = recipes.report(recipes.residuals(cubes, 10), held, each=True)
    assert read["MF"]["empty_rms_over_m"] == pytest.approx(2, rel=0.03)
    assert read["MF"]["r"] > read["M"]["r"]
    assert recipes.judge(read, GOOD, (True, True))["verdict"].startswith("null: noth")


def test_the_choice_of_the_best_is_in_the_interval():
    """Three equally good recipes and noisy sources: the lowest of the three is
    lowest by chance, and its gap must not count as found."""
    rng, wins = np.random.default_rng(7), []
    for _ in range(40):
        each = {n: 1.5 + 0.3 * rng.normal(size=(10, 1)) + np.zeros((10, 10))
                for n in ("MU", "MUI", "MF")}  # fmt: skip
        read = {n: {"each": v.tolist()} for n, v in each.items()}
        read["M"] = {"each": np.full((10, 10), 3.0).tolist()}
        out = recipes.judge(read, GOOD, (True, True))
        wins.append("is best" in out["verdict"])
        assert out["gap_optimism"] >= 0
    assert sum(wins) <= 2
    # the gap of the pooled values decides, not that of each source's median
    read = _judge(MU=1.5, MUI=1.05, MF=1.2)
    assert read["gap"] == pytest.approx(0.15) and read["gap_interval"][0] > 0.14


@pytest.mark.parametrize("name", recipes.RECIPES)
def test_a_missing_figure_is_undecided_not_null(name):
    read = _real(M=3, MU=1.3, MUI=1.28, MF=1.27)
    read[name]["each"][3][4] = math.nan
    out = recipes.judge(read, GOOD, (True, True))
    assert out["verdict"].startswith("undecided") and len(out["missing"]) == 1
    kept = {**GOOD, name: {"all": 1.0, "near": math.nan}}
    out = _judge(kept, MU=1.3, MUI=1.28, MF=1.27)
    assert out["verdict"].startswith("undecided")
    assert recipes.within(math.nan) is None and recipes.within(1.02) is False
    assert _judge(checks=(None, True), MU=1.3, MUI=1.28, MF=1.27)["verdict"].startswith(
        "undecided"
    )


def test_blanked_pixels_do_not_vanish_from_the_rms():
    rng = np.random.default_rng(8)
    m = [rng.normal(size=(50, 4)) for _ in range(20)]
    holed = [v.copy() for v in m]
    holed[2][:20, 1] = np.nan
    ratio, _ = recipes.residuals({"M": m, "MU": holed}, 10)["MU"]
    assert np.isnan(ratio[2, 1]) and np.isfinite(ratio).sum() == 39
