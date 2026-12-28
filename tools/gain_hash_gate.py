# SPDX-License-Identifier: MIT
"""Calibration table hashes (#104) and the archived C-stream gate.

    python tools/gain_hash_gate.py --tables [--threads N] [--json]

With --tables, solve small simulated MSs from this checkout (default four threads).
Hash the written CASA tables, flux records, applied MS columns and Sd's
decoded gain store and delay arrays. Check phase wrapping against analytic values.
This mode never consults the archive. CI runs it via tests/test_gain_hash_gate.py.
After an intentional change, review --json's hashes against tests/data/gain-hashes.json.
All platforms and thread counts must reproduce the common hashes.

Without --tables, run the archived `complex` solves (C1 section 4, rule 2).

Task C2a (research/c2a-gain.md). Recomputes, through the unchanged
`core.solve_complex` path, the three archived results every calibration-stream
merge must leave as they are:

- `4ed2aa89...`: core K `original` on the LUNO four-station slice (seed-7
  split, `solve_flags(state, 0)`, grid 2 x 32, 50 iterations), the loader of
  `examples/run_l5_solver_study.py load slice`;
- `7b370c13...`: L5's D on the fixture clean case (archived solve flags, grid
  2 x 32, 50 iterations), `load fixture` of the same script;
- core phase 2 on LUNO (`outputs/core-phase2-inputs-20261029-01/arrays.npz`):
  50 iterations and converged fraction 0.9833234067897558, gain flags equal to
  QuartiCal 0.2.7's archived `gain_flags.npy` (research/core-phase2.md, criteria
  1 and 3; the rank survey, criterion 6, is not replayed here).

The archived inputs are ignored files of the main checkout. They are looked up
in `$SNEL_ARCHIVE_OUTPUTS`, then `<checkout>/outputs`, then
`~/Github/rang/outputs` (a worktree has no `outputs/` of its own). Missing
inputs fail the gate unless `SNEL_GAIN_HASHES=optional` is set, for hosts that
do not hold the archive; the output says which. Exit 0 only on equality.

    .venv/bin/python tools/gain_hash_gate.py [--json]
"""

import argparse
import json
import os
import sys
import tempfile
import time
from hashlib import sha256
from pathlib import Path

THREADS = 4
if __name__ == "__main__" and "--tables" in sys.argv:
    # Before NumPy or the extension initialises a pool, even under pytest-xdist.
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tables", action="store_true")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--threads", type=int, default=THREADS)
    THREADS = parser.parse_args().threads
    if THREADS < 1:
        parser.error("--threads must be positive")
    for key in (
        "RAYON_NUM_THREADS",
        "OPENBLAS_NUM_THREADS",
        "OMP_NUM_THREADS",
        "MKL_NUM_THREADS",
    ):
        os.environ[key] = str(THREADS)

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "tests/data/gain-hashes.json"
EXPECTED = {
    "slice_original": "4ed2aa89a68aad5bce6f48a62da4071f948502e043c302812ceda094440d4aa8",
    "fixture_D": "7b370c13c40170882ce44dac5e65cf387b7712a61a843f66033bfe161eb9e933",
}
LUNO_CONVERGED = 0.9833234067897558
LUNO_ITERATIONS = 50
SPLIT = {"train": 94047, "validation": 11742, "test": 11767}
GRID = (2, 32)
FIXTURE = "tv-response-wsl-20261029-01/clean"
SUPPORT = "luno-support-20261029-01/slice"
SOLVE_INPUTS = "luno-solve-20261029-02/inputs"
LUNO_ARRAYS = "core-phase2-inputs-20261029-01/arrays.npz"
LUNO_SOLVE = "luno-solve-20261029-02/solve"
NEEDED = (
    f"{FIXTURE}/state.npz",
    f"{FIXTURE}/backups/clean-t2-f32-solve.npz",
    f"{FIXTURE}/trials/clean-t2-f32/diagnostics.npz",
    SUPPORT,
    SOLVE_INPUTS,
    LUNO_ARRAYS,
    f"{LUNO_SOLVE}/gain_flags.npy",
)


def archive_root():
    """The first outputs directory that holds every archived input, or None."""
    candidates = []
    if os.environ.get("SNEL_ARCHIVE_OUTPUTS"):
        candidates.append(Path(os.environ["SNEL_ARCHIVE_OUTPUTS"]))
    candidates += [ROOT / "outputs", Path.home() / "Github/rang/outputs"]
    for root in candidates:
        if all((root / rel).exists() for rel in NEEDED):
            return root
    return None


def digest(array):
    return sha256(np.ascontiguousarray(array).tobytes()).hexdigest()


def solve(problem):
    from snel import core_solver_study as study

    return study.solve(problem, "", max_iterations=50)


def fixture(root):
    from snel import core_solver_study as study

    base = root / FIXTURE
    with np.load(base / "state.npz") as z:
        s = {k: z[k] for k in z.files}
    with np.load(base / "backups/clean-t2-f32-solve.npz") as z:
        flag, flag_row = z["FLAG"], z["FLAG_ROW"]
    with np.load(base / "trials/clean-t2-f32/diagnostics.npz") as z:
        d = {k: z[k] for k in ("gains", "gain_times", "gain_frequencies")}
    integration = np.unique(s["times"], return_inverse=True)[1]
    tb, fb = integration // GRID[0], np.arange(s["data"].shape[1]) // GRID[1]
    problem = study.problem_from_state(
        s,
        flag,
        flag_row,
        tb,
        fb,
        d["gain_times"],
        d["gain_frequencies"],
        d["gains"].shape[2],
    )
    return digest(solve(problem)["gains"])


def slice_original(root):
    from snel import core_campaign_array as cca
    from snel import core_solver_study as study
    from snel.core_workflow import gain_grid, solve_flags

    roots = (root / SUPPORT, root / SOLVE_INPUTS)
    arrays, rows, _ = cca.decode_inputs(range(4), roots=roots)
    extra = cca.decode_extra(rows, roots=roots)
    state = cca.build_state(arrays, extra, 4)
    counts = {k: int(np.count_nonzero(state[k])) for k in SPLIT}
    if counts != SPLIT:
        raise RuntimeError(f"split counts {counts} differ from the archive {SPLIT}")
    flags, frows = solve_flags(state, np.zeros_like(state["train"]))
    time_map, freq_map, gt, gf = gain_grid(state, *GRID)
    problem = study.problem_from_state(
        state, flags, frows, time_map, freq_map, gt, gf, 4
    )
    return digest(solve(problem)["gains"])


def luno_phase2(root):
    from snel import core

    with np.load(root / LUNO_ARRAYS) as z:
        a = {k: z[k] for k in z.files}
    qc_flagged = np.load(root / LUNO_SOLVE / "gain_flags.npy") != 0
    nt, nf, na = qc_flagged.shape[:3]
    integration = np.unique(a["TIME"], return_inverse=True)[1]
    tb, fb = integration // GRID[0], np.arange(a["DATA"].shape[1]) // GRID[1]
    rust = core.solve_complex(
        a["DATA"],
        a["WEIGHT_SPECTRUM"],
        a["FLAG"],
        a["FLAG_ROW"],
        a["ANTENNA1"],
        a["ANTENNA2"],
        tb,
        fb,
        ntime_bins=nt,
        nfreq_bins=nf,
        nant=na,
        model=a["MODEL_DATA"],
    )
    flags_equal = bool(
        np.array_equal((rust.flags != 0).reshape(qc_flagged.shape), qc_flagged)
    )
    return {
        "iterations": int(rust.iterations),
        "converged_fraction": float(rust.converged_fraction),
        "gain_flags_equal_quartical": flags_equal,
    }


def fixture_ms(path, rows, nchan, names, positions, fields):
    """W1's seeded baselines, noise, flags and weights, with named antennas and fields."""
    from snel import core_ms_write

    if str(ROOT / "examples") not in sys.path:
        sys.path.insert(0, str(ROOT / "examples"))
    from w1_writeback import make_ms

    nant = len(names)
    ms = make_ms(path, rows, nchan, nant=nant, seed=104)
    with core_ms_write.open_table(ms / "ANTENNA", readonly=False) as t:
        t.addrows(nant)
        t.putcol("NAME", names)
        t.putcol("POSITION", positions)
    with core_ms_write.open_table(ms / "FIELD", readonly=False) as t:
        t.addrows(len(fields))
        t.putcol("NAME", fields)
    return ms


def table_fixture(work, rows, nchan, names):
    """Three scans on W1's seeded baselines, noise, flags and weights."""
    from snel import core_ms_write

    nant = len(names)
    ms = fixture_ms(
        work / "gains.ms",
        3 * rows,
        nchan,
        names,
        np.arange(nant)[:, None] * [100.0, 30.0, 10.0],
        ["PRIMARY", "SECONDARY", "BANDPASS"],
    )
    with core_ms_write.open_table(ms, readonly=False) as t:
        fields = np.repeat(np.arange(3, dtype=np.int32), rows)
        t.putcol("FIELD_ID", fields)
        t.putcol("SCAN_NUMBER", fields + 1)
        # Twelve complete repetitions of the same ten baselines per scan.
        p, q = t.getcol("ANTENNA1")[:rows], t.getcol("ANTENNA2")[:rows]
        data = t.getcol("DATA") * 0.001
        primary, secondary, bandpass = np.split(data, 3)
        chan = np.arange(nchan) - nchan // 2
        # Primary: amplitude, phase, delay, bandpass and leakage per feed.
        a = np.arange(1, 2 * nant + 1).reshape(nant, 1, 2)
        amp = 0.9 + 0.02 * a + 0.0005 * a * chan[:, None]
        gain = amp * np.exp(1j * a * (0.06 + 0.003 * chan[:, None]))
        primary[..., ::3] += gain[p] * gain[q].conj()
        leak = a * (0.003 + 0.001j)
        primary[..., 1:3] += leak[p] + leak[q, :, ::-1].conj()
        # Secondary: small residual phases and slopes for Sd, a larger
        # cross-hand delay with channel structure for KCROSS and Xf.
        phase = a * (2 + chan[:, None]) * 2.0**-20
        secondary[..., ::3] = 0.6 * np.exp(1j * (phase[p] - phase[q]))
        x = np.exp(1j * (0.4 + 0.12 * chan + 0.002 * chan**2))
        secondary[..., 1] += 0.06 * x
        secondary[..., 2] += 0.06 * x.conj()
        # Phase-calibrated bandpass with a flagged channel. Real input avoids
        # libm-dependent rounding of the reference antenna's imaginary zero.
        bandpass[..., ::3] = amp[p] * amp[q] + bandpass[..., ::3].real
        flag = t.getcol("FLAG")
        flag[fields == 2, 5] = True
        t.putcol("FLAG", flag)
        t.putcol("DATA", data)
    return ms


def hand_table(work):
    """A flex fallback that must survive a nearer candidate's return."""
    from snel import cal_fluxscale, cal_gain, core_ms_write

    nant, nchan = 6, 16
    rows = 4 * nant * (nant - 1)  # two integrations per interval
    ms = fixture_ms(
        work / "hands.ms",
        rows,
        nchan,
        [f"m{i:03d}" for i in range(nant)],
        np.array([0, 5, 4, 1, 3, 2])[:, None] * [100.0, 30.0, 10.0],
        ["HANDS"],
    )
    model = cal_fluxscale.smodel_view(rows, nchan)
    with core_ms_write.open_table(ms, readonly=False) as t:
        p, q = t.getcol("ANTENNA1"), t.getcol("ANTENNA2")
        slot = np.arange(rows) // (rows // 4)
        # 3, nearest to 0, misses slot 0. In slot 1 only 0's YY falls
        # below minsnr. Flex must choose 5, then keep it ahead of 3.
        t.putcol("FLAG_ROW", (slot == 0) & ((p == 3) | (q == 3)))
        t.putcol("FLAG", np.zeros_like(model, bool))
        t.putcol("WEIGHT", np.ones((rows, 4), np.float32))
        data = model.copy()
        data[(slot == 1) & (p == 0), :, 3] = 0.25
        data[slot == 1, :, 3] += np.tile([1.5, -1.5], nchan // 2)
        t.putcol("DATA", data)
    return cal_gain.gaincal(ms, solint="16s", model=model, weight_column="WEIGHT")[0]


def interval_tables(work):
    """Two integrations per G interval, a unit scan and a polarised scan."""
    from snel import cal_fluxscale, cal_gain, cal_pol, core_ms_write, simtruth

    nant, nchan = 6, 16
    nbl = nant * (nant - 1) // 2
    rows, unit_rows, pol_rows = 16 * nbl, 2 * nbl, 8 * nbl
    # Antenna 3 is nearest to 0. An index-ordered fallback would pick 1.
    offsets = np.array([0, 5, 4, 1, 3, 2])[:, None] * [100.0, 30.0, 10.0]
    ms = fixture_ms(
        work / "intervals.ms",
        rows + unit_rows + pol_rows,
        nchan,
        [f"m{i:03d}" for i in range(nant)],
        [5109000.0, 2006000.0, -3239000.0] + offsets,
        ["INTERVALS", "UNIT", "POL"],
    )
    with core_ms_write.open_table(ms / "FIELD", readonly=False) as t:
        t.putcol("PHASE_DIR", np.tile([[[1.0, -0.6]]], (3, 1, 1)))
    with core_ms_write.open_table(ms / "FEED", readonly=False) as t:
        t.addrows(nant)
        t.putcol("ANTENNA_ID", np.arange(nant, dtype=np.int32))
        t.putcol("RECEPTOR_ANGLE", np.zeros((nant, 2)))
    model = cal_fluxscale.smodel_view(pol_rows, nchan, (1, 0.1, 0.08, 0))
    with core_ms_write.open_table(ms, readonly=False) as t:
        fields = np.repeat(np.arange(3, dtype=np.int32), [rows, unit_rows, pol_rows])
        t.putcol("FIELD_ID", fields)
        t.putcol("SCAN_NUMBER", fields + 1)
        p, q = t.getcol("ANTENNA1"), t.getcol("ANTENNA2")
        slot = np.arange(len(p)) // (2 * nbl)
        flag = np.zeros((len(p), nchan, 4), bool)
        flag[(slot == 1) & (p == 0)] = True
        # Three baselines left for antenna 5. The other five still have four.
        sparse = (q == 5) & (p >= 3)
        flag[(slot == 2) & sparse] = True
        # Df counts usable rows, including repeated baselines. Retain only
        # three rows of antenna 5 in channel 7, all in the first integration.
        pol = fields == 2
        to_five = np.flatnonzero(pol & (q == 5))
        flag[to_five[3:], 7] = True
        t.putcol("FLAG", flag)
        t.putcol("FLAG_ROW", np.zeros(len(p), bool))
        # A heavily weighted pair keeps the last iterations observable.
        weight = np.ones((len(p), 4), np.float32)
        weight[(slot == 6) & (p == 1) & (q == 2)] = 10
        t.putcol("WEIGHT", weight)

        data = cal_fluxscale.smodel_array(len(p), nchan)
        gain = np.ones((8, nant, 2), complex)
        gain[0, 3] = 1 + 0.25j
        gain[1, 1] = 0.875 + 0.5j
        gain[1, 3] = 1 - 0.25j
        gain[3, :, 0] = 0.25
        gain[4, 5] = [0.25, 0.5]
        gain[5, 0] = 2**-26 * 1j  # below FLT_EPSILON but still a live solution
        gain[6, 1] = 0.75
        gain[6, 2] = 1.375
        gp = gain[slot[:rows], p[:rows]]
        gq = gain[slot[:rows], q[:rows]]
        data[:rows, :, ::3] = (gp * gq.conj())[:, None]
        # Alternating residuals cancel in the channel sum. In slot 3 no
        # candidate passes in both hands, in slot 4 one SNR is 2.963.
        data[(slot == 3) | (slot == 4), :, 0] += np.tile([1.5, -1.5], nchan // 2)
        # Leave UNIT exactly noiseless. Spread POL over an hour of sky rotation.
        times = t.getcol("TIME")
        times[pol] += 512 * (np.arange(pol_rows) // nbl)
        t.putcol("TIME", times)
        t.putcol("TIME_CENTROID", times)
        # Generate the rotating source independently of cal_pol.rotate.
        ap, aq = cal_pol.row_angles(ms, times[pol], p[pol], q[pol], field_id=2)
        noise = t.getcol("DATA")[pol]
        # Real parallel hands keep Gpol's reference phase exactly zero.
        noise[..., ::3] = noise[..., ::3].real
        data[pol] = simtruth.rotate(model, ap, aq) + 0.001 * noise
        t.putcol("DATA", data)

    opts = {
        "field_id": 0,
        "solint": "16s",
        "model": cal_fluxscale.smodel_view(rows, nchan),
        "weight_column": "WEIGHT",
    }
    pol_opts = {
        "field_id": 2,
        "model": model,
        "parang": True,
        "weight_column": "WEIGHT",
    }
    # Leave the source polarisation in the gain ratio for polfromgain.
    # W1 leaves DELAY_DIR undefined. Use the simulated source direction
    # on this table alone. The eight samples cover just over seven degrees.
    raw = cal_gain.gaincal(
        ms,
        field_id=2,
        solint="int",
        model=cal_fluxscale.smodel_view(pol_rows, nchan),
        weight_column="WEIGHT",
    )[0]
    field = raw.subtables["FIELD"]
    field["DELAY_DIR"] = field["PHASE_DIR"]
    _, corrected = cal_pol.polfromgain(ms, raw, minpacov_deg=5)
    return {
        "G-flex": cal_gain.gaincal(ms, **opts)[0],
        "G-strict": cal_gain.gaincal(ms, refantmode="strict", **opts)[0],
        "G-unit": cal_gain.gaincal(
            ms,
            field_id=1,
            model=cal_fluxscale.smodel_view(unit_rows, nchan),
            weight_column="WEIGHT",
        )[0],
        "Gpol-parang": cal_pol.gpol(ms, solint="inf", calmode="ap", **pol_opts)[0],
        "G-polfromgain": corrected,
        "Df-parang": cal_pol.df(ms, **pol_opts)[0],
    }


def phase_checks():
    """Cross the phase cut in opposite directions on the two hands."""
    from snel import cal_apply, cal_bandpass
    from snel.formats import caltable

    # -135 to +135 degrees has a raw step above +pi. The short arc goes
    # through -165 and -195 degrees. Reverse it for Y. Both amplitudes
    # are sqrt(2), so the inner gains are -(sqrt(3)+1)/2 +/- i(sqrt(3)-1)/2.
    ends = np.array([[-1 - 1j, -1 + 1j], [-1 + 1j, -1 - 1j]], np.complex64)
    z = -(np.sqrt(3) + 1) / 2 - 1j * (np.sqrt(3) - 1) / 2
    want = np.array([[z, z.conjugate()], [z.conjugate(), z]])
    # Allow float32 angle, interpolation and trig rounding across libms
    # (about six float32 epsilons at sqrt(2)). No relative tolerance.
    atol = 1e-6
    gains = np.zeros((1, 4, 1, 2), np.complex64)
    gains[0, [0, 3], 0] = ends
    filled, flags = cal_bandpass.fill_gaps(gains, gains == 0, maxgap=2)

    # Independently resample just the endpoints onto four data channels.
    # Antenna 1 is unity, so unit visibilities divide by antenna 0's gain.
    freq = 1e9 + np.arange(4) * 125e6
    values = np.ones((1, 2, 2, 2), np.complex64)
    values[0, 0] = ends
    table = caltable.from_gains(
        "B",
        [0],
        [0, 1],
        values,
        subtables={"SPECTRAL_WINDOW": {"CHAN_FREQ": [freq[::3]]}},
    )
    corrected, bad = cal_apply.apply(
        np.ones((1, 4, 4), np.complex64), False, [0], [0], [1], freq, [table]
    )
    return {
        "B-wrap": not flags.any()
        and np.allclose(filled[0, 1:3, 0], want, rtol=0, atol=atol),
        "apply-unwrap": not bad.any()
        and np.allclose(
            corrected[0, 1:3], 1 / want.repeat(2, axis=1), rtol=0, atol=atol
        ),
    }


def apply_outputs():
    """Freeze single terms and their application order on all four correlations."""
    from snel import cal_apply
    from snel.formats import caltable

    freq = np.array([1e9, 1.125e9, 1.25e9])
    time = [4, 8, 14, 16]
    vis = np.array([2 + 1j, 1 - 2j, 3 + 4j, 4 - 1j], np.complex64)
    data = np.tile(vis, (len(time), len(freq), 1))

    def table(kind, values, channels, flags=None):
        return caltable.from_gains(
            kind,
            8 * np.arange(len(values)),
            [0, 1],
            values,
            flags,
            subtables={"SPECTRAL_WINDOW": {"CHAN_FREQ": [channels]}},
        )

    def correct(*tables, interp="linear"):
        out, bad = cal_apply.apply(
            data,
            False,
            time,
            [0] * len(time),
            [1] * len(time),
            freq,
            tables,
            interp=interp,
        )
        return {"CORRECTED_DATA": out, "FLAG": bad}

    # Distinct complex leakages on each antenna. Xf and KCROSS share
    # the same X correction across antennas, leaving the cross hands to test it.
    leak = np.array([[1 + 1j, 2 - 2j], [4 - 4j, 1 - 1j]]) / 32
    df = table("Df", leak[None, :, None, :] * np.array([1, 2, 0.5])[:, None], freq)
    x = (1 + 1j) / np.sqrt(2)
    phase = np.array([x, 1, x.conjugate()])[:, None]
    xf = table("Xf", np.tile(phase, (1, 2, 1, 1)), freq)
    pivot = freq[1:2]
    kcross = table("Kcross", np.tile([1.0, 0.0], (1, 2, 1, 1)), pivot)
    k = table("K", np.array([[0, 0], [1, -1]])[None, :, None, :], pivot)
    g = table("G", np.array([[1 + 1j, 2], [1, 1 - 1j]])[None, :, None, :], pivot)
    # B has a missing middle slot on X only. Include a nearest tie in
    # time (4 s) and in frequency (the middle data channel).
    b = np.ones((3, 2, 2, 2), np.complex64)
    b[:, 0] = [[[1, 2], [2, 4]], [[2, 3], [4, 6]], [[4, 1], [8, 2]]]
    flags = np.zeros_like(b, bool)
    flags[1, 0, :, 0] = True
    flagged_b = table("B", b, freq[::2], flags)
    bandpass = table("B", b, freq[::2])
    return {
        "apply-Df": correct(df),
        "apply-Xf": correct(xf),
        "apply-KCROSS": correct(kcross),
        # Supply Xf first. It must rotate the cross hands after Df removes leakage.
        "apply-order": correct(xf, g, k, df, kcross, bandpass),
        "apply-nearest": correct(flagged_b, interp="nearest"),
        "apply-nearest-freq": correct(flagged_b, interp="linear,nearest"),
        "apply-linearvalid": correct(flagged_b, interp="linearvalid"),
    }


def multiband_flux(g):
    """A non-flat spectrum and a weak fifth antenna outside the gain cut."""
    from snel import cal_fluxscale
    from snel.formats import caltable

    # Three windows leave a degree of freedom for the errors of the linear
    # fit. Use exact decades for its log10 abscissae and flux densities.
    freq = [1e8, 1e9, 1e10]
    windows = {
        k: list(v) * len(freq) for k, v in g.subtables["SPECTRAL_WINDOW"].items()
    }
    windows["CHAN_FREQ"] = [np.array([f]) for f in freq]
    windows["REF_FREQUENCY"] = freq
    windows["NAME"] = ["low", "middle", "high"]
    subtables = {**g.subtables, "SPECTRAL_WINDOW": windows}
    primary = np.ones((1, 5, 1, 2), np.complex64)
    secondary = (
        primary * np.array([0.75, 0.875, 1.125, 1.25, 0.0625])[None, :, None, None]
    )
    tables = []
    for w, ratio in enumerate([1, 1, 10]):
        for field, values in enumerate([primary, ratio * secondary]):
            tables.append(
                caltable.from_gains(
                    "G",
                    [5e9 + 60 * field],
                    range(5),
                    values,
                    field_id=field,
                    spw=w,
                    subtables=subtables,
                    ms_name="flux.ms",
                )
            )
    return cal_fluxscale.fluxscale(
        cal_fluxscale.append(*tables), reference=[0], transfer=[1], gainthreshold=0.5
    )


def solve_tables(work):
    """Keep the original isolated solves alongside the chained and edge cases."""
    from snel import (
        applycal,
        cal_bandpass,
        cal_delay,
        cal_fluxscale,
        cal_gain,
        cal_pol,
        cal_selfcal,
        core_ms,
    )
    from snel.formats import caltable

    rows, nchan = 120, 16
    names = [f"m{i:03d}" for i in range(5)]
    ms = table_fixture(work, rows, nchan, names)
    unit = cal_fluxscale.smodel_view(rows, nchan)
    pol = cal_fluxscale.smodel_view(rows, nchan, (0.6, 0, 0.06, 0))
    unpolarised = {"model": unit, "weight_column": "WEIGHT"}
    secondary = {
        "field_id": 1,
        "model": pol,
        "weight_column": "WEIGHT",
        "parang": False,
    }
    g = cal_gain.gaincal(ms, field_id=0, **unpolarised)[0]
    f, record, _ = cal_fluxscale.bootstrap(ms, g, [1], weight_column="WEIGHT")
    multi, multi_record = multiband_flux(g)
    tables = {
        "K": cal_delay.gaincal(ms, field_id=0, **unpolarised)[0],
        "G": g,
        "B": cal_bandpass.bandpass(ms, field_id=2, **unpolarised)[0],
        "F": f,
        "Gpol": cal_pol.gpol(ms, **secondary)[0],
        "KCROSS": cal_pol.kcross(ms, **secondary)[0],
        "Xf": cal_pol.xf(ms, **secondary)[0],
        "Df": cal_pol.df(ms, field_id=0, parang=False, **unpolarised)[0],
        "F-multi": multi,
        "K-delay": cal_delay.gaincal(ms, field_id=0, kind="delay", **unpolarised)[0],
        "K-casa": cal_delay.gaincal(ms, field_id=0, kind="casa", **unpolarised)[0],
        "B-filled": cal_bandpass.bandpass(
            ms, field_id=2, solint="32s", fillgaps=1, **unpolarised
        )[0],
        "G-hands": hand_table(work),
        **interval_tables(work),
    }
    chain = [tables["K"], tables["B-filled"]]
    tables["G-preapplied"] = cal_gain.gaincal(
        ms,
        field_id=0,
        solint="32s",
        gaintable=chain,
        calmode="p",
        average_freq=True,
        **unpolarised,
    )[0]
    for name, table in tables.items():
        caltable.write(table, work / name)
    sd = cal_selfcal.solve(
        ms,
        {"name": "Sd", "type": "Sd", "solint": 4},
        rows=np.arange(rows, 2 * rows),
        field_id=1,
        input_column="DATA",
        model=pol,
        weight_column="WEIGHT",
    )
    cal_selfcal.to_store(sd, work / "Sd", names)
    # B has three slots. Rows of the bandpass scan fall between their centres.
    applycal.applycal(ms, chain, interp=["linear"], calwt=[True])
    with core_ms.open_table(ms) as t:
        applied = {k: t.getcol(k) for k in ("CORRECTED_DATA", "FLAG", "WEIGHT")}
    return [*tables, "Sd"], {
        "F-record": record,
        "F-multi-record": multi_record,
        "apply": applied,
        **apply_outputs(),
    }


def table_hashes(work):
    """Hash the decoded tables, including undefined cells and metadata."""
    from output_hash_gate import array_digest, text_digest
    from snel.formats import caltable, quartical_store

    names, records = solve_tables(work)
    hashes = {
        name: text_digest(json.dumps(record, sort_keys=True, default=array_digest))
        for name, record in records.items()
    }
    for name in names:
        path = work / name
        if name == "Sd":
            items = {}
            for part in quartical_store.read_term(path, name):
                items[part.name] = part.attrs
                for key, var in part.variables.items():
                    items[f"{part.name}/{key}"] = (var.dims, array_digest(var.data))
            with np.load(work / "Sd.delays.npz") as delays:
                items["delays"] = {k: array_digest(delays[k]) for k in delays.files}
        else:
            table = caltable.read(path)
            items = {"keywords": table.keywords, "info": table.info}
            items["main"] = {k: array_digest(table.column(k)) for k in table.main}
            for sub, columns in table.subtables.items():
                items[sub] = {k: array_digest(v) for k, v in columns.items()}
        hashes[name] = text_digest(json.dumps(items, sort_keys=True))
    return hashes


def table_gate(argv):
    import output_hash_gate as output

    platform = output.reference_key()
    reference = json.loads(REFERENCE.read_text(encoding="utf-8"))
    want = reference["common"]
    with tempfile.TemporaryDirectory(prefix="snel-gains-") as tmp:
        got = table_hashes(Path(tmp))
    checks = {
        k: k in got and got[k] == want.get(k) for k in sorted(got.keys() | want.keys())
    }
    phases = phase_checks()
    passed = bool(checks) and all(checks.values()) and all(phases.values())
    checks.update(phases)
    if "--json" in argv:
        report = {
            "platform": platform,
            "threads": THREADS,
            "hashes": got,
            "checks": checks,
            "pass": passed,
        }
        print(json.dumps(report, indent=2))
    else:
        for name, ok in checks.items():
            detail = "known answer" if name in phases else got.get(name, "missing")
            print(f"  {'ok  ' if ok else 'FAIL'} {name} {detail}")
        print(
            f"calibration tables: {'PASS' if passed else 'FAIL'} ({platform}, {THREADS} threads)"
        )
    return 0 if passed else 1


def main(argv):
    if "--tables" in argv:
        return table_gate(argv)
    started = time.perf_counter()
    root = archive_root()
    if root is None:
        message = "archived inputs absent (set SNEL_ARCHIVE_OUTPUTS)"
        if os.environ.get("SNEL_GAIN_HASHES") == "optional":
            print(f"gain-hash gate: SKIPPED, {message}")
            return 0
        print(f"gain-hash gate: FAIL, {message}")
        return 1
    got = {"slice_original": slice_original(root), "fixture_D": fixture(root)}
    luno = luno_phase2(root)
    checks = {k: got[k] == EXPECTED[k] for k in EXPECTED}
    checks["luno_iterations"] = luno["iterations"] == LUNO_ITERATIONS
    checks["luno_converged_fraction"] = (
        abs(luno["converged_fraction"] - LUNO_CONVERGED) <= 1e-12
    )
    checks["luno_gain_flags"] = luno["gain_flags_equal_quartical"]
    report = {
        "archive": str(root),
        "hashes": got,
        "luno": luno,
        "checks": checks,
        "pass": all(checks.values()),
        "seconds": round(time.perf_counter() - started, 2),
    }
    if "--json" in argv:
        print(json.dumps(report, indent=1))
    else:
        for name, ok in checks.items():
            print(f"  {'ok  ' if ok else 'FAIL'} {name}")
        print(
            f"gain-hash gate: {'PASS' if report['pass'] else 'FAIL'} "
            f"({report['seconds']} s, archive {root})"
        )
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
