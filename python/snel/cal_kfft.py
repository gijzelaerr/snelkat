# SPDX-License-Identifier: MIT
"""CASA's K estimator (issue #100, research/uhf-3b-diag.md section 1;
`calibrate` K terms with `estimator: casa`): per interval, delay bin, hand
and antenna, the peak of the 8x zero-padded FFT of the visibility spectrum
on the antenna's baseline to the reference antenna, refined by a parabola,
with no Gauss-Newton step and no offset.

Written from CASA's documented behaviour (research/c2b-delay.md section 1)
and checked against CASA 6.7.6.14 `gaincal(gaintype='K')` as a black box
(tests/test_k_casa_fft_100.py, research/k-casa-fft-100.md); no CASA code
is copied. The data are divided by the model per cell and the weight
multiplied by |M|^2 (a cell with model 0 keeps its datum and weight); per
channel `S = sum w V / sum w` over the interval's unflagged rows of the
baseline (conjugated where the reference antenna is the first); `S` padded
to `8 nchan` points; `tau_a - tau_ref` from the peak, positive where the
phase of `V_(a, ref)` rises with frequency."""

from __future__ import annotations

import numpy as np

PAD = 8
MAX_SPAN = 64  # channel spacings per channel
# The bounds of `core/src/cal/channels.rs`, in channel spacings.
SLOT_ERROR = 1 / 16
MAX_OVER = 8
EVEN_ERROR = 0.1
REPEAT = 0.9


def check_channels(freq) -> None:
    """Refuse frequencies that are not finite, or not strictly increasing or
    decreasing, as the core does (`core/src/cal/channels.rs`, issue #739)."""
    freq = np.asarray(freq, np.float64)
    if not np.isfinite(freq).all():
        raise ValueError("channel frequencies must be finite")
    step = np.diff(freq)
    if not ((step > 0).all() or (step < 0).all()):
        raise ValueError(
            "channel frequencies must increase or decrease from channel to channel, "
            "without repeats"
        )


def channel_axis(freq):
    """`(df, slots, over)`: channel i of the FFT's axis is at slot `slots[i]`,
    `df` (Hz) apart, `over` of them to a channel spacing; `slots` is None for
    evenly spaced channels, whose `df` is the spacing of the first two. The rule and its reasons are in
    `core/src/cal/channels.rs`."""
    freq = np.asarray(freq, np.float64)
    if len(freq) < 2:
        return 1.0, None, 1
    df = freq[1] - freq[0]
    k = np.arange(len(freq))
    if (
        np.abs((freq - freq[0]) / df - k) <= np.minimum(0.01 + 1e-4 * k, EVEN_ERROR)
    ).all():
        return df, None, 1
    step = np.sort(np.abs(np.diff(freq)))
    df = np.copysign(step[(len(step) - 1) // 2], df)
    at = (freq - freq[0]) / df
    if np.floor(at[-1] + 0.5) >= MAX_SPAN * len(freq):
        raise ValueError(
            "the channels are too far apart for one delay: solve each part on its own"
        )
    for over in range(1, MAX_OVER + 1):
        slots = np.floor(at * over + 0.5)
        if (np.abs(at * over - slots) <= SLOT_ERROR * over).all():
            break
    return df / over, slots.astype(np.int64), over


def repeats(amp, freq, axis):
    """Where channels of amplitude `amp` (0 without a datum) at `freq` on
    `axis` take one delay for another: the lags (s, ascending) of the later
    peaks of their response of `REPEAT` or more, and the half width (s) of the
    window; None when it never falls below, so that they fix no delay at all.
    The rule and its reasons are at `Axis::determines` in
    `core/src/cal/channels.rs` (issue #739)."""
    df, slots, over = axis
    amp = np.asarray(amp, np.float64)
    span = len(amp) if slots is None else int(slots[-1]) + 1
    more = min(max(256 // span, 1), 8)  # a short axis has coarse samples
    fine = 1 if slots is None else more  # and slots
    at = np.arange(len(amp))
    if slots is not None:
        at = np.floor((np.asarray(freq) - freq[0]) / df * fine + 0.5).astype(np.int64)
    n = PAD * more * span * fine
    grid = np.zeros(n)
    np.add.at(grid, at, amp)
    width = n / (fine * over)  # of the window, in samples of 1 / (n df / fine)
    p = np.abs(np.fft.fft(grid))[np.arange(int(np.ceil(width)) + 1) % n]
    high = p >= REPEAT * amp.sum()
    if high.all():
        return None
    first = int(np.argmin(high))
    edges = np.flatnonzero(np.diff(np.r_[False, high[first:], False].astype(int)))
    peaks = [
        b - 1 - int(np.argmax(p[a:b][::-1]))  # the last of equals
        for a, b in (edges + first).reshape(-1, 2)
    ]
    sample = fine / (n * abs(df))
    # Less half a sample: evenly spaced channels repeat at the width itself.
    return np.array(peaks) * sample, (width / 2 - 0.5) * sample


def determines(others, tau) -> bool:
    """Whether `repeats`' answer leads from `tau` (s) to no other delay in the
    window of half a turn per channel spacing around 0."""
    if others is None:
        return False
    lags, window = others
    return not (np.abs(abs(tau) - lags) < window).any()


def fft_peak_delay(s: np.ndarray, df: float) -> float:
    """The delay (s) of the peak of |FFT| of `s` zero-padded to `PAD *
    len(s)` points, refined by a parabola through the peak and its
    neighbours (not at the edges), in centred order: the first maximum."""
    nchan = len(s)
    n = PAD * nchan
    spec = np.fft.fft(np.asarray(s, np.complex128), n)
    amp = np.abs(np.fft.fftshift(spec))  # index i holds frequency i - n/2
    ipk = int(np.argmax(amp))
    fipk = float(ipk)
    if 0 < ipk < n - 1:
        a0, a1, a2 = amp[ipk - 1], amp[ipk], amp[ipk + 1]
        den = a0 - 2.0 * a1 + a2
        if den != 0.0:
            fipk = ipk + 0.5 - (a2 - a1) / den
    return (fipk - n // 2) / n / df


def peak_delay(s: np.ndarray, freq: np.ndarray, axis) -> float:
    """`fft_peak_delay` of channels at `freq`, which sit on `axis`
    (`channel_axis`). Where they are not evenly spaced the FFT only finds the
    peak; the parabola then goes through sums at the channels' own
    frequencies (issue #739)."""
    df, slots, over = axis
    if slots is None:
        return fft_peak_delay(s, df)
    s = np.asarray(s, np.complex128)
    nu = np.asarray(freq, np.float64) - freq[0]
    n = PAD * (int(slots[-1]) + 1)
    grid = np.zeros(n, np.complex128)
    np.add.at(grid, slots, s)
    amp = np.abs(np.fft.fftshift(np.fft.fft(grid)))
    half = n // 2 // over  # further out the channels' own peaks repeat
    lo, hi = n // 2 - half, n if over == 1 else n // 2 + half + 1
    i = lo + int(np.argmax(amp[lo:hi]))

    def tau(i):
        return (i - n // 2) / n / df

    def at(i):
        return abs((s * np.exp(-2j * np.pi * tau(i) * nu)).sum())

    if not 0 < i < n - 1:
        return tau(i)
    a0, a1, a2 = at(i - 1), at(i), at(i + 1)
    while max(a0, a2) > a1 and 1 < i < n - 2:  # the slots' rounding moved it
        if a0 > a2:
            i, a0, a1, a2 = i - 1, at(i - 2), a0, a1
        else:
            i, a0, a1, a2 = i + 1, a1, a2, at(i + 2)
    den = a0 - 2.0 * a1 + a2
    return tau(i + 0.5 - (a2 - a1) / den if den != 0.0 else i)


def delay_error(s: np.ndarray, sumw: np.ndarray, freq: np.ndarray) -> float:
    """snelkat's error (s) of the delay of `s` (CASA writes none): the weighted
    least-squares slope error of the channel phases, var(arg S) = 1 / (W
    |S|^2), W the channel's summed weight."""
    w = sumw * np.abs(s) ** 2
    total = w.sum()
    if total <= 0:
        return 0.0
    mean = (w * freq).sum() / total
    s2 = (w * (freq - mean) ** 2).sum()
    return 0.0 if s2 <= 0 else 1.0 / (2 * np.pi * np.sqrt(s2))


def solve(
    data, model, weights, cells, a1, a2, tb, fb, freq, nant, refant, ntime, nfreq
):
    """Delays (s) `(ntime, nfreq, nant, 2)`, flags (antenna whose
    baseline to `refant` does not fix the delay in the interval and bin:
    no data, one channel, or channels that fit another delay as well, issue #739; the refant is
    unflagged at 0 when it has data) and errors (s). `cells` (row, chan)
    True where the cell is flagged (`cal_delay._cell_flags`); `data`,
    `model`, `weights` `(row, chan, 4)`, hands 0 and 3."""
    delays = np.zeros((ntime, nfreq, nant, 2))
    err = np.zeros((ntime, nfreq, nant, 2))
    flags = np.ones((ntime, nfreq, nant, 2), bool)
    a1 = np.asarray(a1, np.int64)
    a2 = np.asarray(a2, np.int64)
    tb = np.asarray(tb, np.int64)
    check_channels(freq)
    on_ref = ((a1 == refant) | (a2 == refant)) & (a1 != a2)
    for f in range(nfreq):
        chans = np.flatnonzero(np.asarray(fb) == f)
        if len(chans) == 0:
            continue
        fr = np.asarray(freq, np.float64)[chans]
        axis = channel_axis(fr)
        for t in range(ntime):
            rows = np.flatnonzero(on_ref & (tb == t))
            if not len(rows):
                continue
            other = np.where(a1[rows] == refant, a2[rows], a1[rows])
            # V_(a, ref): conjugate the rows whose first antenna is the refant
            flip = a1[rows] == refant
            for h, c in enumerate((0, 3)):
                v = data[rows][:, chans, c].astype(np.complex128)
                m = model[rows][:, chans, c].astype(np.complex128)
                w = weights[rows][:, chans, c].astype(np.float64)
                w = np.where(cells[rows][:, chans], 0.0, w)
                nz = m != 0
                v = np.where(nz, v / np.where(nz, m, 1), v)
                w = np.where(nz, w * np.abs(m) ** 2, w)
                v = np.where(flip[:, None], np.conj(v), v)
                for a in np.unique(other):
                    sel = other == a
                    sw = w[sel].sum(0)
                    if not (sw > 0).any():
                        continue
                    s = np.where(
                        sw > 0, (w[sel] * v[sel]).sum(0) / np.where(sw > 0, sw, 1), 0
                    )
                    tau = peak_delay(s, fr, axis)
                    if not determines(repeats(np.abs(s), fr, axis), tau):
                        continue
                    delays[t, f, a, h] = tau
                    err[t, f, a, h] = delay_error(s, sw, fr)
                    flags[t, f, a, h] = False
                if not flags[t, f, :, h].all():
                    flags[t, f, refant, h] = False
    return delays, flags, err
