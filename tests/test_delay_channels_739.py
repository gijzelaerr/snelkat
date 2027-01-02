# SPDX-License-Identifier: MIT
"""Issue #739 (research/wrong-results-090.md): the delay solves put each
channel where its frequency says. A gap, a shorter last channel or rounded
frequencies give the true delay; frequencies that repeat, turn back or are
not finite are refused. Evenly spaced channels keep the results they had
(the other delay tests and the output-hash gate)."""

import numpy as np
import pytest
from snel import cal_delay, cal_kfft, cal_pol
from test_cal_delay import run, simulate
from test_cal_pol import _array, _loaded, _polarised_model

N = 256
DF = 856e6 / N


def moved(first, channels):
    """`channels` empty channels before channel `first`."""
    return lambda f: f + np.where(np.arange(N) >= first, channels * DF, 0)


def short_last(f):  # `snel split` with a remainder: the last bin's mean
    return f - np.where(np.arange(N) == N - 1, DF / 3, 0)


UNEVEN = {
    "gap after the first": moved(1, 3),
    "gap": moved(32, 40),
    "gap of half channels": moved(100, 37.5),
    "short last": short_last,
    "rounded": lambda f: np.round(f / 1e5) * 1e5,
    "gap, descending": lambda f: moved(32, 40)(f)[::-1].copy(),
}


def repeat(at):
    def edit(f):
        f = f.copy()
        f[at] = f[at - 1]
        return f

    return edit


def broken(value):
    def edit(f):
        f = f.copy()
        f[7] = value
        return f

    return edit


NO_WINDOW = {
    "first two equal": repeat(1),
    "two equal": repeat(100),
    "turns back": broken(0.0),
    "nan": broken(np.nan),
    "all infinite": lambda f: np.full(N, np.inf),
}


def delays(edit, noise=0.5):
    """`test_cal_delay.simulate` with delays to 40 ns on edited channels."""
    s = simulate(nchan=N, scale=40.0)
    freq = edit(s["freq"])
    nu = freq - (freq.min() + freq.max()) / 2
    k = np.exp(2j * np.pi * s["tau"][..., None, :] * 1e-9 * nu[:, None])
    p, q = k[s["tb"], s["a1"]], k[s["tb"], s["a2"]]
    data = s["model"].astype(complex)
    for c, (h, g) in enumerate(((0, 0), (0, 1), (1, 0), (1, 1))):
        data[..., c] *= p[..., h] * np.conj(q[..., g])
    rng = np.random.default_rng(739)
    data += noise * (rng.normal(size=data.shape) + 1j * rng.normal(size=data.shape))
    return {**s, "data": data.astype(np.complex64), "freq": freq}


@pytest.mark.parametrize("kind", ["delay", "delay_and_offset", "casa"])
@pytest.mark.parametrize("case", list(UNEVEN))
def test_k_on_uneven_channels(case, kind):
    s = delays(UNEVEN[case])
    sol = run(s, refant=0, kind=kind)
    assert not sol.flags.any()
    assert np.abs(sol.delays[:, 0] - (s["tau"] - s["tau"][:, :1])).max() < 0.01


@pytest.mark.parametrize("kind", ["delay", "delay_and_offset", "casa"])
@pytest.mark.parametrize("case", list(NO_WINDOW))
def test_k_refuses_what_is_no_window(case, kind):
    s = simulate(nchan=N)
    s["freq"] = NO_WINDOW[case](s["freq"])
    with pytest.raises(ValueError, match="channel frequencies must"):
        run(s, refant=0, kind=kind)


def cross(freq, tau=2.7):
    a1, a2, t = _array(6, 4)
    model = _polarised_model(len(a1), N, np.linspace(-1.0, 1.2, 4)[t])
    k = np.exp(2j * np.pi * tau * 1e-9 * (freq - freq.mean()))
    data = model.copy()
    data[..., 1] *= k
    data[..., 2] *= np.conj(k)
    return _loaded(data, model, a1, a2, np.zeros(len(a1), np.int64), freq, 6)


EVEN = 856e6 + DF * (np.arange(N) + 0.5)


@pytest.mark.parametrize("case", list(UNEVEN))
def test_kcross_on_uneven_channels(case):
    sol = cal_pol.kcross_solve(cross(UNEVEN[case](EVEN)))
    assert sol.ok.all() and abs(sol.delay_ns[0] - 2.7) < 0.001


@pytest.mark.parametrize("case", list(NO_WINDOW))
def test_kcross_refuses_what_is_no_window(case):
    ld = cross(EVEN)
    ld.freq = NO_WINDOW[case](EVEN)
    with pytest.raises(ValueError, match="channel frequencies must"):
        cal_pol.kcross_solve(ld)


def test_channels_too_far_apart_are_refused():
    far = moved(128, 100 * N)
    s = simulate(nchan=N)
    s["freq"] = far(s["freq"])
    for kind in ("delay_and_offset", "casa"):
        with pytest.raises(ValueError, match="too far apart"):
            run(s, refant=0, kind=kind)


def one_baseline(freq, tau_ns, rows=None):
    """`cal_kfft.solve` (delay in ns, flag, error) of a noiseless ramp, or of
    the spectra `rows`."""
    n = len(freq)
    if rows is None:
        rows = [np.exp(2j * np.pi * tau_ns * 1e-9 * (freq - freq[0]))]
    data = np.repeat(np.array(rows, complex)[..., None], 4, -1)
    m = len(data)
    tau, flag, err = cal_kfft.solve(
        data, np.ones_like(data), np.ones((m, n, 4)), np.zeros((m, n), bool),
        [1] * m, [0] * m, [0] * m, np.zeros(n, int), freq, 2, 0, 1, 1,
    )  # fmt: skip
    return tau[0, 0, 1, 0] * 1e9, flag[0, 0, 1, 0], err[0, 0, 1, 0]


@pytest.mark.parametrize("steps", [[3, 9], [9, 3], [10, 1, 10, 4], [4, 4, 4, 2.5]])
def test_either_direction_gives_the_delay(steps):
    """Two channels must not share a slot, and the spacing must not depend on
    the order of the channels."""
    up = 1e9 + 1e6 * np.cumsum([0, *steps])
    for tau in (40.0, -31.0):
        got = [one_baseline(f, tau)[0] for f in (up, up[::-1])]
        assert np.allclose(got, tau, atol=0.6)  # the parabola's own error
        assert np.isclose(*got, atol=1e-6)


@pytest.mark.parametrize("at", [100, 9_899, 10_000, 16_000])
def test_a_missing_channel_shows_in_a_very_wide_window(at):
    n, df = 16_384, 26_123.046875
    freq = 856e6 + df * (np.arange(n) + (np.arange(n) >= at))
    assert cal_kfft.channel_axis(freq)[1][at] == at + 1
    assert abs(one_baseline(freq, 5000.0)[0] - 5000) < 0.02


@pytest.mark.parametrize("kind", ["delay", "delay_and_offset", "casa"])
def test_one_usable_channel_gives_no_delay(kind):
    """Antenna 2 keeps channel 9 alone in interval 0 and two channels in
    interval 1; the others keep theirs."""
    s = delays(lambda f: f, noise=0.01)
    mine = (s["a1"] == 2) | (s["a2"] == 2)
    flag = s["flag"].copy()
    for t, keep in ((0, [9]), (1, [9, 10])):
        flag[np.ix_(mine & (s["tb"] == t), np.setdiff1d(np.arange(N), keep))] = True
    sol = run({**s, "flag": flag}, refant=0, kind=kind)
    assert sol.flags[0, 0, 2].all() and (sol.delays[0, 0, 2] == 0).all()
    assert not sol.flags[1, 0, 2].any()
    others = np.setdiff1d(np.arange(sol.flags.shape[2]), [2])
    assert not sol.flags[:, 0, others].any()
    want = s["tau"] - s["tau"][:, :1]
    assert np.abs(sol.delays[:, 0, others] - want[:, others]).max() < 0.01


@pytest.mark.parametrize("kind", ["delay", "delay_and_offset"])
@pytest.mark.parametrize("case", ["one channel", "no data"])
def test_a_bin_that_cannot_start_ends_the_solve(kind, case):
    """The search for a start over other antennas counted a bin it had
    started before as progress, and never ended."""
    f = 1e9 + 1e6 * np.arange(16)
    fb = np.repeat([0, 1], 8)
    data = np.exp(2j * np.pi * 20e-9 * (f - f.mean()))[None, :, None].repeat(4, -1)
    flag = np.zeros(data.shape, bool)
    flag[:, 9 if case == "one channel" else 8 :] = True
    sol = cal_delay.solve(
        data.astype("c8"), np.ones_like(data), np.ones(data.shape), flag,
        np.zeros(1, bool), [1], [0], [0], nant=2, chan_freq=f, freq_bin=fb,
        refant=0, kind=kind,
    )  # fmt: skip
    assert np.allclose(sol.delays[0, 0, 1], 20, atol=1e-3)
    assert not sol.flags[0, 0].any() and sol.flags[0, 1, 1].all()


def test_sparse_channels_that_gave_the_delay_still_do():
    """64 channels with the first and last four left, signal to noise 20 per
    channel: nearly repeats, but the delay is right (Codex's case)."""
    f = 1e9 + 1e6 * np.arange(64)
    rng = np.random.default_rng(739)
    noise = (rng.normal(size=64) + 1j * rng.normal(size=64)) / 20
    s = np.exp(2j * np.pi * 31.25e-9 * (f - f[0])) + noise
    s[4:60] = 0
    got, flag, _ = one_baseline(f, 0, [s])
    assert not flag and abs(got - 31.25) < 0.2


def test_a_solve_from_zero_keeps_an_antenna_with_one_channel():
    """Sd finds a phase there, and the delay stays near zero."""
    s = simulate(nchan=N, scale=0.0)
    flag = s["flag"].copy()
    mine = (s["a1"] == 2) | (s["a2"] == 2)
    flag[np.ix_(mine, np.arange(N) != 9)] = True
    sol = run(
        {**s, "flag": flag}, refant=0, kind="delay_and_offset",
        casa_rules=False, initial_estimate=False,
    )  # fmt: skip
    assert not sol.flags.any() and np.abs(sol.delays).max() < 1e-3


def test_a_bin_of_one_channel_gives_no_casa_delay():
    assert one_baseline(np.array([1e9]), 3.0)[1]


def test_kcross_needs_two_channels():
    ld = cross(EVEN)
    for keep, ok in (([9], False), ([9, 12], True), ([9, 10], True)):
        sol = cal_pol.kcross_solve(ld, ~np.isin(np.arange(N), keep))
        assert sol.ok.all() == ok and (ok or sol.delay_ns[0] == 0)


def before_739(s, df):
    """main's FFT delay (f10879a5): every channel at its index."""
    n = 8 * len(s)
    amp = np.abs(np.fft.fftshift(np.fft.fft(np.asarray(s, complex), n)))
    i = int(np.argmax(amp))
    at = float(i)
    if 0 < i < n - 1:
        a0, a1, a2 = amp[i - 1 : i + 2]
        if a0 - 2.0 * a1 + a2 != 0.0:
            at = i + 0.5 - (a2 - a1) / (a0 - 2.0 * a1 + a2)
    return (at - n // 2) / n / df


def test_an_even_window_keeps_every_bit():
    for freq in (EVEN, EVEN[::-1], np.round(EVEN)):
        axis = cal_kfft.channel_axis(freq)
        assert axis == (freq[1] - freq[0], None, 1)
        rng = np.random.default_rng(1)
        for tau in (-120.0, 0.3, 55.0):
            s = np.exp(2j * np.pi * tau * 1e-9 * freq) + rng.normal(size=N)
            got = cal_kfft.peak_delay(s, freq, axis)
            assert np.float64(got).tobytes() == before_739(s, axis[0]).tobytes()


def test_a_short_last_channel_moved_the_old_delay():
    """256 channels hide it (`short_last` above); six do not."""
    freq = 1e9 + 1e6 * np.cumsum([0, 4, 4, 4, 4, 2.5])
    s = np.exp(2j * np.pi * 110e-9 * (freq - freq[0]))
    axis = cal_kfft.channel_axis(freq)
    old, new = before_739(s, 4e6) * 1e9, cal_kfft.peak_delay(s, freq, axis) * 1e9
    assert abs(old - 110) > 2 and abs(new - 110) < 0.3
