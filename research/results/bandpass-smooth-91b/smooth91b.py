#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Issue #91, second attempt (research/bandpass-smooth-91b.md section 2): a
smoother whose stiffness follows each row's own noise.

`smooth_gains(gains, flags, nu, common)` on `(ntime, nchan, nant, 2)` arrays.
Research code."""

import warnings

import numpy as np

LOG_LAMBDA = np.arange(-3.0, 8.01, 0.5)


def common_shape(gains, flags):
    """Per interval and hand, the antennas' median of each row's amplitude over
    its own median amplitude: `(ntime, nchan, nhand)`, bridged linearly where
    no antenna has a solution."""
    amp = np.where(flags, np.nan, np.abs(gains)).astype(float)
    with warnings.catch_warnings():  # channels where every antenna is flagged
        warnings.simplefilter("ignore", RuntimeWarning)
        amp = amp / np.nanmedian(amp, axis=1, keepdims=True)
        shape = np.nanmedian(amp, axis=2)
    chan = np.arange(shape.shape[1])
    for t in range(shape.shape[0]):
        for h in range(shape.shape[2]):
            ok = np.isfinite(shape[t, :, h]) & (shape[t, :, h] > 0)
            if ok.sum() < 2:
                shape[t, :, h] = 1.0
            else:
                shape[t, :, h] = np.interp(chan, chan[ok], shape[t, ok, h])
    return shape


def delay(y, nu):
    """The delay of the row's strongest linear phase (zero-padded FFT peak)."""
    n = 16 * len(y)
    p = np.abs(np.fft.fft(y, n))
    return np.fft.fftfreq(n, nu[1] - nu[0])[int(np.argmax(p))]


def fit(y, ok, p):
    """Penalised least squares (second differences) of complex `y` on the
    channels `ok`, on every channel; the penalty weight by generalised
    cross-validation over `LOG_LAMBDA`. Returns the fit and log10 lambda."""
    n, m = len(y), int(ok.sum())
    w = ok.astype(float)
    rhs = np.where(ok, y, 0)
    best = (np.inf, None, None)
    for ll in LOG_LAMBDA:
        inv = np.linalg.inv(np.diag(w) + 10.0**ll * p + 1e-12 * np.eye(n))
        z = inv @ rhs
        dof = float(np.diag(inv) @ w)
        gcv = m * np.sum(np.abs(y[ok] - z[ok]) ** 2) / max(m - dof, 1e-9) ** 2
        if gcv < best[0]:
            best = (gcv, z, ll)
    return best[1], best[2]


def smooth_gains(gains, flags, nu, common):
    """New `(gains, flags, log10 lambda)`. Every channel from the first to the
    last unflagged one of a row gets the fit and is unflagged."""
    out, fl = gains.copy(), flags.copy()
    ntime, _, nant, nhand = gains.shape
    lam = np.full((ntime, nant, nhand), np.nan)
    shape = common_shape(gains, flags) if common else None
    pen = {}
    for t in range(ntime):
        for a in range(nant):
            for h in range(nhand):
                idx = np.flatnonzero(~flags[t, :, a, h])
                if idx.size < 8:
                    continue
                s = slice(idx[0], idx[-1] + 1)
                ok = ~flags[t, s, a, h]
                y = np.where(ok, gains[t, s, a, h], 0).astype(complex)
                ref = np.ones(len(y)) if shape is None else shape[t, s, h]
                ph = np.exp(2j * np.pi * delay(y, nu) * (nu[s] - nu[s][0]))
                y = y / (ref * ph)
                n = len(y)
                if n not in pen:
                    d = np.diff(np.eye(n), 2, axis=0)
                    pen[n] = d.T @ d
                z, lam[t, a, h] = fit(y, ok, pen[n])
                # Gaps: a straight line between the smoothed neighbours. The
                # fit itself continues their slopes and overshoots there.
                c = np.arange(n)
                z = np.interp(c, c[ok], z[ok].real) + 1j * np.interp(
                    c, c[ok], z[ok].imag
                )
                out[t, s, a, h] = (z * ref * ph).astype(gains.dtype)
                fl[t, s, a, h] = False
    return out, fl, lam
