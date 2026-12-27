# SPDX-License-Identifier: MIT
"""Issue #97 (research/polcal-strategies-97.md): CASA's polcal strategies for
a calibrator of unknown polarisation. `Xfparang+QU` fits the cross-hand
phase per channel and the calibrator's Q, U from parallactic coverage;
`Dflls` is snelkat's Df solve written as `DfLLS Jones`, applied by its full
inverse, with no reference antenna on a polarised calibrator. The parity
with CASA 6.7.6 is the note's oracle run (research/results/polcal-97/), not
a unit test."""

import copy
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import yaml
from snel import (
    cal_amplitude,
    cal_apply,
    cal_chain,
    cal_chunks,
    cal_fluxscale,
    cal_gain,
    cal_pol,
    caracal_config,
    core_chunks,
    core_cli,
    core_config,
    core_ms,
    core_ms_write,
    core_pipeline,
    core_writeback,
)
from snel.formats import caltable

pytest.importorskip("snel._core")


def _loaded(data, model, a1, a2, time, angle, nant, nchan):
    nrow = data.shape[0]
    return cal_pol.Loaded(
        ms=Path("unit.ms"),
        field_id=0,
        rows=np.arange(nrow),
        cols={
            "ANTENNA1": a1,
            "ANTENNA2": a2,
            "TIME": time,
            "SCAN_NUMBER": np.ones(nrow, int),
        },
        data=np.ascontiguousarray(data, np.complex64),
        model=np.ascontiguousarray(model, np.complex64),
        weights=np.ones(data.shape, np.float32),
        flag=np.zeros(data.shape, bool),
        flag_row=np.zeros(nrow, bool),
        freq=1.0e9 + 1.0e6 * np.arange(nchan),
        nant=nant,
        names=[f"m{a:03d}" for a in range(nant)],
        positions=np.arange(3 * nant, dtype=float).reshape(nant, 3),
        time_bin=np.zeros(nrow, np.int64),
        keys=[(0, 0)],
        angles=(angle, angle),
    )


def _array(nant=8, ntime=12):
    a1, a2 = np.triu_indices(nant, 1)
    nbl = len(a1)
    t = np.repeat(np.arange(ntime), nbl)
    pa = np.linspace(-1.2, 1.2, ntime)[t]
    return np.tile(a1, ntime), np.tile(a2, ntime), t, pa


def test_xfparang_qu_recovers_the_phase_and_q_u():
    rng = np.random.default_rng(97)
    nant, nchan = 8, 16
    a1, a2, t, pa = _array(nant)
    nrow = len(a1)
    i_jy, q, u = 10.0, 0.04, 0.09
    x = 0.3 + 0.5 * np.arange(nchan) / nchan
    offset = 0.002 * np.cos(np.arange(nchan))  # leakage's offset per channel
    s2, c2 = np.sin(2 * pa)[:, None], np.cos(2 * pa)[:, None]
    cross = i_jy * (-q * s2 + u * c2 + offset[None]) * np.exp(1j * x)[None]
    noise = 0.01 * (rng.standard_normal((nrow, nchan, 4))
                    + 1j * rng.standard_normal((nrow, nchan, 4)))  # fmt: skip
    data = np.zeros((nrow, nchan, 4), complex) + noise
    data[..., 0] += i_jy
    data[..., 3] += i_jy
    data[..., 1] += cross
    data[..., 2] += np.conj(cross)
    model = np.zeros_like(data)
    model[..., 0] = model[..., 3] = i_jy
    ld = _loaded(data, model, a1, a2, 8.0 * t, pa, nant, nchan)
    sol = cal_pol.xfparang_qu_solve(ld)
    assert sol.ok.all()
    assert np.abs(np.angle(sol.x[0] * np.exp(-1j * x))).max() < 0.01
    assert abs(sol.q[0] - q) < 1e-3 and abs(sol.u[0] - u) < 1e-3


def test_xfparang_qu_needs_three_times():
    nant, nchan = 6, 4
    a1, a2, t, pa = _array(nant, ntime=2)
    data = np.ones((len(a1), nchan, 4), complex)
    ld = _loaded(data, data.copy(), a1, a2, 8.0 * t, pa, nant, nchan)
    assert not cal_pol.xfparang_qu_solve(ld).ok.any()


def _jones(d):
    one = np.ones(d.shape[:-1], complex)
    return np.stack([one, d[..., 0], d[..., 1], one], -1).reshape(d.shape[:-1] + (2, 2))


def _polarised(nant=8, nchan=3, seed=7):
    """Noiseless data of a polarised point source with leakages on every
    antenna, the refant's too, over a turn of the parallactic angle."""
    rng = np.random.default_rng(seed)
    a1, a2, t, pa = _array(nant)
    nrow = len(a1)
    i_jy, q, u = 1.0, 0.05, 0.08
    m = np.array([i_jy + q, u, u, i_jy - q], complex)
    model = cal_pol.rotate(np.broadcast_to(m, (nrow, nchan, 4)).copy(), pa, pa)
    d = 0.02 * (rng.standard_normal((nant, nchan, 2))
                + 1j * rng.standard_normal((nant, nchan, 2)))  # fmt: skip
    mm = model.reshape(nrow, nchan, 2, 2)
    jp, jq = _jones(d[a1]), _jones(d[a2])
    data = (jp @ mm @ np.conj(np.swapaxes(jq, -1, -2))).reshape(nrow, nchan, 4)
    return _loaded(data, model, a1, a2, 8.0 * t, pa, nant, nchan), d


def test_dflls_without_a_refant_solves_the_absolute_leakages():
    ld, d = _polarised()
    sol = cal_pol.df_solve(ld, refant=None, minsnr=0.0, minblperant=1)
    got = sol.d[0]  # (chan, ant, 2)
    assert np.abs(got - np.transpose(d, (1, 0, 2))).max() < 2e-3
    assert (sol.refant_used == -1).all()
    # With the refant, CASA's subtractive reference: d_x of antenna 0 is 0.
    ref = cal_pol.df_solve(ld, refant=0, minsnr=0.0, minblperant=1).d[0]
    assert np.abs(ref[:, 0, 0]).max() == 0
    shift = got[:, :1, 0]
    assert np.abs(ref[..., 0] - (got[..., 0] - shift)).max() < 1e-9
    assert np.abs(ref[..., 1] - (got[..., 1] + np.conj(shift))).max() < 1e-9


def test_no_refant_on_an_unpolarised_calibrator_is_refused():
    ld, _ = _polarised()
    ld.model = np.zeros_like(ld.model)
    ld.model[..., 0] = ld.model[..., 3] = 1.0
    with pytest.raises(ValueError, match="need a refant"):
        cal_pol.df_solve(ld, refant=None)
    with pytest.raises(ValueError, match="poltype"):
        cal_pol.df("unit.ms", field_id=0, poltype="Dfx")
    with pytest.raises(ValueError, match="only poltype Dflls"):
        cal_pol.df("unit.ms", field_id=0, refant=None)


def _dflls_table(tmp_path, nant, nchan, d, flags=None):
    from test_w2_commands import make_ms

    if not core_ms_write.has_creator():
        pytest.skip("extension built without the table writer")
    ms = make_ms(tmp_path / "x.ms")
    sub = caltable.subtables_from_ms(ms, single_channel=False)
    values = np.transpose(d, (0, 1, 2))[None]  # (time, ant, chan, 2)
    table = caltable.from_gains(
        "DfLLS", [100.0], list(range(nant)), values,
        None if flags is None else flags[None], subtables=sub,
    )  # fmt: skip
    return table, sub["SPECTRAL_WINDOW"]["CHAN_FREQ"][0][:nchan]


def test_dflls_applies_by_its_full_inverse_in_both_kernels(tmp_path):
    from test_w2_commands import NANT, NCHAN

    rng = np.random.default_rng(3)
    nant, nchan = NANT, NCHAN
    d = 0.03 * (rng.standard_normal((nant, nchan, 2))
                + 1j * rng.standard_normal((nant, nchan, 2)))  # fmt: skip
    flags = np.zeros(d.shape, bool)
    flags[2, :, 1] = True  # antenna 2's d_y bad in every channel
    table, freq = _dflls_table(tmp_path, nant, nchan, d, flags)
    assert table.vis_cal == "DfLLS Jones" and table.term == "D"
    a1, a2 = np.triu_indices(nant, 1)
    nrow = len(a1)
    data = (rng.standard_normal((nrow, nchan, 4))
            + 1j * rng.standard_normal((nrow, nchan, 4))).astype(np.complex64)  # fmt: skip
    flag = np.zeros(data.shape, bool)
    flag[0, 0, 1] = True  # one flagged correlation flags the cell's four
    time = np.full(nrow, 100.0)
    rust, rf = cal_apply.apply(
        data, flag, time, a1, a2, freq, [table], interp="nearest"
    )
    py, pf = caltable.correct(data, flag, time, a1, a2, freq, [table],
                              time_interp="nearest")  # fmt: skip
    assert np.array_equal(rf, pf)
    assert rf[0, 0].all() and not rf[0, 1].any()
    bad = (a1 == 2) | (a2 == 2)
    assert rf[bad].all() and not rf[~bad][1:].any()
    live = ~rf
    assert np.abs(rust - py)[live].max() < 1e-5
    v = data.astype(complex).reshape(nrow, nchan, 2, 2)
    ip, iq = np.linalg.inv(_jones(d[a1])), np.linalg.inv(_jones(d[a2]))
    want = (ip @ v @ np.conj(np.swapaxes(iq, -1, -2))).reshape(nrow, nchan, 4)
    assert np.abs(rust - want)[live].max() < 1e-5
    back, _ = cal_apply.apply(rust, flag, time, a1, a2, freq, [table],
                              interp="nearest", direction="corrupt")  # fmt: skip
    assert np.abs(back - data)[live].max() < 1e-5


def test_xfparang_table_keeps_q_u(tmp_path):
    from test_w2_commands import NANT, NCHAN

    table, _ = _dflls_table(tmp_path, NANT, NCHAN, np.zeros((NANT, NCHAN, 2)))
    x = caltable.from_gains(
        "Xfparang", [100.0], list(range(NANT)),
        np.full((1, NANT, NCHAN, 1), np.exp(0.4j)), subtables=table.subtables,
    )  # fmt: skip
    x.keywords["QU"] = {"QU": np.array([[0.04], [0.09]])}
    caltable.write(x, tmp_path / "x.Xfparang")
    back = caltable.read(tmp_path / "x.Xfparang")
    assert back.kind == "Xfparang" and back.term == "X"
    assert np.allclose(np.asarray(back.keywords["QU"]["QU"]).reshape(-1), [0.04, 0.09])
    assert cal_apply.KINDS["Xfparang"] == cal_apply.KINDS["Xf"]


STRATEGY = {
    "version": 1,
    "fields": {"fcal": ["CAL"], "xcal": ["TGT"]},
    "calibrate": {
        "refant": "m000",
        "model": {"source": "unity"},
        "primary": {"terms": [{"type": "K"}, {"type": "G", "preapply": ["K"]}]},
        "polcal": {
            "model": {"source": "column"},
            "terms": [
                {"type": "Gpol", "calmode": "ap", "smodel": [1, 0, 0, 0],
                 "solint": "60s", "preapply": ["K", "G"]},
                {"type": "KCROSS", "name": "Kc", "scan": 1, "parang": False,
                 "smodel": [1, 0, 1, 0], "preapply": ["K", "G", "Gpol"]},
                {"type": "Xf", "name": "Xfp", "poltype": "Xfparang+QU",
                 "smodel": [1, 0, 0, 0],
                 "combine": "scan", "preapply": ["K", "G", "Gpol", "Kc"]},
                {"type": "Df", "name": "Dl", "poltype": "Dflls", "reference": "none",
                 "qu_from": "Xfp", "combine": "scan",
                 "preapply": ["K", "G", "Gpol", "Kc", "Xfp"]},
            ],
        },
    },
}  # fmt: skip


def _problems(raw):
    config, errors = core_config.resolve(raw)
    assert errors == [], errors
    return {r.path for r in core_config.refusals(config, ("calibrate",))}


def test_the_strategy_configures_and_its_errors_name_the_key(tmp_path):
    from test_c6w_polwire import _with_feed
    from test_w2_commands import make_ms

    if not core_ms_write.has_creator():
        pytest.skip("extension built without the table writer")
    assert _problems(STRATEGY) == set()
    config = core_config.validate(STRATEGY, ["calibrate"])
    ms = _with_feed(make_ms(tmp_path / "x.ms"))
    info = core_pipeline.inspect_ms(ms)
    terms = core_pipeline.chain_terms(config, info, tmp_path / "c.yaml")
    pol = {t["name"]: t for t in terms if t.get("type") in ("Xf", "Df")}
    assert pol["Xfp"]["poltype"] == "Xfparang+QU"
    assert pol["Dl"]["poltype"] == "Dflls" and pol["Dl"]["reference"] == "none"
    assert pol["Dl"]["model"] == "qu" and pol["Dl"]["qu_from"] == "Xfp"
    assert pol["Dl"]["fields"] == [1]  # on the polarised calibrator
    gpol = next(t for t in terms if t.get("type") == "Gpol")
    assert gpol["calmode"] == "ap" and gpol["model"] == "point"
    assert gpol["smodel"] == [1.0, 0.0, 0.0, 0.0]
    raw = copy.deepcopy(STRATEGY)
    terms = raw["calibrate"]["polcal"]["terms"]
    terms[2]["poltype"] = "Dflls"
    terms[3]["poltype"] = "Xfparang+QU"
    got = _problems(raw)
    assert {"calibrate.polcal.terms[2].poltype",
            "calibrate.polcal.terms[3].poltype",
            "calibrate.polcal.terms[3].reference"} <= got  # fmt: skip


def test_qu_from_must_name_an_xfparang_term(tmp_path):
    from test_c6w_polwire import _with_feed
    from test_w2_commands import make_ms

    if not core_ms_write.has_creator():
        pytest.skip("extension built without the table writer")
    raw = copy.deepcopy(STRATEGY)
    raw["calibrate"]["polcal"]["terms"][3]["qu_from"] = "Kc"
    config = core_config.validate(raw, ["calibrate"])
    ms = _with_feed(make_ms(tmp_path / "x.ms"))
    info = core_pipeline.inspect_ms(ms)
    with pytest.raises(core_pipeline.Refused, match="qu_from"):
        core_pipeline.chain_terms(config, info, tmp_path / "c.yaml")


def test_xf_branch_reaches_the_solve(tmp_path):
    """Issue #527's `branch` key is passed on to the Xf solve's spec."""
    from test_c6w_polwire import _with_feed
    from test_w2_commands import make_ms

    if not core_ms_write.has_creator():
        pytest.skip("extension built without the table writer")
    raw = copy.deepcopy(STRATEGY)
    terms = raw["calibrate"]["polcal"]["terms"]
    del terms[2]["poltype"], terms[2]["smodel"]
    terms[2]["branch"] = "continuous"
    del terms[3]
    config = core_config.validate(raw, ["calibrate"])
    ms = _with_feed(make_ms(tmp_path / "x.ms"))
    info = core_pipeline.inspect_ms(ms)
    specs = core_pipeline.chain_terms(config, info, tmp_path / "c.yaml")
    xf = next(t for t in specs if t.get("name") == "Xfp")
    assert xf["branch"] == "continuous" and "poltype" not in xf


def test_polfromgain_fit_recovers_q_u_from_the_gain_ratio():
    # CASA's model: |gx/gy|^2 = r2 (1 + 2 q cos 2a + 2 u sin 2a), linear in
    # the parameters, so the fit returns them exactly.
    angle = np.linspace(-0.8, 0.6, 20)
    q, u, r2 = 0.04, -0.07, 1.21
    ratio2 = r2 * (1 + 2 * q * np.cos(2 * angle) + 2 * u * np.sin(2 * angle))
    gy = np.full(20, 0.9 + 0.1j)
    gx = gy * np.sqrt(ratio2)
    flag = np.zeros(20, bool)
    flag[3] = True
    gx[3] = 50.0  # a flagged sample does not enter the fit
    fit = cal_pol.polfromgain_fit(gx, gy, flag, angle, np.radians(30))
    assert fit.ok and fit.nsamp == 19
    assert fit.q == pytest.approx(q, abs=1e-12)
    assert fit.u == pytest.approx(u, abs=1e-12)
    assert fit.r2 == pytest.approx(r2, rel=1e-12)


def test_polfromgain_fit_leaves_out_what_casa_leaves_out():
    g = np.ones(10, complex)
    angle = np.linspace(0.0, 1.0, 10)
    few = np.ones(10, bool)
    few[:2] = False
    assert (
        cal_pol.polfromgain_fit(g, g, few, angle, 0.1).reason == "fewer than 3 samples"
    )
    narrow = cal_pol.polfromgain_fit(g, g, np.zeros(10, bool), angle, np.radians(60))
    assert not narrow.ok and narrow.reason == "parallactic coverage"


def test_polfromgain_angle_is_lifted_above_the_cycle():
    # An antenna at latitude -30 deg and a source at dec +30 deg: latitude
    # below declination, so negative angles are lifted by 2 pi (CASA).
    lat, lon = np.radians(-30.7), np.radians(21.4)
    r = 6378137.0
    xyz = (
        r * np.cos(lat) * np.cos(lon),
        r * np.cos(lat) * np.sin(lon),
        r * np.sin(lat),
    )
    t0 = 60540.8 * 86400.0
    pa = cal_pol.polfromgain_angle(t0 + np.arange(0, 6 * 3600, 600.0), 3.54, 0.53, xyz)
    assert np.all(pa >= 0.0)
    assert np.all(np.abs(np.diff(pa)) < 0.5)  # continuous through +-180


# -- the strategies as whole chains (research/polcal-chain-97.md) ---------------


def test_the_strategies_tables_take_their_types_place_in_the_order():
    rank = cal_gain.type_rank
    assert rank("Xfparang") == rank("Xf") and rank("DfLLS") == rank("Df")
    for kind in cal_gain.TYPE_ORDER:
        assert rank(kind) == cal_gain.TYPE_ORDER.index(kind)
    # Every kind that an apply takes can also be pre-applied by a solve.
    for kind in ("K", "B", "G", "Kcross", "Xf", "Df", "Xfparang", "DfLLS"):
        assert kind in cal_apply.KINDS and rank(kind) >= 0


def _check(ld):
    return cal_pol._check_flux_scale(cal_pol._flux_sums(ld), "x")


def test_a_flux_scale_off_the_models_is_refused():
    ld, _ = _polarised()
    got = _check(ld)
    assert abs(got["flux_ratio"] - 1) < 0.01
    clean = ld.data.copy()
    for factor, refused in ((1.04, False), (0.96, False), (1.07, True), (18.0, True)):
        ld.data[:] = factor * clean
        if refused:
            with pytest.raises(cal_gain.FluxScaleMismatch, match="calmode: ap"):
                _check(ld)
        else:
            _check(ld)
    # a flagged channel does not count
    ld.data[:] = clean
    ld.data[:, 0] *= 50
    ld.flag[:, 0] = True
    assert _check(ld)["flux_ratio"] == pytest.approx(got["flux_ratio"], abs=0.01)


def test_a_flagged_nan_does_not_hide_a_wrong_flux_scale():
    ld, _ = _polarised()
    ld.data[:] *= 1.5
    ld.model[0] = np.nan
    ld.flag_row[0] = True
    ld.model[1, :, 0] = np.nan
    ld.flag[1, :, 0] = True
    ld.data[2] = np.nan  # not flagged: the solve leaves it out as well
    with pytest.raises(cal_gain.FluxScaleMismatch, match="are 1.5"):
        _check(ld)


@pytest.mark.parametrize("why", ["weight", "flag", "model"])
def test_a_flux_scale_that_cannot_be_checked_is_refused(why):
    ld, _ = _polarised()
    for hand in (0, 3):
        if why == "weight":
            ld.weights[..., hand] = 0
        elif why == "flag":
            ld.flag[..., hand] = True
        else:
            ld.model[..., hand] = 0
    if why == "weight":  # the solve's own gauge test refuses the other two
        assert not cal_pol.df_solve(ld, refant=None, minblperant=1).flags.all()
    with pytest.raises(cal_gain.FluxScaleMismatch, match="cannot be checked"):
        _check(ld)
    # nothing to solve from: the solve reports that itself
    ld.flag[..., 1:3] = True
    assert _check(ld) == {}


def test_channels_without_weight_in_xx_and_yy_are_counted():
    """A Df of the same data gives leakages in such a channel (`df` flags
    them), wrong by the flux scale of its XY and YX."""
    ld, d = _polarised()
    ld.data[:, 1] *= 1.5
    ld.weights[:, 1, 0] = ld.weights[:, 1, 3] = 0
    got = _check(ld)
    assert got["flux_ratio"] == pytest.approx(1, abs=0.02)
    assert got["flux_unchecked_channels"] == 1
    assert (cal_pol._unchecked(cal_pol._flux_sums(ld)) == [[False, True, False]]).all()
    sol = cal_pol.df_solve(ld, refant=None, minblperant=1)
    assert not sol.flags[0, 1].all()
    assert np.median(np.abs(sol.d[0, 1] - d[:, 1])) > 5e-3
    # Xfparang+QU leaves the channel out itself
    ok = cal_pol.xfparang_qu_solve(ld).ok
    assert (ok == [[True, False, True]]).all()


def test_each_interval_is_checked_on_its_own():
    """0.9 and 1.3 times the flux, weighted 3 to 1, average to 1."""
    ld, _ = _polarised()
    ld.keys = [(0, 0), (1, 0)]
    first = np.asarray(ld.cols["TIME"]) < 8.0 * 9  # 9 of the 12 times
    ld.time_bin[:] = np.where(first, 0, 1)
    ld.data[first] *= 0.9
    ld.data[~first] *= 1.3
    whole = cal_pol._flux_sums(ld).sum(1, keepdims=True)
    assert cal_pol._check_flux_scale(whole, "x")["flux_ratio"] == pytest.approx(
        1, abs=0.03
    )
    with pytest.raises(
        cal_gain.FluxScaleMismatch, match=r"interval 1 of 2: .* 0\.[89]"
    ):
        _check(ld)
    ld.data[first] /= 0.9
    with pytest.raises(cal_gain.FluxScaleMismatch, match="interval 2 of 2: .* 1.3"):
        _check(ld)


@pytest.mark.parametrize("change, path", [
    ({"smodel": [1, 0, 0]}, "smodel"),
    ({"smodel": [0, 0, 0, 0]}, "smodel"),
    ({"calmode": "ap", "solnorm": True}, "solnorm"),
    ({"solnorm": True}, "solnorm"),
])  # fmt: skip
def test_gpol_errors_name_the_key(change, path):
    raw = copy.deepcopy(STRATEGY)
    raw["calibrate"]["polcal"]["terms"][0].update(change)
    assert f"calibrate.polcal.terms[0].{path}" in _problems(raw)


def test_a_plain_xf_takes_no_smodel_and_qu_from_excludes_it():
    raw = copy.deepcopy(STRATEGY)
    terms = raw["calibrate"]["polcal"]["terms"]
    del terms[2]["poltype"]
    assert "calibrate.polcal.terms[2].smodel" in _problems(raw)
    raw = copy.deepcopy(STRATEGY)
    terms = raw["calibrate"]["polcal"]["terms"]
    terms.append({"type": "Gpol", "name": "G2", "calmode": "ap", "qu_from": "Xfp",
                  "smodel": [1, 0, 0, 0], "preapply": ["K"]})  # fmt: skip
    assert "calibrate.polcal.terms[4].smodel" in _problems(raw)


def test_a_configuration_without_the_new_options_hashes_as_before():
    raw = copy.deepcopy(STRATEGY)
    raw["calibrate"]["polcal"] = {
        "model": {"source": "nrao", "name": "3C286"},
        "terms": [
            {"type": "Gpol", "preapply": ["K"]},
            {"type": "KCROSS", "name": "kc", "preapply": ["K"]},
            {"type": "Xf", "name": "xf", "preapply": ["K"]},
            {"type": "Df", "name": "df", "preapply": ["K"]},
        ],
    }
    config, errors = core_config.resolve(raw)
    assert errors == []
    for term in config["calibrate"]["polcal"]["terms"]:
        assert "smodel" not in term and "poltype" not in term
    # main at 1887024e
    assert core_config.stage_hash(config, "calibrate") == (
        "5153e1c2691edba1ce64162e62e7f762ff6acf5e0ccdd82d5efd863af0d977bc"
    )


def test_scan_from_must_name_an_ap_gpol_per_scan(tmp_path):
    raw = copy.deepcopy(STRATEGY)
    terms = raw["calibrate"]["polcal"]["terms"]
    terms[1]["scan_from"] = "Gpol"
    assert "calibrate.polcal.terms[1].scan_from" in _problems(raw)  # and scan
    del terms[1]["scan"]
    assert "calibrate.polcal.terms[1].scan_from" not in _problems(raw)


def test_the_scan_with_the_most_equal_amplitudes_is_chosen(tmp_path):
    amp = {3: (1.2, 1.0), 5: (1.01, 1.0), 7: (0.9, 1.0), 9: (1.01, 1.0)}
    rows = [(scan, xy) for scan, xy in amp.items() for _ in range(4)]

    table = SimpleNamespace(
        params=np.array([[xy] for _, xy in rows], np.complex64),
        flags=np.zeros((16, 1, 2), bool),
        main={"FIELD_ID": np.ones(16, int), "SCAN_NUMBER": [s for s, _ in rows]},
    )
    best, spread = cal_pol.equal_xy_scan(table, 1)
    assert best == 5 and list(spread) == [3, 5, 7, 9]
    assert spread[3] == pytest.approx(0.2, abs=1e-6)
    table.params[4] = 40  # one bad antenna in scan 5, flagged
    table.flags[4] = True
    assert cal_pol.equal_xy_scan(table, 1)[0] == 5
    table.flags[4:8] = True
    assert cal_pol.equal_xy_scan(table, 1)[0] == 9
    with pytest.raises(cal_gain.NoSolutions, match="field 2"):
        cal_pol.equal_xy_scan(table, 2)


@pytest.fixture(scope="module")
def track(tmp_path_factory):
    """A short noiseless track of a flux calibrator and a polarised one, with
    its model column, and the polarised one's Q and U over I."""
    if not core_ms_write.has_creator():
        pytest.skip("extension built without the table writer")
    from snel import simtruth

    out = tmp_path_factory.mktemp("poldx")
    # its own process: the generator forks, which hangs after the extension
    # has used its threads here (issue #660)
    subprocess.run(
        [sys.executable, "-m", "snel.simtruth_ms", "generate", "poldx", str(out),
         "--workers", "1", "--max-per-scan", "2", "--noiseless", "--name", "poldx"],
        check=True, capture_output=True,
    )  # fmt: skip
    ms = out / "poldx.ms"
    shutil.copytree(ms, out / "no-model.ms")
    stokes = simtruth.calibrator_stokes(simtruth.design("poldx"))
    with core_ms.open_table(ms) as t:
        s = stokes[np.asarray(t.getcol("FIELD_ID"))]
    i, q, u, v = np.moveaxis(s, -1, 0)
    model = np.stack([i + q, u + 1j * v, u - 1j * v, i - q], -1).astype(np.complex64)
    with core_writeback.WriteBack(ms, stage="test") as w:
        w.ensure_column("MODEL_DATA")
        w.write("MODEL_DATA", 0, model)
    return ms, (stokes[1, :, 1:3] / stokes[1, :, :1]).mean(0)


def _recipe(calmode):
    kb = ["K", "B"]
    gpol = {"type": "Gpol", "solint": "inf", "refantmode": "strict"}
    if calmode:
        gpol["calmode"] = calmode
    return {
        "version": 1,
        "fields": {"fcal": [0], "xcal": [1], "gcal": [2], "target": [3]},
        "calibrate": {
            "model": {"source": "column"},
            "refant": "m000",
            "primary": {"terms": [
                {"type": "K", "combine": "scan"},
                {"type": "G", "solint": "int", "preapply": ["K"]},
                {"type": "B", "combine": "scan", "preapply": ["K", "G"]},
            ]},
            "polcal": {"model": {"source": "column"}, "terms": [
                {**gpol, "name": "G1", "parang": False, "smodel": [1, 0, 0, 0],
                 "preapply": kb},
                {"type": "KCROSS", "name": "Kc", "parang": False,
                 "scan_from": "G1", "refantmode": "strict", "smodel": [1, 0, 1, 0],
                 "preapply": [*kb, "G1"]},
                {"type": "Xf", "name": "Xfp", "poltype": "Xfparang+QU",
                 "combine": "scan", "smodel": [1, 0, 0, 0],
                 "preapply": [*kb, "G1", "Kc"]},
                {**gpol, "name": "G2", "qu_from": "Xfp", "preapply": kb},
                {"type": "Df", "name": "Dl", "poltype": "Dflls",
                 "reference": "none", "qu_from": "Xfp", "combine": "scan",
                 "preapply": [*kb, "G2", "Kc", "Xfp"]},
            ]},
        },
    }  # fmt: skip


def _calibrate(ms, raw, tmp_path):
    path = tmp_path / "c.yaml"
    path.write_text(yaml.safe_dump(raw))
    return core_cli.main(
        ["calibrate", str(path), str(ms), "--run-dir", str(tmp_path / "run")]
    )


def test_the_documented_recipe_runs_and_finds_q_and_u(track, tmp_path):
    ms, q_u = track
    assert _calibrate(ms, _recipe("ap"), tmp_path) == 0
    summary = (tmp_path / "run/calibrate/summary.json").read_text()
    ratios = [float(v) for v in re.findall(r'"flux_ratio": ([-\d.e]+)', summary)]
    tables = {p.name: p for p in (tmp_path / "run").rglob("*") if p.is_dir()}
    x = next(p for n, p in tables.items() if "Xfp" in n)
    assert np.abs(np.ravel(caltable.read(x).keywords["QU"]["QU"]) - q_u).max() < 1e-3
    assert any("Dl" in n for n in tables)
    assert len(ratios) == 2 and np.abs(np.array(ratios) - 1).max() < 0.05
    # Read in chunks, Dflls sees the same flux scale and refuses the same.
    found = {n: caltable.read(tables[n]) for n in ("K", "B", "G2", "Kc", "Xfp")}
    with core_ms.open_table(ms) as t:
        nrow = int((np.asarray(t.getcol("FIELD_ID")) == 1).sum())
        nchan = t.getcol("DATA", 0, 1).shape[1]
    budget = core_chunks.ChainBudget(
        chunk_bytes=core_chunks.CHAIN_ROW_BYTES * nrow
        + nrow * nchan // 4 * core_chunks.CELL_BYTES["chain"]
    )
    q, u = np.ravel(found["Xfp"].keywords["QU"]["QU"])
    options = {"field_id": 1, "refant": None, "poltype": "Dflls", "combine": "scan",
               "gaintable": list(found.values())}  # fmt: skip
    one, two = (
        cal_pol.df(
            ms,
            model=cal_fluxscale.smodel_view(nrow, nchan, (1, q, u, 0)),
            budget=b,
            **options,
        )[1].settings
        for b in (None, budget)
    )
    assert two["flux_ratio"] == pytest.approx(one["flux_ratio"], rel=1e-6)
    assert two["flux_ratio_range"] == pytest.approx(one["flux_ratio_range"], rel=1e-6)
    with pytest.raises(cal_gain.FluxScaleMismatch):
        cal_pol.df(
            ms,
            model=cal_fluxscale.smodel_view(nrow, nchan, (2, q, u, 0)),
            budget=budget,
            **options,
        )


def test_channels_whose_flux_scale_cannot_be_checked_get_no_solution(track, tmp_path):
    """XX and YY of two channels are lost: the ratio shows nothing about the
    flux scale of their XY and YX."""
    ms = tmp_path / "part.ms"
    shutil.copytree(track[0], ms)
    with core_ms.open_table(ms) as t:
        xcal = np.asarray(t.getcol("FIELD_ID")) == 1
        flag = t.getcol("FLAG")
    nchan = flag.shape[1]
    bad = [3, nchan - 2]
    flag[np.ix_(xcal, bad, [0, 3])] = True
    with core_writeback.WriteBack(ms, stage="test") as w:
        w.write_flags(0, flag)
    assert _calibrate(ms, _recipe("ap"), tmp_path) == 0
    summary = (tmp_path / "run/calibrate/summary.json").read_text()
    assert re.findall(r'"flux_unchecked_channels": (\d+)', summary) == ["2", "2"]
    found = {p.name: p for p in (tmp_path / "run").rglob("*") if p.is_dir()}
    found = {n: caltable.read(found[n]) for n in ("K", "B", "G2", "Kc", "Xfp", "Dl")}
    lost = np.zeros(nchan, bool)
    lost[bad] = True
    for name in ("Xfp", "Dl"):
        assert (found[name].flags.all((0, 2)) == lost).all(), name
    # Without the Xf table's flags, whole and in chunks of channels.
    x = found["Xfp"]
    x.main["FLAG"] = [np.zeros_like(f) for f in x.flags]
    q, u = np.ravel(x.keywords["QU"]["QU"])
    nrow = int(xcal.sum())
    budget = core_chunks.ChainBudget(
        chunk_bytes=core_chunks.CHAIN_ROW_BYTES * nrow
        + nrow * nchan // 4 * core_chunks.CELL_BYTES["chain"]
    )
    for b in (None, budget):
        table, sol, _ = cal_pol.df(
            ms, field_id=1, refant=None, poltype="Dflls", combine="scan", budget=b,
            gaintable=[found[n] for n in ("K", "B", "G2", "Kc", "Xfp")],
            model=cal_fluxscale.smodel_view(nrow, nchan, (1, q, u, 0)),
        )  # fmt: skip
        assert sol.settings["flux_unchecked_channels"] == 2
        assert (table.flags.all((0, 2)) == lost).all()


def test_the_recipe_with_a_phase_only_gpol_is_refused(track, tmp_path, capsys):
    """0.7.0's recipe. With only the solve order repaired it gave leakages of
    order 1 with exit status 0."""
    ms, _ = track
    with pytest.raises(SystemExit) as stop:
        _calibrate(ms, _recipe(None), tmp_path)
    assert stop.value.code == 1
    assert "calmode: ap" in capsys.readouterr().err
    assert not [p for p in (tmp_path / "run").rglob("*Dl*") if p.is_dir()]


def test_a_plain_df_on_the_unit_flux_model_is_checked_too(track, tmp_path, capsys):
    """G1 ap, G2 phase only and no poltype: the model of qu_from has 1 Jy."""
    ms, _ = track
    raw = _recipe("ap")
    g2, dl = raw["calibrate"]["polcal"]["terms"][3:]
    del g2["calmode"], dl["poltype"], dl["reference"]
    with pytest.raises(SystemExit):
        _calibrate(ms, raw, tmp_path)
    assert "Df field 1: the corrected data are" in capsys.readouterr().err
    g2["calmode"] = "ap"
    assert _calibrate(ms, raw, tmp_path) == 0


def _with_f(gainfield=None):
    """The recipe with the flux-scaled gains of the primary and the secondary
    pre-applied to the polarised calibrator, and the X/Y table."""
    raw = _recipe("ap")
    cal = raw["calibrate"]
    kb = ["K", "B"]
    cal["secondary"] = {"terms": [
        {"type": "G", "name": "Gsec", "solint": "inf", "calmode": "ap", "preapply": kb},
        {"type": "F", "smodel": [1, 0, 0, 0], "solint": "inf", "calmode": "ap",
         "preapply": kb},
    ]}  # fmt: skip
    strict = {"type": "Gpol", "solint": "inf", "refantmode": "strict"}
    terms = cal["polcal"]["terms"]
    terms += [
        {**strict, "name": "Gxyphase", "qu_from": "Xfp", "preapply": kb},
        {**strict, "name": "Gxyamp", "calmode": "a", "solnorm": True,
         "combine": "scan", "qu_from": "Xfp",
         "preapply": [*kb, "Kc", "Xfp", "Dl", "Gxyphase"]},
    ]  # fmt: skip
    for t in terms:
        t["preapply"] = ["K", "B", "F", *t["preapply"][2:]]
        if gainfield:
            t["gainfield"] = ["", "", gainfield, *[""] * (len(t["preapply"]) - 3)]
    return raw


def test_pooling_the_gains_of_two_fields_can_be_asked_for(track, tmp_path):
    raw = _with_f("all")
    del raw["calibrate"]["polcal"]["terms"][1:]  # G1
    assert _calibrate(track[0], raw, tmp_path) == 0


def _found(tmp_path):
    return {
        p.name: caltable.read(p)
        for p in (tmp_path / "run/calibrate").iterdir()
        if (p / "table.dat").exists()
    }


@pytest.fixture(scope="module")
def whole_chain(track, tmp_path_factory):
    out = tmp_path_factory.mktemp("chain")
    assert _calibrate(track[0], _with_f("nearest"), out) == 0
    return out


def test_gains_of_several_fields_need_a_gainfield(track, tmp_path, capsys):
    """Issue #714: none of F's fields is the solved one."""
    with pytest.raises(SystemExit):
        _calibrate(track[0], _with_f(), tmp_path)
    text = " ".join(capsys.readouterr().err.split())
    assert "F holds gains of fields [0, 2] and none of field [1]" in text
    assert "gainfield" in text


def test_a_gainfield_keeps_the_phases_of_one_field(track, whole_chain):
    """Issue #714: the primary at 0 deg and the secondary at 20 deg."""
    ms, _ = track
    found = _found(whole_chain)
    f = found["F"]
    field = f.column("FIELD_ID")
    turned = (field == 2) & (f.column("ANTENNA1") > 0)
    f.main["CPARAM"] = [
        np.full_like(g, np.exp(1j * np.deg2rad(20.0)) if t else 1)
        for g, t in zip(f.params, turned)
    ]
    f.main["FLAG"] = [np.zeros_like(x) for x in f.flags]
    phases = {}
    for text in ("", "all", "nearest", "0", "2"):
        table = cal_chain.field_rows(f, text, ms, 1)
        assert set(table.column("FIELD_ID")) == ({0, 2} if text in ("", "all") else {
            "nearest": {2}, "0": {0}, "2": {2}}[text])  # fmt: skip
        got = cal_pol.gpol(ms, field_id=1, refant="m000", refantmode="strict",
                           gaintable=[found["K"], found["B"], table], solint="inf")[0]  # fmt: skip
        ant = got.column("ANTENNA1") > 0
        phases[text] = np.where(got.flags, np.nan, got.params)[ant, 0]
    turn = {
        k: np.rad2deg(np.angle(phases["0"] * np.conj(v))) for k, v in phases.items()
    }
    ok = np.isfinite(phases["0"])
    assert np.allclose(turn["2"][ok], 20, atol=0.02)
    assert np.allclose(turn["nearest"][ok], 20, atol=0.02)
    pooled = turn[""][ok]  # what the refusal stops: neither 0 nor 20
    assert ((pooled > 2) & (pooled < 18)).any()


def test_the_loss_is_that_of_the_tables_as_normalised():
    """Codex's case: with antenna 15 (amplitude 0.8) in the averaged table
    only, both tables are 1 elsewhere before their own rms divides them."""
    nant, nscan = 16, 2
    p, q = np.triu_indices(nant, 1)
    a1, a2, group = np.tile(p, nscan), np.tile(q, nscan), np.repeat([0, 1], len(p))
    amp = np.ones((nant, 2))
    amp[15] = 0.8
    data = (amp[a1] * amp[a2]).astype(complex)
    # Too few baselines in one scan to solve antenna 15, enough in both.
    keep3 = (a2 == 15) & np.where(group == 0, a1 < 3, (a1 >= 3) & (a1 < 6))
    flag = np.repeat(((a2 == 15) & ~keep3)[:, None], 2, 1)
    rows = (data, np.ones(data.shape), flag, np.zeros(len(a1), int), group, a1, a2)
    opts = {"nant": nant, "refants": [0], "refantmode": "strict", "positions": None,
            "minblperant": 4, "casa_rules": True,
            "max_iterations": 50, "stop_criterion": 1e-9, "stop_fraction": 1.0}  # fmt: skip
    record = cal_amplitude.loss(rows, amp[None], True, [str(i) for i in range(nant)],
                                opts)  # fmt: skip
    own = 1 / np.sqrt(np.mean(amp**2))  # the averaged table's scale
    assert record["i"] == pytest.approx(abs(1 / own**2 - 1), abs=1e-5)
    assert record["i"] == pytest.approx(0.0225, abs=1e-3)
    assert record["unchecked"] == 2 and record["scans_without_phase"] == 4
    text = cal_amplitude.warning(record, "Gpol")  # the phases are identical here
    assert "either it loses amplitude because the gain phases differ" in text
    assert "or some antennas have a solution in one of the two only" in text
    assert "2 solutions could not be compared" in text
    small = {**record, "i": 0.0, "i_to_q": 0.0}
    assert "could not be measured" in cal_amplitude.warning(small, "Gpol")
    assert cal_amplitude.warning({**small, "unchecked": 0}, "Gpol") is None


def test_each_field_keeps_its_own_polarisation(track, whole_chain, tmp_path):
    """Two calibrators in one Xfparang+QU term: `qu_from` read the first's Q
    and U for both."""
    one = _found(whole_chain)["Xfp"]
    two = copy.deepcopy(one)
    two.main["TIME"] = [t + 1000.0 for t in two.main["TIME"]]
    two.main["FIELD_ID"] = [np.int32(2)] * two.nrows
    one.keywords["QU"] = {"QU": np.array([[0.10], [0.02]])}
    two.keywords["QU"] = {"QU": np.array([[-0.03], [-0.05]])}
    both = cal_fluxscale.append(one, two)
    for table in (both, caltable.read(caltable.write(both, tmp_path / "X"))):
        assert caltable.fitted_qu(table, 1) == (0.10, 0.02)
        assert caltable.fitted_qu(table, 2) == (-0.03, -0.05)
        with pytest.raises(ValueError, match="field 0"):
            caltable.fitted_qu(table, 0)
    with pytest.raises(ValueError, match="field 2"):
        caltable.fitted_qu(one, 2)


def test_qu_from_another_field_is_refused(track, tmp_path, capsys):
    raw = _recipe("ap")
    raw["calibrate"]["polcal"]["terms"][3]["field"] = ["gcal"]
    with pytest.raises(SystemExit):
        _calibrate(track[0], raw, tmp_path)
    text = " ".join(capsys.readouterr().err.split())
    assert "qu_from 'Xfp' fits Q and U of fields [1], not of field [2]" in text


def test_the_amplitude_table(track, whole_chain, monkeypatch):
    """calmode a: one normalised amplitude per antenna and hand, phase 0, and
    a record of what the average over the scans costs."""
    ms, _ = track
    found = _found(whole_chain)
    table = found["Gxyamp"]
    g = table.params[:, 0][~table.flags[:, 0]]
    assert table.nrows == len(set(table.column("ANTENNA1")))
    assert (g.imag == 0).all() and (g.real > 0).all()
    assert np.sqrt(np.mean(np.abs(g) ** 2)) == pytest.approx(1, abs=1e-6)
    summary = json.loads((whole_chain / "run/calibrate/summary.json").read_text())
    text = json.dumps(summary)
    assert '"scan_phase_loss"' in text and "loses amplitude" not in text
    with core_ms.open_table(ms) as t:
        nrow = int((np.asarray(t.getcol("FIELD_ID")) == 1).sum())
        nchan = t.getcol("DATA", 0, 1).shape[1]
    f = cal_chain.field_rows(found["F"], "nearest", ms, 1)
    tables = [found["K"], found["B"], f, *(found[n] for n in ("Kc", "Xfp", "Dl"))]
    q, u = np.ravel(found["Xfp"].keywords["QU"]["QU"])
    options = {"field_id": 1, "refant": "m000", "refantmode": "strict", "calmode": "a",
               "model": cal_fluxscale.smodel_view(nrow, nchan, (1, q, u, 0)),
               "gaintable": tables, "parang": True, "solint": "inf"}  # fmt: skip
    # Without the phase-only table: CARACal's own call, which loses amplitude.
    whole, sol, _ = cal_pol.gpol(ms, combine="scan", solnorm=True, **options)
    lost = sol.settings["scan_phase_loss"]
    assert "loses amplitude" in cal_amplitude.warning(lost, "Gpol")
    ratio = np.array(list(lost["ratio"].values()), float)
    want = np.abs(whole.params[:, 0]) / np.abs(table.params[:, 0])
    assert np.nanmax(np.abs(ratio - want)) < 1e-3
    # In chunks of scans the same solutions.
    planned = []
    plan = cal_chunks.plan

    def counted(*args, **kwargs):
        planned.append(plan(*args, **kwargs))
        return planned[-1]

    monkeypatch.setattr(cal_chunks, "plan", counted)
    budget = core_chunks.ChainBudget(chunk_bytes=int(0.025 * 2**30))
    part = cal_pol.gpol(ms, combine="scan", solnorm=True, budget=budget, **options)[0]
    assert len(planned[-1][0]) > 1
    np.testing.assert_allclose(part.params, whole.params, rtol=1e-6)
    # One scan per interval: nothing to lose, and no record.
    _, sol, _ = cal_pol.gpol(ms, **options)
    assert "scan_phase_loss" not in sol.settings and "solnorm" not in sol.settings


@pytest.mark.parametrize("known", [True, False])
def test_a_translated_caracal_file_runs(track, tmp_path, known):
    """CARACal's strategies 2 and 3 from its own file to corrected data. The
    simulated calibrator's model is not one CARACal has, so strategy 2 reads
    the MS's model column."""
    ms = tmp_path / "track.ms"
    shutil.copytree(track[0], ms)
    with core_ms.open_table(f"{ms}/FIELD") as t:
        names = list(t.getcol("NAME"))
    roles = dict(zip(("fcal", "xcal", "gcal", "target"), ([n] for n in names)))
    raw = {
        "schema_version": "1.2.0",
        "general": {"prefix": "t"},
        "obsconf": {**roles, "bpcal": roles["fcal"], "refant": "m000"},
        "crosscal": {
            "enable": True,
            "uvrange": "",
            "primary": {"order": "KGB", "solint": ["inf", "inf", "inf"],
                        "calmode": ["a", "ap", "ap"], "combine": ["", "", "scan"]},
            "secondary": {"order": "GF", "apply": "B", "calmode": ["ap", "ap"],
                          "solint": ["inf", "inf"], "combine": ["", ""]},
        },
        "polcal": {"enable": True, "uvrange": "", "pol_calib": "xcal",
                   "leakage_calib": "xcal", "set_model_pol": {"enable": known}},
    }  # fmt: skip
    config = caracal_config.convert(raw).config
    if known:
        config["calibrate"]["model"] = {"source": "column"}
        config["calibrate"]["polcal"]["model"] = {"source": "column"}
    else:  # issue #710: every polcal term has its own model
        config["calibrate"]["model"] = {"source": "unity"}
        shutil.rmtree(ms)
        shutil.copytree(track[0].parent / "no-model.ms", ms)
    assert _calibrate(ms, config, tmp_path) == 0
    path = str(tmp_path / "c.yaml")
    run = ["--run-dir", str(tmp_path / "run")]
    assert core_cli.main(["apply", path, str(ms), *run]) == 0
    with core_ms.open_table(ms) as t:
        rows = np.flatnonzero(
            (np.asarray(t.getcol("FIELD_ID")) == 1)
            & (np.asarray(t.getcol("ANTENNA1")) != np.asarray(t.getcol("ANTENNA2")))
        )
        cd = np.asarray(t.getcol("CORRECTED_DATA"))[rows]
        flag = np.asarray(t.getcol("FLAG"))[rows]
    cd = np.where(flag, np.nan, cd)
    i = np.nanmean(cd[..., 0] + cd[..., 3]) / 2
    q = np.nanmean(cd[..., 0] - cd[..., 3]) / 2 / i
    u = np.nanmean(cd[..., 1] + cd[..., 2]) / 2 / i
    assert np.abs(np.array([q, u]) - track[1]).max() < 3e-3
