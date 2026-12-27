# SPDX-License-Identifier: MIT
"""CASA's amplitude-only `gaincal` (`calmode='a'`, `solnorm`; issue #97,
research/polcal-target-97.md), CARACal's `Gxyamp`.

The data divided by the model are averaged over the channels and the whole
solution interval, also across scans, and the solve is on the amplitude of
that average. Where the gain phases differ between the scans of an interval,
the average loses amplitude, by another amount for each antenna and hand.
`loss` says how much, from the same averages kept per scan."""

import numpy as np

from . import cal_chunks, cal_gain, core_ms

PAIR = (0, 3)
# Above these the caller warns: Stokes I turned into Q, and the error of I, on
# the worst baseline (research/polcal-target-97.md section 3, item 3).
LEAKAGE_LIMIT = 1e-3
AMPLITUDE_LIMIT = 1e-2


def _scan_averages(fld, tb, *, nchan, budget, what):
    """The model-divided data of `fld` averaged over the channels and each
    scan of each interval: `(data, weights, flag, interval, scan group,
    antenna1, antenna2)`, the first three `(row, 2)`, and the row weights for
    the solution times. Read in chunks of whole scans within `budget`."""
    m = fld.meta
    _, group = np.unique(
        np.stack([tb, np.asarray(m["SCAN_NUMBER"], np.int64)]),
        axis=1,
        return_inverse=True,
    )
    group = group.ravel().astype(np.int64)
    interval = np.zeros(int(group.max()) + 1, np.int64)
    interval[group] = tb
    avg = cal_chunks.Average(
        group, m["ANTENNA1"], m["ANTENNA2"], fld.flag_row | fld.auto
    )
    chunks, block = cal_chunks.plan(
        avg.time_bin, nchan, 4, budget, per_channel=False, what=what, average=avg
    )
    data = np.zeros((len(avg), 2), np.complex128)
    weights = np.zeros((len(avg), 2))
    flag = np.ones((len(avg), 2), bool)
    row_w = np.zeros(len(tb))
    with core_ms.open_table(fld.ms) as reader:
        for chunk in chunks:
            arr = cal_chunks.load_averaged(
                reader, fld.rows, chunk, fld.cells, fld.prepare, block, avg
            )
            row_w[arr["src"]] = arr["row_w"]
            d, _, w, f = cal_gain.frequency_averaged(
                arr["data"], arr["model"], arr["weights"], arr["flag"]
            )
            data[chunk.pos] = d[:, 0, PAIR]
            weights[chunk.pos] = w[:, 0, PAIR]
            flag[chunk.pos] = f[:, 0, PAIR] | avg.flag_row[chunk.pos, None]
    weights[flag] = 0
    return (
        (data, weights, flag, interval[avg.time_bin], avg.time_bin,
         avg.antenna1, avg.antenna2),
        row_w,
    )  # fmt: skip


def _over_scans(data, weights, flag, interval, a1, a2, nant):
    """The weighted averages of the rows over each interval, per baseline."""
    key = (interval * nant + a1) * nant + a2
    uniq, at = np.unique(key, return_inverse=True)
    at = at.ravel()
    num = np.zeros((len(uniq), 2), np.complex128)
    den = np.zeros((len(uniq), 2))
    off = np.ones((len(uniq), 2), bool)
    np.add.at(num, at, weights * data)
    np.add.at(den, at, weights)
    np.logical_and.at(off, at, flag)
    num = np.where(den > 0, num / np.where(den > 0, den, 1), 0)
    pair = uniq % (nant * nant)
    return num, den, off, uniq // (nant * nant), pair // nant, pair % nant


def _solved(data, weights, flag, time_bin, a1, a2, *, minsnr, **opts):
    """`cal_gain`'s `ap` solve of `data` (row, 2) against a model of 1."""
    shape = (len(data), 1, 4)
    d, w = np.zeros(shape, np.complex64), np.zeros(shape, np.float32)
    f, one = np.zeros(shape, bool), np.zeros(shape, np.complex64)
    d[:, 0, PAIR], w[:, 0, PAIR], f[:, 0, PAIR] = data, weights, flag
    one[:, 0, PAIR] = 1
    kernel = ("minblperant", "casa_rules", "max_iterations", "stop_criterion",
              "stop_fraction")  # fmt: skip
    raw = cal_gain._kernel(
        d, one, w, f, flag.all(1), a1, a2, time_bin, freq_bin=None, calmode="ap",
        nant=opts["nant"], refants=opts["refants"], **{k: opts[k] for k in kernel},
    )  # fmt: skip
    return cal_gain._finish(raw, calmode="ap", minsnr=minsnr, **opts)


def _rms(amp):
    """`solnorm`'s one number: the rms over every unflagged solution."""
    return float(np.sqrt(np.nanmean(amp**2)))


def _errors(ratio, names):
    """What dividing the data by `ratio` (antenna, hand; NaN: no solution)
    does on each baseline: `|e_x - e_y| / 2` (Stokes I into Q) and
    `|e_x + e_y| / 2` (Stokes I), the largest of each, or None."""
    p, q = np.triu_indices(len(ratio), 1)
    e = 1 / (ratio[p] * ratio[q]) - 1
    ok = np.isfinite(e).all(1)
    if not ok.any():
        return None
    p, q, e = p[ok], q[ok], e[ok]
    out = {"baselines": int(ok.sum())}
    for key, v in (("i_to_q", e[:, 0] - e[:, 1]), ("i", e[:, 0] + e[:, 1])):
        v = np.abs(v) / 2
        k = int(np.argmax(v))
        out[key] = float(v[k])
        out[f"{key}_baseline"] = [names[p[k]], names[q[k]]]
    return out


def loss(rows, amp, solnorm, names, opts):
    """What the average over the scans costs the amplitudes `amp`
    (interval, antenna, hand; NaN flagged): every scan is solved for a phase
    per antenna and hand, turned by it, and averaged and solved again. None
    when no interval holds two scans. The interval with the largest error is
    recorded, with `ratio`, `amp` over the amplitudes so found, per antenna
    and hand."""
    data, weights, flag, interval, group, a1, a2 = rows
    nant = opts["nant"]
    scans = np.bincount(
        np.unique(np.stack([interval, group]), axis=1)[0], minlength=len(amp)
    )
    if (scans < 2).all():
        return None
    per_scan = _solved(data, weights, flag, group, a1, a2, minsnr=0.0, **opts)
    g = per_scan.gains[:, 0]
    good = ~per_scan.flags[:, 0] & (np.abs(g) > 0)
    unit = np.where(good, g / np.where(good, np.abs(g), 1), 0)
    turn = unit[group, a1] * np.conj(unit[group, a2])
    known = turn != 0
    used = ~flag & (weights > 0)
    seen = np.zeros(good.shape, bool)
    for a in (a1, a2):
        np.logical_or.at(seen, (group, a), used)
    d, w, f, tb, b1, b2 = _over_scans(
        data * np.conj(turn), np.where(known, weights, 0), flag | ~known,
        interval, a1, a2, nant,
    )  # fmt: skip
    turned = _solved(np.abs(d), w, f, tb, b1, b2, minsnr=0.0, **opts)
    other = np.full(amp.shape, np.nan)
    got = np.abs(turned.gains[:, 0]).astype(float)
    other[: len(got)] = np.where(turned.flags[:, 0], np.nan, got)
    both = np.isfinite(amp) & np.isfinite(other)
    ratio = np.where(both, amp / np.where(both, other, 1), np.nan)
    if solnorm and both.any():  # each table by the rms of all of its own solutions
        ratio = ratio * _rms(other) / _rms(amp)
    found = []
    for t in np.flatnonzero(scans >= 2):
        e = _errors(ratio[t], names)
        if e is not None:
            worst = max(e["i_to_q"] / LEAKAGE_LIMIT, e["i"] / AMPLITUDE_LIMIT)
            found.append((worst, int(t), e))
    several = (scans >= 2)[:, None, None]
    out = {
        "scans_without_phase": int((seen & ~good).sum()),
        # solutions of the table with nothing to compare them with
        "unchecked": int((several & np.isfinite(amp) & ~np.isfinite(other)).sum()),
    }
    if found:
        _, t, e = max(found, key=lambda v: v[0])
        out.update(e, interval=t, ratio={
            n: [None if not np.isfinite(v) else round(float(v), 6) for v in r]
            for n, r in zip(names, ratio[t])
        })  # fmt: skip
    return out


def warning(record, name):
    """The text for a `loss` record above a limit, or with solutions that
    could not be checked, or None."""
    if not record:
        return None
    if "i" not in record or (
        record["i_to_q"] <= LEAKAGE_LIMIT and record["i"] <= AMPLITUDE_LIMIT
    ):
        if not record.get("unchecked"):
            return None
        return (
            f"{name}: {record['unchecked']} amplitudes of calmode a average several "
            "scans, and what that costs them could not be measured: their antennas "
            "have too few baselines in single scans (issue #97)"
        )
    pair = "-".join
    return (
        f"{name}: the average over scans in calmode a gives other amplitudes than the "
        "scans with their phases removed: either it loses amplitude because the gain "
        "phases differ between the scans, or some antennas have a solution in one of "
        "the two only (too few baselines in single scans). The difference would turn "
        f"{record['i_to_q']:.2%} of Stokes I into Q on baseline "
        f"{pair(record['i_to_q_baseline'])} (limit {LEAKAGE_LIMIT:.1%}) and change "
        f"Stokes I by {record['i']:.2%} on {pair(record['i_baseline'])} (limit "
        f"{AMPLITUDE_LIMIT:.0%}). {record['unchecked']} solutions could not be "
        "compared. Against differing phases, pre-apply a Gpol term with calmode: p, "
        "one solution per scan and the same model (issue #97)"
    )


def solve_field(fld, tb, *, nchan, budget, what, solnorm, names, minsnr, **opts):
    """The `calmode='a'` solve of `fld` (`cal_gain._Field`, `model_divided`)
    with interval index `tb`: `(GainSolution, row weights)`. The gains have
    phase 0. `solnorm` divides them by one rms over every antenna, hand and
    interval; SNR and errors stay those of the solve, as CASA leaves them."""
    rows, row_w = _scan_averages(fld, tb, nchan=nchan, budget=budget, what=what)
    data, weights, flag, interval, _, a1, a2 = rows
    d, w, f, t, b1, b2 = _over_scans(
        data, weights, flag, interval, a1, a2, opts["nant"]
    )
    sol = _solved(np.abs(d), w, f, t, b1, b2, minsnr=minsnr, **opts)
    amp = np.abs(sol.gains[:, 0]).astype(float)
    amp = np.where(sol.flags[:, 0], np.nan, amp)
    record = loss(rows, amp, solnorm, names, opts)
    sol.gains = np.abs(sol.gains).astype(sol.gains.dtype)
    sol.settings["calmode"] = "a"
    if solnorm and np.isfinite(amp).any():
        norm = _rms(amp)
        sol.gains = sol.gains / norm
        sol.settings["solnorm"] = norm
    if record is not None:
        sol.settings["scan_phase_loss"] = record
    return sol, row_w
