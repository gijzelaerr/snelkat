# SPDX-License-Identifier: MIT
"""A report on a KCROSS delay (issue #608). It changes no solution and cannot
stop a run: it warns and leaves a record.

Two delays are compared: the solved one, the peak of the cross-hand spectrum's
transform, and half the peak delay of the squared spectrum, which does not
depend on the sign of each channel. They disagree where the signal changes sign
in the band, as a calibrator's feed-frame U can, and the solve lands on a side
peak. They can also disagree while the solved delay is right: with little
signal, or where regularly spaced channels are missing, so that several delays
fit equally well. Agreement shows neither that the delay is accurate nor that
the sign is right.
"""

import sys
import warnings

import numpy as np

# Frozen on 2026-12-25 before a simulated test of 9,600 spectra.
DELAY_LIMIT_NS = 0.5


class KcrossDelayDoubt(UserWarning):
    """A KCROSS delay and that of the squared spectrum disagree."""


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
    the sign of each channel. None when it has no usable peak, when a value of
    the spectrum or a frequency is not finite, or when a frequency occurs
    twice."""
    s = np.asarray(spectrum, np.complex128)
    freq = np.asarray(freq, float)
    if not (np.isfinite(s).all() and np.isfinite(freq).all()):
        return None
    if not s.any() or len(np.unique(freq)) < len(freq):
        return None
    df = float(freq[1] - freq[0])
    with np.errstate(all="ignore"):
        delay, edge = _peak_delay(s**2, df)
    return None if edge or not np.isfinite(delay) else float(delay / 2)


def delay_check(spectrum, freq, delay_ns, ok):
    """Per interval `{"interval", "delay_ns", "squared_ns", "verdict"}`:
    `delay_ns` the solve's peak before `estimator: refined` refines it,
    `squared_ns` half the squared spectrum's peak delay (`squared_delay`), and
    `verdict` `passed`, `doubtful` (the two differ by at least
    `DELAY_LIMIT_NS`) or `undecided`: an unsolved interval, no usable delay, a
    spectrum or frequencies `squared_delay` refuses, or a delay beyond a quarter
    of the delay range, where the squared spectrum wraps. An interval that combines scans is judged as one, not
    scan by scan."""
    freq = np.asarray(freq, float)
    if len(freq) < 3:
        return []
    df = abs(float(freq[1] - freq[0]))
    limit = 0.25 / df * 1e9 if df > 0 else 0.0
    out = []
    for t in range(len(ok)):
        delay = float(delay_ns[t]) if ok[t] and np.isfinite(delay_ns[t]) else None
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
                "squared_ns": squared,
                "verdict": verdict,
            }
        )
    return out


def _some(items):
    return "; ".join(items[:6]) + ("; ..." if len(items) > 6 else "")


def delay_message(checks, field_id):
    """The warning for `delay_check`'s records, or None."""
    bad = [
        f"interval {c['interval']} {c['delay_ns']:+.3f} ns, half the squared "
        f"spectrum's {c['squared_ns']:+.3f} ns"
        for c in checks
        if c["verdict"] == "doubtful"
    ]
    if not bad:
        return None
    return (
        f"KCROSS field {field_id}: {len(bad)} delay(s), taken before any "
        f"refinement, disagree with half the peak delay of the squared spectrum: "
        f"{_some(bad)}. The cross-hand signal may change sign "
        "within the band, which can put the delay on a side peak; too little signal "
        "or regularly spaced missing channels can do it too, with a right delay. The "
        "solution is unchanged; look at the spectrum before using Stokes U and V "
        "(issue #608)"
    )


def report(checks, field_id):
    """Warn of `delay_check`'s disagreements. Where warnings are errors
    (`python -W error`) the text goes to stderr: a report must not fail a solve
    that worked."""
    message = delay_message(checks, field_id)
    if message is None:
        return
    try:
        warnings.warn(message, KcrossDelayDoubt, stacklevel=3)
    except KcrossDelayDoubt:
        print(f"snel: {message}", file=sys.stderr)
