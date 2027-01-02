# SPDX-License-Identifier: MIT
"""Issue #739 (research/wrong-results-090.md): the delay solves put each
channel where its frequency says. A gap, a shorter last channel or rounded
frequencies give the true delay; frequencies that repeat, turn back or are
not finite are refused. Evenly spaced channels keep the results they had
(the other delay tests and the output-hash gate)."""

import numpy as np
import pytest
from snel import cal_kfft, cal_pol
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


def test_an_even_window_takes_the_old_route():
    for freq in (EVEN, EVEN[::-1], np.round(EVEN)):
        df, slots = cal_kfft.channel_axis(freq)
        assert slots is None and df == freq[1] - freq[0]
