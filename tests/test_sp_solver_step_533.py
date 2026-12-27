"""Issue #533 (research/sp-phase-from-ap-533.md sections 6 and 7): Sp
`solver_step: least_squares` takes the least-squares phase step; off by
default, the term and its stage hash as before. Issue #534
(research/sd-step-534.md): the same key on Sd."""

import numpy as np
import pytest
from snel import cal_gain, cal_selfcal, core_config, core_ms
from test_c5_selfcal import make_ms, products
from test_cal_delay import run, simulate
from test_selfcal_fastest import KEYS, _chunked


def _resolve(terms):
    return core_config.resolve({"version": 1, "selfcal": {"terms": terms}})


def test_the_key_is_sp_and_sd_only_and_absent_when_not_given():
    config, errors = _resolve(
        [{"type": "Sp", "solver_step": "least_squares"}, {"type": "Sa"}]
    )
    assert errors == []
    first, second = config["selfcal"]["terms"]
    assert first["solver_step"] == "least_squares" and "solver_step" not in second
    plain, _ = _resolve([{"type": "Sp"}, {"type": "Sa"}])
    assert "solver_step" not in plain["selfcal"]["terms"][0]
    default, _ = core_config.resolve({"version": 1})
    assert core_config.stage_hash(plain, "selfcal") == core_config.stage_hash(
        default, "selfcal"
    )
    assert core_config.stage_hash(config, "selfcal") != core_config.stage_hash(
        default, "selfcal"
    )
    config, errors = _resolve([{"type": "Sd", "solver_step": "least_squares"}])
    assert not errors  # issue #534
    assert config["selfcal"]["terms"][0]["solver_step"] == "least_squares"
    plain, _ = _resolve([{"type": "Sd"}])
    assert "solver_step" not in plain["selfcal"]["terms"][0]
    _, errors = _resolve([{"type": "Sa", "solver_step": "least_squares"}])
    assert ("selfcal.terms[0].solver_step", "not a key of a Sa term") in errors
    _, errors = _resolve([{"type": "Sp", "solver_step": "ap"}])
    assert any(w == "selfcal.terms[0].solver_step" for w, _ in errors)


def _kw(ms, rows):
    return {
        "rows": rows, "field_id": 0, "input_column": "DATA",
        "model_column": "MODEL_TRUE", "weight_column": "WEIGHT",
    }  # fmt: skip


def test_noiseless_both_steps_reach_the_true_phases(tmp_path):
    ms, g, row_block = make_ms(tmp_path / "x.ms", "pa")
    kw = _kw(ms, np.arange(len(row_block)))
    pt, _ = products(g[:, :1])
    got = {}
    for solver in (None, "least_squares"):
        term = {"name": "S", "type": "Sp", "solint": 3}
        if solver:
            term["solver_step"] = solver
        sol = cal_selfcal.solve(ms, term, **kw)
        assert np.allclose(np.abs(sol.gains), 1.0)
        p, _ = products(sol.gains)
        # the fixture's amplitudes are not 1, so the phase-only fit is not
        # exact; both steps reach the same fixed point
        got[solver] = np.angle(p[:, 0] / pt[:, 0])
        assert ("solver_step" in sol.settings) == bool(solver)
    assert np.degrees(np.abs(got[None] - got["least_squares"])).max() < 1e-3


def test_the_least_squares_step_reaches_the_least_squares_optimum(tmp_path):
    """At the solution, sum w Im(v* (d - v)) is zero per antenna and hand:
    the gradient of the least-squares cost (section 6). With every other
    update halved (section 12) it converges within the default cap, where
    QuartiCal's step does not (sections 11 and 13)."""
    ms, _, row_block = make_ms(tmp_path / "x.ms", "pa", noise=5.0)
    kw = _kw(ms, np.arange(len(row_block)))
    term = {"name": "S", "type": "Sp", "solint": 3, "solver_step": "least_squares"}
    sol = cal_selfcal.solve(ms, term, **kw)
    assert sol.converged_fraction >= 0.99 and sol.iterations <= 50
    qc = cal_selfcal.solve(ms, {**term, "solver_step": "quartical"}, **kw)
    assert qc.converged_fraction < 0.99
    with core_ms.open_table(ms) as t:
        d = np.asarray(t.getcol("DATA"))[..., [0, 3]]
        m = np.asarray(t.getcol("MODEL_TRUE"))[..., [0, 3]]
        a1, a2 = np.asarray(t.getcol("ANTENNA1")), np.asarray(t.getcol("ANTENNA2"))
    g = sol.gains[sol.time_bin, 0]  # (row, ant, hand)
    rows = np.arange(len(a1))
    v = g[rows, a1][:, None, :] * m * np.conj(g[rows, a2])[:, None, :]
    term_ = np.imag(np.conj(v) * (d - v)).sum(axis=1)  # (row, hand)
    grad = np.zeros(g.shape)
    np.add.at(grad, (sol.time_bin, a1), term_)
    np.add.at(grad, (sol.time_bin, a2), -term_)
    scale = (np.abs(v) ** 2).sum()
    assert np.abs(grad).max() < 1e-6 * scale


def test_sp_and_sd_only_and_the_kernel_code():
    assert cal_gain.KINDS["p_ls"] == 2
    with pytest.raises(ValueError, match="Sp and Sd terms only"):
        cal_selfcal.solve(
            "x.ms", {"name": "S", "type": "Sa", "solint": 3, "solver_step": "least_squares"},
            rows=[0], field_id=0,
        )  # fmt: skip


def test_sd_solver_step_kernel_flag():
    """#534 (research/sd-step-534.md): `solver_step` reaches the delay kernel; refused off
    `delay_and_offset`; the default (quartical) records nothing."""
    from snel import cal_delay

    with pytest.raises(ValueError, match="solver_step must be one of"):
        cal_delay.solve(
            np.zeros((1, 2, 4), np.complex64), 1, 1, False, [False], [0], [1], [0],
            nant=2, chan_freq=[1e9, 1.1e9], solver_step="newton",
        )  # fmt: skip
    with pytest.raises(ValueError, match="delay_and_offset only"):
        cal_delay.solve(
            np.zeros((1, 2, 4), np.complex64), 1, 1, False, [False], [0], [1], [0],
            nant=2, chan_freq=[1e9, 1.1e9], kind="delay", solver_step="least_squares",
        )  # fmt: skip


SD = {
    "kind": "delay_and_offset",
    "refant": 0,
    "casa_rules": False,
    "initial_estimate": False,
    "max_iterations": 50,
}


def test_sd_least_squares_reaches_the_optimum_where_quarticals_step_stalls():
    """#534: at the solution the gradient of the least-squares cost, sum w Im(v* (d - v))
    [1, c] per antenna and hand, is zero, within the default cap; QuartiCal's step stops
    at the cap unconverged."""
    s = simulate(nant=8, ntime=4, nchan=64, noise=20.0, scale=0.2, seed=534)
    qc = run(s, return_gains=True, **SD)
    assert qc.iterations == 50 and qc.converged_fraction < 0.99
    ls = run(s, return_gains=True, solver_step="least_squares", **SD)
    assert ls.iterations < 50 and ls.converged_fraction >= 0.99
    assert ls.settings["solver_step"] == "least_squares"
    assert "solver_step" not in qc.settings
    c = s["freq"] / s["freq"].mean() - 1
    rows = np.arange(len(s["tb"]))

    def gradient(sol):
        g = sol.gains[s["tb"]]  # (row, chan, ant, hand)
        d, m = s["data"][..., [0, 3]], s["model"][..., [0, 3]]
        v = g[rows, :, s["a1"]] * m * np.conj(g[rows, :, s["a2"]])
        cell = np.imag(np.conj(v) * (d - v))  # (row, chan, hand)
        worst = 0.0
        for coeff in (np.ones_like(c), c / np.abs(c).max()):
            total = (cell * coeff[:, None]).sum(axis=1)
            grad = np.zeros((4, 8, 2))
            np.add.at(grad, (s["tb"], s["a1"]), total)
            np.add.at(grad, (s["tb"], s["a2"]), -total)
            worst = max(worst, np.abs(grad).max())
        return worst / (np.abs(m) ** 2).sum()

    assert gradient(ls) < 1e-6
    assert gradient(qc) > 1e-4


def test_sd_least_squares_chunked_is_the_one_call_bit_for_bit():
    """The traced, prior and resumed chunks (selfcal-fastest) take the same step."""
    s = simulate(nant=6, ntime=5, nchan=32, noise=5.0, scale=0.2, seed=535)
    kw = {**SD, "solver_step": "least_squares", "stop_criterion": 1e-7,
          "stop_fraction": 0.9}  # fmt: skip
    one = run(s, return_gains=True, **kw)
    assert one.iterations < 50
    for kept in (True, False):
        cat, replay, _ = _chunked(s, kw, 2, kept=kept)
        assert replay == (one.iterations, one.converged_fraction)
        for k in KEYS:
            assert np.array_equal(cat[k], getattr(one, k)), k
