# SPDX-License-Identifier: MIT
"""The test proposed in research/delay-determined-739.md, on simulated spectra of
one baseline (64 channels of 1 MHz, or only the first and last four of them).
`python research/results/delay-739/probe.py` prints the note's table in about
ten seconds."""

import numpy as np

WINDOW = 500e-9
CHANNELS = 1e9 + 1e6 * np.arange(64)
CHUNK = 500


def grid_peak(v, slots):
    """The highest point of today's FFT: 8 times the channels, no weights."""
    n = 8 * len(CHANNELS)
    padded = np.zeros((len(v), n), complex)
    padded[:, slots] = v
    amp = np.abs(np.fft.fftshift(np.fft.fft(padded, axis=1), axes=1))
    return (amp.argmax(1) - n // 2) / (n * 1e6)


def trial(slots, snr, draws, fine, seed=5):
    """`fine`: the delay is the highest peak on steps of 1/64 of 1/bandwidth;
    otherwise the top of the peak that today's FFT picks."""
    rng = np.random.default_rng(seed)
    freq = CHANNELS[slots]
    nu, width = freq - freq.mean(), np.ptp(freq)
    lag = np.arange(-WINDOW, WINDOW + 0.5 / (64 * width), 1 / (64 * width))
    turn = np.exp(-2j * np.pi * np.outer(lag, nu))
    w = np.full(len(freq), float(snr) ** 2)

    def noise():
        z = rng.normal(size=(CHUNK, len(freq))) + 1j * rng.normal(
            size=(CHUNK, len(freq))
        )
        return z / np.sqrt(2) / snr

    def power(v):
        return np.abs(turn @ (w * v).T) ** 2 / w.sum()

    limit = np.quantile(
        np.concatenate([power(noise()).max(0) for _ in range(20)]), 0.99
    )
    good = good_flagged = wrong = wrong_kept = 0
    for _ in range(draws // CHUNK):
        true = rng.uniform(-0.98 * WINDOW, 0.98 * WINDOW, CHUNK)
        v = np.exp(2j * np.pi * true[:, None] * nu) + noise()
        g = power(v)
        if fine:
            tau = lag[g.argmax(0)]
        else:
            tau = grid_peak(v, slots)
            for j, x in enumerate(tau):
                near = np.abs(lag - x) < 1.01 / (16 * 64e6)
                tau[j] = lag[near][g[near, j].argmax()]
        bad = np.abs(tau - true) > 0.5 / width
        own = (
            np.abs((w * v * np.exp(-2j * np.pi * tau[:, None] * nu)).sum(1)) ** 2
            / w.sum()
        )
        rival = np.where(np.abs(lag[:, None] - tau) > 0.5 / width, g, 0).max(0)
        keep = (own > limit) & (own - rival >= np.log(100))
        good += (~bad).sum()
        good_flagged += (~bad & ~keep).sum()
        wrong += bad.sum()
        wrong_kept += (bad & keep).sum()
    return (
        f"limit {limit:5.1f}  wrong {wrong / (good + wrong):.3f}  "
        f"good flagged {good_flagged / max(good, 1):.3f}  wrong kept {wrong_kept}/{wrong}"
    )


if __name__ == "__main__":
    band, ends = np.arange(64), np.r_[0:4, 60:64]
    for name, slots, snr, draws in (
        ("64 channels", band, 0.7, 5000),
        ("64 channels", band, 0.5, 20000),
        ("64 channels", band, 0.35, 5000),
        ("first and last 4", ends, 20, 5000),
        ("first and last 4", ends, 10, 5000),
        ("first and last 4", ends, 5, 2000),
    ):
        for fine in (False, True):
            search = "fine search" if fine else "today's FFT"
            print(name, snr, search, trial(slots, snr, draws, fine), flush=True)
