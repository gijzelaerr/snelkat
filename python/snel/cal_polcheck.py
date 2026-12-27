# SPDX-License-Identifier: MIT
"""A report on a KCROSS delay (issue #608). It changes no solution: it warns
and leaves a record.

Where the calibrator's feed-frame U changes sign in the band, the two parts of
the cross-hand spectrum cancel at the true delay and the solve can land a
nanosecond away. The square of the spectrum has no such sign, so half the delay
of the squared spectrum should agree with the solved one. A band that is
reversed as a whole passes: its delay is right.
"""

import numpy as np

# Frozen on 2026-12-25 before a simulated test of 9,600 spectra.
DELAY_LIMIT_NS = 0.5


class KcrossDelayDoubt(UserWarning):
    """A KCROSS delay that the squared spectrum does not support."""


def _peak_delay(s, df):
    """`(delay in ns, on an end bin)` as `crosshand.rs`'s `fft_peak_delay`."""
    n = 8 * len(s)
    amp = np.abs(np.fft.fftshift(np.fft.fft(s, n)))
    i = int(np.argmax(amp))
    if i in (0, n - 1):
        return (i - n // 2) / n / df * 1e9, True
    a, b, c = amp[i - 1 : i + 2]
    curve = a - 2 * b + c
    at = i + (0.5 - (c - b) / curve if curve != 0 else 0.0)
    return (at - n // 2) / n / df * 1e9, False


def squared_delay(spectrum, freq):
    """Half the peak delay (ns) of the squared spectrum: a delay blind to
    the sign of each channel. None when it has no usable peak."""
    s = np.asarray(spectrum, np.complex128)
    s = np.where(np.isfinite(s), s, 0)
    if not np.any(s):
        return None
    delay, edge = _peak_delay(s**2, float(freq[1] - freq[0]))
    return None if edge else delay / 2


def delay_check(spectrum, freq, delay_ns, ok):
    """Per interval `{"interval", "delay_ns", "squared_ns", "verdict"}` with
    `verdict` `passed`, `doubtful` (the two differ by at least
    `DELAY_LIMIT_NS`) or `undecided`: an unsolved interval, or a delay beyond a
    quarter of the delay range, where the squared spectrum wraps. An interval
    that combines scans is judged as one, not scan by scan."""
    freq = np.asarray(freq, float)
    if len(freq) < 3:
        return []
    limit = 0.25 / abs(freq[1] - freq[0]) * 1e9
    out = []
    for t in range(len(ok)):
        delay = float(delay_ns[t]) if ok[t] else None
        squared = squared_delay(spectrum[t], freq)
        if delay is None or squared is None or abs(delay) >= limit:
            verdict = "undecided"
        elif abs(delay - squared) >= DELAY_LIMIT_NS:
            verdict = "doubtful"
        else:
            verdict = "passed"
        out.append(
            {
                "interval": int(t),
                "delay_ns": delay,
                "squared_ns": None if squared is None else float(squared),
                "verdict": verdict,
            }
        )
    return out


def _some(items):
    return "; ".join(items[:6]) + ("; ..." if len(items) > 6 else "")


def delay_message(checks, field_id):
    """The warning for `delay_check`'s records, or None."""
    bad = [
        f"interval {c['interval']} {c['delay_ns']:+.3f} ns, squared spectrum "
        f"{c['squared_ns']:+.3f} ns"
        for c in checks
        if c["verdict"] == "doubtful"
    ]
    if not bad:
        return None
    return (
        f"KCROSS field {field_id}: {len(bad)} delay(s) may be wrong: "
        f"{_some(bad)}. Either the cross-hand signal changes sign within the band "
        "and the delay is a side peak, or there is too little signal. The "
        "solution is unchanged; check it before using Stokes U and V (issue #608)"
    )
