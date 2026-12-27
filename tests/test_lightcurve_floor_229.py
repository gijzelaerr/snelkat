# SPDX-License-Identifier: MIT
"""The script of research/lightcurve-floor-229.md: both noise estimates give the
noise and not the sky, its images are `snel lightcurve`'s, the subtraction is
DD16's, and the rule reads as frozen."""

import importlib.util
import json
import math
from pathlib import Path

import numpy as np
import pytest
from snel import core_model, core_ms, core_ms_write
from snel import lightcurve as lc

ROOT = Path(__file__).resolve().parents[1]


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


floor = _load("floor_229", "research/results/lightcurve-floor-229/floor.py")
writer = pytest.mark.skipif(
    not core_ms_write.has_creator(), reason="extension built without the table writer"
)
FIELD, NTIME = 3, 6


@pytest.fixture(scope="module")
def ms(tmp_path_factory):
    out = tmp_path_factory.mktemp("floor229")
    sim = _load("ts_p1_sim_229", "examples/ts_p1_sim.py")
    argv = ["tsp1-noise", str(out), "--ntime", str(NTIME), "--nant", "20", "--nchan"]
    return Path(sim.main([*argv, "24"]))


@pytest.fixture(scope="module")
def small():
    """256 pixels are enough for a robust rms."""
    old, floor.SIZE = floor.SIZE, 256
    yield
    floor.SIZE = old


@writer
def test_noise_only_has_no_excess(ms, small, tmp_path):
    out = tmp_path / "out"
    argv = [
        "nash",
        str(ms),
        "--field",
        str(FIELD),
        "--column",
        "DATA",
        "--out",
        str(out),
    ]
    argv += ["--model-column", "MODEL_DATA", "--integrations", str(NTIME)]
    assert floor.main(argv) == 0
    arms = json.loads((out / "result.json").read_text())["arms"]
    for name in ("R0", "U5"):
        arm = arms[name]
        assert arm["noise_stokes_v_jy"] == pytest.approx(arm["sigma_jy"], rel=0.12)
        assert arm["noise_channels_jy"] == pytest.approx(arm["sigma_jy"], rel=0.12)
    assert arms["U15"]["sigma_jy"] > arms["R0"]["sigma_jy"]
    want = []
    lc.light_curves(
        ms, _centre(ms), field=FIELD, column="DATA",
        size=256, on_snapshot=lambda k, image, header: want.append(image),
    )  # fmt: skip
    np.testing.assert_allclose(np.load(out / "R0.npy"), np.array(want), rtol=0,
                               atol=1e-6 * np.abs(want).max())  # fmt: skip


def _centre(ms):
    _, _, (ra, dec) = core_model.band(ms, FIELD)
    return [("a", math.degrees(ra), math.degrees(dec))]


@writer
def test_a_sky_is_excess_and_not_noise(ms, small, tmp_path):
    """Sources left in the residual raise the scatter; neither noise follows."""
    _, sels, when = floor.integrations(ms, FIELD, NTIME)
    freq, _, _ = core_model.band(ms, FIELD)
    rng = np.random.default_rng(1)
    sky = rng.uniform(-2e-3, 2e-3, (30, 2))
    arms = {}
    for name, flux in (("empty", 0.0), ("sky", None)):
        arm = floor.Arm(name, tmp_path, len(sels))
        with core_ms.open_table(ms) as t:
            for k, sel in enumerate(sels):
                data = t.getcol_rows("DATA", sel) - t.getcol_rows("MODEL_DATA", sel)
                uvw = t.getcol_rows("UVW", sel)
                if flux is None:
                    flux_jy = 3 * arms["empty"]["sigma_jy"]
                    wave = sum(floor.point(uvw, freq, *p) for p in sky) * flux_jy
                    data[..., 0] += wave
                    data[..., 3] += wave
                flags = t.getcol_rows("FLAG", sel), t.getcol_rows("FLAG_ROW", sel)
                uvw, vis, w = floor.stokes(data, *flags, uvw)
                _, vis_v, w_v = floor.stokes(data, *flags, uvw, "V")
                arm.add(k, when[k], uvw, freq, vis, w, vis_v, w_v)
        arms[name] = arm.result()
    empty, full = arms["empty"], arms["sky"]
    assert full["sigma_jy"] > 1.3 * empty["sigma_jy"]
    assert full["noise_stokes_v_jy"] == pytest.approx(empty["noise_stokes_v_jy"])
    assert full["excess_jy"] > 0.8 * empty["sigma_jy"]
    assert full["neighbour_correlation"] == pytest.approx(
        empty["neighbour_correlation"], abs=0.1
    )
    assert full["sigma_without_the_mean_jy"] < 0.8 * full["sigma_jy"]


def test_channel_noise_cancels_a_smooth_sky_and_keeps_the_noise():
    rng = np.random.default_rng(2)
    noise = rng.normal(size=(4000, 65)) + 1j * rng.normal(size=(4000, 65))
    weight = np.ones(noise.shape, np.float32)
    weight[:, 7] = 0
    vis, use, factor = floor.channel_noise(noise.astype(np.complex64), weight)
    # noise of a weighted mean: sqrt(sum w^2 var) / sum w
    plain = 1 / math.sqrt(weight.sum())
    got = math.sqrt(np.var(vis[use > 0].real)) / math.sqrt(use.sum()) * factor
    assert got == pytest.approx(plain, rel=0.02)
    turn = np.exp(1j * np.arange(65) * 0.1)[None].repeat(5, axis=0)
    vis, use, _ = floor.channel_noise(turn.astype(np.complex64), np.ones((5, 65), "f4"))
    assert np.abs(vis[use > 0]).max() == pytest.approx(
        2 * (1 - math.cos(0.1)), rel=1e-3
    )


def test_uv_cut_works_per_channel():
    uvw = np.array([[floor.LIGHT / 1e9 * 500, 0.0, 9e9]])
    kept = floor.keep_long(uvw, [0.99e9, 1.0e9, 1.1e9], np.ones((1, 3), "f4"), 500.0)
    assert kept.tolist() == [[0, 1, 1]]


def test_subtraction_and_pulse():
    rng = np.random.default_rng(3)
    rows, nchan, nant, ndir = 40, 5, 6, 3

    def draw(*shape):
        return rng.normal(size=shape) + 1j * rng.normal(size=shape)

    a1 = rng.integers(0, nant - 1, rows)
    a2 = a1 + 1
    block = np.arange(rows) // 20
    models, gains = draw(rows, nchan, ndir, 4), draw(2, 1, nant, ndir, 2)
    data = np.zeros((rows, nchan, 4), complex)
    for r in range(rows):
        for d in range(ndir):
            for hand, corr in ((0, 0), (1, 3)):
                g = gains[block[r], 0]
                data[r, :, corr] += (
                    g[a1[r], d, hand]
                    * models[r, :, d, corr]
                    * np.conj(g[a2[r], d, hand])
                )
    left = floor.subtract(data, models, gains, block, a1, a2)
    assert np.abs(left).max() < 1e-4
    uvw = rng.uniform(-3000, 3000, (rows, 3))
    freq = np.linspace(1.0e9, 1.1e9, nchan)
    vis = floor.point(uvw, freq, 2e-3, -1e-3).astype(np.complex64)
    flux = lc.dft(uvw, freq, vis, np.ones(vis.shape, "f4"), np.array([[2e-3, -1e-3]]))
    assert flux[0][0] == pytest.approx(1.0, abs=1e-5)


@pytest.fixture(scope="module")
def field16(tmp_path_factory):
    """A small field in DD16's layout: four facets with their own gains, solved
    and stored as DD16 stores them."""
    dd16 = floor.load_dd16()
    dd4, rng = dd16.dd4, np.random.default_rng(4)
    nant, ntime, nchan = 14, 12, 6
    place = np.concatenate([rng.normal(0, 700, (nant, 2)), np.zeros((nant, 1))], axis=1)
    a1, a2 = np.triu_indices(nant, 1)
    uvw = []
    for k in range(ntime):
        c, s = math.cos(0.02 * k), math.sin(0.02 * k)
        turned = place @ np.array([[c, 0.5 * s, 0.8 * s], [-s, 0.5 * c, 0.8 * c], [0, 0.8, -0.5]])  # fmt: skip
        uvw.append(turned[a2] - turned[a1])
    n = len(a1)
    shape = (n * ntime, nchan, 4)
    c = {"TIME": np.repeat(np.arange(ntime) * 8.0, n), "UVW": np.concatenate(uvw),
         "ANTENNA1": np.tile(a1, ntime), "ANTENNA2": np.tile(a2, ntime),
         "FLAG": np.zeros(shape, bool), "FLAG_ROW": np.zeros(shape[0], bool),
         "WEIGHT_SPECTRUM": np.ones(shape, np.float32), "w_I": np.ones(shape[:2]),
         "ant_names": [f"m{i}" for i in range(nant)],
         "freq": 1.03e9 + 4e5 * np.arange(nchan)}  # fmt: skip
    c["WEIGHT_SPECTRUM"][..., 1:3] = 0
    c["DATA"] = np.zeros(shape, np.complex64)
    model, idx = np.zeros((dd4.NY, dd4.NX)), np.zeros((dd4.NY, dd4.NX), int)
    idx[:, 1440:] += 1
    idx[1440:] += 2
    for y, x, flux in ((1200, 1300, 1.0), (1300, 1700, 2.0), (1700, 1250, 1.5), (1650, 1690, 1.0)):  # fmt: skip
        model[y, x] = flux
    ctx = {"c": c, "ndir": 4, "idx": idx, "block": (c["TIME"] // 32).astype(int)}
    four = dd4.facet_models(ctx, model)
    true = 1 + 0.05 * (rng.normal(size=(3, 1, nant, 4, 2)) + 1j * rng.normal(size=(3, 1, nant, 4, 2)))  # fmt: skip
    data = -floor.subtract(np.zeros(shape), four, true, ctx["block"], c["ANTENNA1"], c["ANTENNA2"])  # fmt: skip
    noise = rng.normal(size=shape) + 1j * rng.normal(size=shape)
    c["DATA"] = (data + 0.05 * noise * [1, 0, 0, 1]).astype(np.complex64)
    field = object.__new__(floor.Field16)
    field.dd16, field.root = dd16, tmp_path_factory.mktemp("dd16")
    field.ctx, field.c, field.model = ctx, c, model
    field.models = {"DI": four.sum(axis=2, keepdims=True), "DD": four}
    for arm, folder in (("DI", "DI"), ("DD", "R")):
        gains = field.solved(arm, c["DATA"])
        use = ctx if arm == "DD" else dict(ctx, ndir=1, idx=np.zeros_like(idx))
        where = field.root / "points" / "M12" / folder
        where.mkdir(parents=True)
        np.savez(where / "gains.npz", clipped=gains)
        res = dd16.dd10.residual_image(use, field.models[arm], gains, c["w_I"])
        np.save(where / "residual.npy", res.astype(np.float32))
    return field


def test_dd_arms_end_to_end(field16, small, tmp_path, monkeypatch):
    monkeypatch.setattr(floor, "Field16", lambda root: field16)
    root = str(field16.root)
    assert floor.main(["dd", root, "--out", str(tmp_path / "dd")]) == 0
    arms = json.loads((tmp_path / "dd" / "result.json").read_text())["arms"]
    assert arms["DD"]["noise_from"] == "channels"
    assert arms["DD"]["sigma_jy"] < 0.6 * arms["DI"]["sigma_jy"]
    argv = ["dd", root, "--pulses", "--out", str(tmp_path / "pulses")]
    assert floor.main(argv) == 0
    got = json.loads((tmp_path / "pulses" / "result.json").read_text())["pulses"]
    # a pulse that a solve cannot see comes back whole; the solves take a little
    assert 0.5 < np.median(got["DI"]) <= 1.05 and 0.2 < np.median(got["DD"]) <= 1.05
    path = field16.root / "points" / "M12" / "R" / "residual.npy"
    np.save(path, np.load(path) * 1.001)
    assert floor.main(["dd", root, "--out", str(tmp_path / "bad")]) == 2


def test_pulses_sit_where_the_models_put_them(field16):
    """`point` has the sign and the axes of DD16's predictions."""
    dd4 = field16.dd16.dd4
    model = np.zeros((dd4.NY, dd4.NX))
    model[1300, 1700] = 1.0
    predicted = dd4.facet_models(field16.ctx, model).sum(axis=2)[..., 0]
    place = -(1700 - dd4.NX / 2) * dd4.DELTA, (1300 - dd4.NY / 2) * dd4.DELTA
    mine = floor.point(field16.c["UVW"], field16.c["freq"], *place)
    assert np.abs(predicted - mine).max() < 1e-4


def test_pulse_places_are_empty():
    model = np.zeros((2880, 2880))
    model[1440, 1440] = 1
    delta = 3 * lc.ARCSEC
    layout = floor.pulse_layout(model, delta, 450)
    assert len({k for k, _, _ in layout}) == floor.PULSES
    for _, el, em in layout:
        assert max(abs(el), abs(em)) > floor.PULSE_CLEAR_PX * delta
        assert math.hypot(el, em) < math.radians(0.31)


def _arm(sigma, noise, v=True):
    return {"sigma_jy": sigma, "noise_jy": noise, "noise_channels_jy": noise,
            "noise_stokes_v_jy": noise if v else None,
            "excess_jy": math.sqrt(sigma**2 - noise**2)}  # fmt: skip


def test_rule():
    ok = {"passes": True}
    arms = {"R0": _arm(5, 3), "U5": _arm(5, 3), "U15": _arm(5, 3.1)}
    assert floor.judge(arms)["verdict"] == "null: cause unknown"
    arms["U5"] = _arm(3.6, 3.1)  # excess 1.83 of 4
    read = floor.judge(arms)
    assert (
        read["verdict"] == "U5 accounts for the floor" and read["arms"]["U5"]["advise"]
    )
    arms["U5"] = _arm(4.8, 4.0)  # excess 0.66, but the cut costs its gain in noise
    assert not floor.judge(arms)["arms"]["U5"]["advise"]
    arms["U5"] = _arm(5, 3)
    arms.update(DI=_arm(5, 3, False), DD=_arm(4, 3, False))
    assert floor.judge(arms)["verdict"] == "void"
    read = floor.judge(arms, {"dd_over_di": 0.9}, ok)
    assert read["verdict"] == "DD contributes" and not read["arms"]["DD"]["advise"]
    assert floor.judge(arms, {"dd_over_di": 1.0}, ok)["arms"]["DD"]["advise"]
    arms["R0"] = _arm(3.2, 3)
    assert floor.judge(arms, None, ok)["verdict"] == "the floor is mostly noise"
    arms["R0"]["noise_channels_jy"] = 2.0
    assert floor.judge(arms, None, ok)["verdict"] == "void"
