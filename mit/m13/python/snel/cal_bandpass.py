# SPDX-License-Identifier: MIT
"""Channel solutions for the B Jones term and repair of short spectral gaps."""

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from snel import cal_gain, cal_select, core_ms, core_writeback
from snel import solver_flags as flagging
from snel.formats import caltable
from stub import native
from stub.gain import _Field, _solve_gain_field


@dataclass
class BandpassSolution:
    """Solution cubes use time, channel, antenna, hand order.

    The filled mask records the repair. Diagnostics describe the original fit.
    """

    gains: np.ndarray
    flags: np.ndarray
    snr: np.ndarray
    err: np.ndarray
    filled: np.ndarray
    iterations: int
    converged_fraction: float
    refant_used: np.ndarray
    used_alternate_refant: bool
    kernel_flags: np.ndarray
    settings: dict = field(default_factory=dict)


def fill_gaps(gains, flags, maxgap):
    """Interpolate bounded runs in channel order, up to maxgap inclusive.

    A positive limit operates on the packed gain buffer in place if the
    caller supplied that layout. Both returned arrays are independent.
    """
    limit = int(maxgap)
    if isinstance(maxgap, bool) or limit != maxgap or limit < 0:
        raise ValueError(
            f"fillgaps must be a whole number of channels >= 0, not {maxgap!r}"
        )
    z = np.asarray(gains, dtype=np.complex64)
    bad = np.asarray(flags, dtype=bool)
    if z.ndim != 4:
        raise ValueError(
            "bandpass fillgaps: gains must be (time, channel, antenna, hand), "
            f"not shape {z.shape}"
        )
    if bad.shape != z.shape:
        raise ValueError(
            f"bandpass fillgaps: flags have shape {bad.shape}, the gains {z.shape}"
        )

    t, c, a, h = z.shape
    packed = np.ascontiguousarray(z.swapaxes(1, 2))
    mask = bad.swapaxes(1, 2).astype(np.uint8, order="C")
    if limit:
        native.cal_bandpass_fill_gaps(t * a, c, h, limit, packed.view(np.float32), mask)
    return packed.swapaxes(1, 2).copy(), mask.swapaxes(1, 2).view(bool)


def filled_channels(table, filled=None):
    """Channels missing in any partially valid spectrum, plus known repairs."""
    bad = np.asarray(table.flags, dtype=bool)
    present = ~bad.all(axis=1, keepdims=True)
    missing = (present & bad).any(axis=(0, 2))
    return missing if filled is None else missing | np.asarray(filled, dtype=bool)


def _finish(fit, limit):
    gains = np.asarray(fit.gains, dtype=np.complex64)
    flags = fit.flags
    # Outside CASA mode only the integer setting is recorded.
    if fit.settings["casa_rules"] and limit > 0:
        gains, flags = fill_gaps(gains, flags, limit)
    return BandpassSolution(
        gains,
        flags,
        np.asarray(fit.snr, dtype=np.float32),
        np.asarray(fit.err, dtype=np.float32),
        fit.flags & ~flags,
        fit.iterations,
        fit.converged_fraction,
        fit.refant_used,
        fit.used_alternate_refant,
        fit.kernel_flags,
        dict(fit.settings, fillgaps=int(limit), term="B"),
    )


def solve(
    data,
    model,
    weights,
    flag,
    flag_row,
    antenna1,
    antenna2,
    time_bin,
    *,
    nant,
    refant=0,
    refantmode="flex",
    minsnr=3.0,
    minblperant=4,
    fillgaps=0,
    positions=None,
    casa_rules=True,
    max_iterations=50,
    stop_criterion=1e-7,
    stop_fraction=0.99,
):
    """Fit a separate complex gain for each channel and parallel hand."""
    fit = cal_gain.solve(
        data,
        model,
        weights,
        flag,
        flag_row,
        antenna1,
        antenna2,
        time_bin,
        nant=nant,
        freq_bin=np.arange(np.shape(data)[1]),
        calmode="ap",
        refant=refant,
        refantmode=refantmode,
        minsnr=minsnr,
        minblperant=minblperant,
        positions=positions,
        casa_rules=casa_rules,
        max_iterations=max_iterations,
        stop_criterion=stop_criterion,
        stop_fraction=stop_fraction,
    )
    return _finish(fit, fillgaps)


def to_caltable(sol, times, intervals, scans, *, field_id, ms, spw=0):
    """Write one row per antenna for each interval, with the full spectral axis."""
    nt, nc, na, nh = sol.gains.shape
    table = caltable.from_gains(
        "B",
        times,
        range(na),
        sol.gains.swapaxes(1, 2),
        sol.flags.swapaxes(1, 2),
        subtables=caltable.subtables_from_ms(ms, single_channel=False),
        field_id=field_id,
        spw=spw,
        ms_name=Path(ms).name,
    )
    for key, values in (
        ("ANTENNA2", sol.refant_used),
        ("INTERVAL", intervals),
        ("SCAN_NUMBER", scans),
    ):
        table.main[key] = np.repeat(values, na).tolist()
    for key, values in (("PARAMERR", sol.err), ("SNR", sol.snr)):
        table.main[key] = list(values.swapaxes(1, 2).reshape(nt * na, nc, nh))
    return table


def table_solutions(table, nant):
    """Read rows in input order, so the last observation of each key wins."""
    times, index = np.unique(table.main["TIME"], return_inverse=True)
    params = table.params
    shape = (len(times), params.shape[1], nant, params.shape[2])
    gains = np.ones(shape, np.complex64)
    flags = np.ones(shape, bool)
    snr = np.zeros(shape, np.float32)
    refs = np.empty(len(times), np.int64)
    bad, quality = table.flags, table.snr
    for i, (t, ant) in enumerate(zip(index, table.main["ANTENNA1"], strict=True)):
        gains[t, :, ant] = params[i]
        flags[t, :, ant] = bad[i]
        snr[t, :, ant] = quality[i]
        refs[t] = table.main["ANTENNA2"][i]
    return times, gains, flags, snr, refs


def _rows(ms, field_id, scan):
    with core_ms.open_table(ms) as reader:
        keep = reader.getcol("FIELD_ID") == field_id
    if scan is not None:
        selection = (
            scan
            if isinstance(scan, cal_select.RowSelection)
            else cal_select.RowSelection(scan)
        )
        keep = selection.keep(ms, keep)
    rows = np.flatnonzero(keep)
    if not rows.size:
        raise ValueError(f"no rows of field {field_id}")
    return rows


def bandpass(
    ms,
    *,
    field_id=0,
    solint="inf",
    combine="scan",
    refant=0,
    refantmode="flex",
    minsnr=3.0,
    minblperant=4,
    fillgaps=0,
    uvrange="",
    gaintable=(),
    interp="linear",
    data_column="DATA",
    model_column="MODEL_DATA",
    model=None,
    weight_column="WEIGHT_SPECTRUM",
    casa_rules=True,
    max_iterations=50,
    stop_criterion=1e-7,
    stop_fraction=0.99,
    scan=None,
    budget=None,
    average_time=False,
    model_divided=False,
    solver_flags=None,
):
    """Solve B on selected MeasurementSet rows and return table, solution and labels."""
    ms = Path(ms)
    rows = _rows(ms, field_id, scan)
    with core_ms.open_table(ms / "ANTENNA") as reader:
        names = list(reader.getcol("NAME"))
        positions = reader.getcol("POSITION")
    refs = [
        names.index(r) if isinstance(r, str) else int(r) for r in np.atleast_1d(refant)
    ]
    with core_ms.open_table(ms / "SPECTRAL_WINDOW") as reader:
        freq = np.asarray(reader.getcol("CHAN_FREQ")[0], dtype=np.float64)

    tables = [
        t if isinstance(t, caltable.CalTable) else caltable.read(t) for t in gaintable
    ]
    weights = core_writeback.solve_column(
        ms, "SIGMA_SPECTRUM" if tables else weight_column
    )
    # One field owns the prepared K/G terms across every slice and re-solve.
    fld = _Field(
        ms,
        rows,
        data_column=data_column,
        model=model,
        model_column=model_column,
        weight_column=None if tables else weights,
        sigma_column=weights if tables else "SIGMA",
        tables=tables,
        interp=interp,
        nant=len(names),
        field_id=field_id,
        solved="B",
        freq=freq,
        uvrange=uvrange,
    )
    # Field preparation divides after the priors, including for unaveraged
    # solves. The residual flag pass can disable it independently.
    fld.model_divided = model_divided
    meta = fld.meta
    tb, labels = cal_gain.solint_bins(
        meta["TIME"], meta["SCAN_NUMBER"], meta["FIELD_ID"], solint, combine
    )

    def fit():
        return _solve_gain_field(
            fld,
            tb,
            nchan=len(freq),
            per_channel=True,
            budget=budget,
            what="bandpass",
            average=average_time,
            nant=len(names),
            calmode="ap",
            refant=refs,
            refantmode=refantmode,
            minsnr=minsnr,
            minblperant=minblperant,
            positions=positions,
            casa_rules=casa_rules,
            max_iterations=max_iterations,
            stop_criterion=stop_criterion,
            stop_fraction=stop_fraction,
        )

    info = {"rows": len(rows), "intervals": labels, "time_bin": tb, "frequency": freq}
    result, row_w = fit()
    if solver_flags is not None:
        result, row_w, info["solver_flags"] = flagging.rounds(
            fld,
            tb,
            result,
            solver_flags["cfg"],
            solver_flags["write"],
            fit,
            extra=row_w,
        )
    # The gain solver controls the global stop and assembles the entire
    # spectrum. An interior run may straddle one or more chunk boundaries.
    sol = _finish(result, fillgaps)
    if sol.flags.all():
        raise cal_gain.NoSolutions(
            f"bandpass wrote no solutions for field {field_id} (every solution flagged)"
        )
    sol.settings.update(
        weights=weights, uvrange=uvrange, solint=solint, combine=combine
    )
    times, intervals = cal_gain.times_from_row_weights(
        meta["TIME"], tb, row_w, len(labels)
    )
    first = np.unique(tb, return_index=True)[1]
    scans = meta["SCAN_NUMBER"][first]
    table = to_caltable(sol, times, intervals, scans, field_id=field_id, ms=ms)
    return table, sol, info
