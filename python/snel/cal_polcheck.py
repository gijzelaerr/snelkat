# SPDX-License-Identifier: MIT
"""Two reports on the cross-hand solves of a polarised calibrator (issue #608).
Neither changes a solution: they warn and leave a record.

- `delay_check`: is a KCROSS delay a side peak? Where the calibrator's
  feed-frame U changes sign in the band, the two parts of the cross-hand
  spectrum cancel at the true delay and the solve can land a nanosecond away.
  The square of the spectrum has no such sign, so half the delay of the squared
  spectrum should agree with the solved one.
- `branch_check`: does Xf have the calibrator's sign? V = 0 leaves Xf open to
  half a turn, and the closed form takes the sign of the model's feed-frame U.
  Where the true angle has turned away from the model's (3C 286 and 3C 138 at
  UHF, with a few rad/m^2 of ionosphere), U and V of the target get the wrong
  sign. The check fits the published angle plus one rotation measure per scan to
  the scan's cross-hand spectrum, both signs, and compares the sign of U it finds
  with the one the solved Xf gives. `delay_check` cannot see such a reversal,
  and neither can `snel.cal_pol.XfBranchJump` when it covers the whole band.
"""

import numpy as np

# Frozen on 2026-12-25 before a simulated test of 9,600 spectra.
DELAY_LIMIT_NS = 0.5

C = 299792458.0
RM_GRID = np.linspace(-12.0, 6.0, 361)  # rad/m^2: MeerKAT sees about -8 to +1
MATCH_DEG = 10.0 / 3600.0
BIN_HZ = 4e6
MIN_BINS = 12
POSITIONS = {  # ICRS, degrees
    "3C286": (202.784533, 30.509155),
    "3C138": (80.291192, 16.639459),
}
# Where the published angle and fraction used below both hold. 3C 286's fitted
# fraction falls under the 2 % Perley et al. (2026) see at 540 MHz.
VALID_HZ = {"3C286": (0.57e9, 12e9), "3C138": (0.57e9, 1.95e9)}
# MeerKAT's bands without their edges: (band, part used).
BANDS_HZ = (
    ((0.54e9, 1.09e9), (0.580e9, 1.020e9)),
    ((0.85e9, 1.72e9), (0.870e9, 1.650e9)),
)
# 3C 138's fraction, Perley and Butler (2013, arXiv:1302.6662), Table 3. No
# number is published below 1.05 GHz, so the fraction at 544 MHz is fitted
# between these multiples of the 1.05 GHz one.
P_3C138 = ((1.050e9, 0.056), (1.450e9, 0.075), (1.640e9, 0.084), (1.950e9, 0.090))
P_LOW_3C138 = np.linspace(0.2, 1.2, 11)

MIN_MODEL_U = 0.3  # rms feed-frame U of the model over its polarised flux
MIN_EXPLAINED = 0.95
MAX_OTHER_SIGN = 0.90
SIZE_RANGE = (0.5, 1.5)
MIN_U = 0.1  # of the median |U|: closer to a turn the sign is not judged
PASS_FRACTION = 0.02
WRONG_FRACTION = 0.80


class KcrossDelayDoubt(UserWarning):
    """A KCROSS delay that the squared spectrum does not support."""


class XfBranchDoubt(UserWarning):
    """Xf channels whose sign disagrees with the calibrator's known angle."""


# -- the delay ----------------------------------------------------------------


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
    `DELAY_LIMIT_NS`) or `undecided`. Beyond a quarter of the delay range
    the squared spectrum wraps, so nothing is said there."""
    freq = np.asarray(freq, float)
    if len(freq) < 3:
        return []
    limit = 0.25 / abs(freq[1] - freq[0]) * 1e9
    out = []
    for t in np.flatnonzero(ok):
        delay = float(delay_ns[t])
        squared = squared_delay(spectrum[t], freq)
        if squared is None or abs(delay) >= limit:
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


# -- the calibrators ----------------------------------------------------------


def calibrator_at(ra_deg, dec_deg):
    """`3C286` or `3C138` when the position is within 10 arcsec of it, else
    None."""
    for name, (ra, dec) in POSITIONS.items():
        dra = (ra_deg - ra + 180.0) % 360.0 - 180.0
        if np.hypot(dra * np.cos(np.radians(dec)), dec_deg - dec) <= MATCH_DEG:
            return name
    return None


def intrinsic_angle(source, freq):
    """The calibrator's polarisation angle (rad) without Faraday rotation:
    Perley et al. (2026), arXiv:2603.09001, equations 9 to 12."""
    x = np.log10(np.asarray(freq, float) / 1e9)
    low, high = {
        "3C286": ((26.0, 57.0, 615.0, 3790.0), (26.1, 17.1, -16.1, 5.75)),
        "3C138": (
            (-21.9, 71.1, -1435.0, -11110.0, -23190.0),
            (-22.0, 95.4, -340.0, 534.0, -308.0),
        ),
    }[source]
    poly = np.polynomial.polynomial.polyval
    return np.radians(np.where(x < 0, poly(x, low), poly(x, high)))


def polarised_fractions(source, freq):
    """The candidate polarised fractions, `(candidate, chan)`. 3C 286: Hugo
    and Perley (2024), doi:10.48479/bqk7-aw53, one candidate. 3C 138: see
    `P_3C138`; one candidate per `P_LOW_3C138` when channels lie below
    1.05 GHz."""
    freq = np.asarray(freq, float)
    if source == "3C286":
        l2 = (C / freq) ** 2
        lg = np.log10(l2)
        p = np.where(
            freq >= 1.1e9,
            0.080 - 0.053 * l2 - 0.015 * lg,
            0.029 - 0.172 * l2 - 0.067 * lg,
        )
        return p[None]
    nu, p = np.array(P_3C138).T
    lows = P_LOW_3C138 if freq.min() < nu[0] else (1.0,)
    return np.array(
        [np.interp(freq, np.r_[0.544e9, nu], np.r_[k * p[0], p]) for k in lows]
    )


# -- the branch ---------------------------------------------------------------


def _usable(source, freq):
    lo, hi = VALID_HZ[source]
    for (b0, b1), (u0, u1) in BANDS_HZ:
        if freq.min() >= b0 and freq.max() <= b1:
            lo, hi = max(lo, u0), min(hi, u1)
            break
    return (freq >= lo) & (freq <= hi)


def _binned(index, n, values):
    if np.iscomplexobj(values):
        return _binned(index, n, values.real) + 1j * _binned(index, n, values.imag)
    return np.bincount(index, values, n) / np.bincount(index, minlength=n)


def branch_check(source, spectrum, x, ok, freq, angles, q_model, u_model):
    """One scan's check, a dict with `verdict` and what it rests on.

    `spectrum` (chan): the scan's mean of data over model of the cross hands
    (`(XY, conj(YX))`, weights `w |model|^2`, KCROSS's normalised spectrum)
    before Xf; 0 where there are no data. `x`, `ok` (chan): the solved Xf.
    `angles`: the feed angle (parallactic plus receptor, rad) at each time.
    `q_model`, `u_model` (chan): the solve's model, fractional, on the sky.

    Verdicts: `undecided` (too few channels, the calibrator near the feed axis,
    or both signs fit), `model_failure` (neither sign fits, or the size is
    wrong), `passed`, `wrong_branch` (at least `WRONG_FRACTION` of the judged
    bins have the wrong sign) and `mixed` (some have)."""
    freq = np.asarray(freq, float)
    s = np.asarray(spectrum, np.complex128)
    a = np.asarray(angles, float).ravel()[:, None]
    c2, s2 = np.cos(2 * a), np.sin(2 * a)
    m = u_model * c2 - q_model * s2  # (time, chan): the model's feed-frame U
    power = np.sum(m * m, axis=0)
    use = np.isfinite(s) & (s != 0) & np.asarray(ok, bool) & (power > 0)
    use &= _usable(source, freq)
    out = {"source": source, "verdict": "undecided"}
    which = np.floor((freq[use] - freq.min()) / BIN_HZ).astype(int)
    if len(np.unique(which)) < MIN_BINS:
        return {**out, "reason": "too few channels"}
    pol = np.hypot(q_model, u_model)[use]
    level = float(np.sqrt(np.mean(power[use]) / len(a) / np.mean(pol**2)))
    out["model_u"] = round(level, 3)
    if level < MIN_MODEL_U:
        return {**out, "reason": "the calibrator is near the feed axis"}
    f = freq[use]
    tau = squared_delay(np.where(use, s, 0), freq)
    if tau is None:
        return {**out, "reason": "no delay"}
    turned = s[use] * np.exp(-2j * np.pi * tau * 1e-9 * (f - f.mean()))
    v = (turned * np.exp(-0.5j * np.angle(np.sum(turned**2)))).real

    _, index = np.unique(which, return_inverse=True)
    n = int(index.max()) + 1
    y = _binned(index, n, v)
    # U at time t is p sin(2 chi - 2 a): its two sums over time per channel.
    cos_sum = (np.sum(m * c2, axis=0) / np.where(power > 0, power, 1))[use]
    sin_sum = (np.sum(m * s2, axis=0) / np.where(power > 0, power, 1))[use]
    chi = intrinsic_angle(source, f) + RM_GRID[:, None] * (C / f) ** 2
    shape = np.sin(2 * chi) * cos_sum - np.cos(2 * chi) * sin_sum
    best = {}
    for p in polarised_fractions(source, f):
        for rm, row in zip(RM_GRID, shape * p):
            e = _binned(index, n, row)
            size = float(np.sum(e * y) / np.sum(e * e))
            good = 1 - float(np.sum((y - size * e) ** 2) / np.sum(y * y))
            sign = size > 0
            if sign not in best or good > best[sign][0]:
                best[sign] = (good, float(rm), abs(size), e)
    ranked = sorted(best.values(), key=lambda b: -b[0])
    good, rm, size, e = ranked[0]
    other = ranked[1][0] if len(ranked) > 1 else -1.0
    centre = _binned(index, n, f) / 1e6
    out.update(
        rm=round(rm, 2),
        explained=round(good, 4),
        other_sign_explained=round(max(other, -1.0), 4),
        size=round(size, 3),
        turns_mhz=[
            round(float((centre[i] + centre[i + 1]) / 2), 1)
            for i in np.flatnonzero(np.diff(np.sign(e)))
        ],
    )
    if other > MAX_OTHER_SIGN:
        return {**out, "reason": "both signs fit"}
    if good < MIN_EXPLAINED or not SIZE_RANGE[0] <= size <= SIZE_RANGE[1]:
        return {**out, "verdict": "model_failure"}
    solved = _binned(index, n, (s * np.conj(x))[use]).real
    judged = np.abs(e) > MIN_U * np.median(np.abs(e))
    wrong = judged & (np.sign(solved) != np.sign(e))
    share = float(wrong.sum() / judged.sum())
    out["wrong_fraction"] = round(share, 4)
    if share <= PASS_FRACTION:
        return {**out, "verdict": "passed"}
    at = centre[wrong]
    return {
        **out,
        "verdict": "wrong_branch" if share >= WRONG_FRACTION else "mixed",
        "wrong_mhz": [round(float(at.min()), 1), round(float(at.max()), 1)],
    }


def branch_message(checks, field_id):
    """The warning for `branch_check`'s records, or None."""
    bad = [
        f"scan {c['scan']} {c['wrong_mhz'][0]:.0f}-{c['wrong_mhz'][1]:.0f} MHz "
        f"({100 * c['wrong_fraction']:.0f} % of the band, RM {c['rm']:+.1f} rad/m2)"
        for c in checks
        if c["verdict"] in ("wrong_branch", "mixed")
    ]
    if not bad:
        return None
    source = checks[0]["source"]
    return (
        f"Xf field {field_id}: the cross-hand phase looks half a turn off when "
        f"compared with {source}'s published polarisation angle: {_some(bad)}. "
        "Applied to a target it flips the sign of Stokes U and V there. The "
        "solution is unchanged (issue #608)"
    )


def sky_model(vis):
    """`(q, u)` per channel of a model row `(chan, 4)` in linear hands, or
    None without Stokes I."""
    vis = np.asarray(vis, np.complex128)
    i = (vis[:, 0] + vis[:, 3]).real / 2
    if not np.all(np.isfinite(vis)) or np.any(i <= 0):
        return None
    q = (vis[:, 0] - vis[:, 3]).real / 2 / i
    u = (vis[:, 1] + vis[:, 2]).real / 2 / i
    return q, u
