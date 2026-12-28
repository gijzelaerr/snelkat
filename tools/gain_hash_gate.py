# SPDX-License-Identifier: MIT
"""Calibration table hashes (#104) and the archived C-stream gate.

    python tools/gain_hash_gate.py --tables [--json]

With --tables, solve a small simulated MS from this checkout at four threads.
Hash the written CASA tables and Sd's decoded gain store and delay arrays.
This mode never consults the archive. CI runs it via tests/test_gain_hash_gate.py.
After an intentional change, review --json's hashes against tests/data/gain-hashes.json.
Use a platform/runtime override only for a measured difference from the common
hashes. An unknown runtime must also reproduce the common hashes.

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


def table_fixture(work, rows, nchan, names):
    """Three scans on W1's seeded baselines, noise, flags and weights."""
    from snel import core_ms_write

    sys.path.insert(0, str(ROOT / "examples"))
    from w1_writeback import make_ms

    nant = len(names)
    ms = make_ms(work / "gains.ms", 3 * rows, nchan, nant=nant, seed=104)
    with core_ms_write.open_table(ms / "ANTENNA", readonly=False) as t:
        t.addrows(nant)
        t.putcol("NAME", names)
        t.putcol("POSITION", np.arange(nant)[:, None] * [100.0, 30.0, 10.0])
    with core_ms_write.open_table(ms / "FIELD", readonly=False) as t:
        t.addrows(3)
        t.putcol("NAME", ["PRIMARY", "SECONDARY", "BANDPASS"])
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


def solve_tables(work):
    """Solve directly, without propagating changes through pre-application.
    F uses G as its flux reference. Polarisation is in the feed frame.
    """
    from snel import (
        cal_bandpass,
        cal_delay,
        cal_fluxscale,
        cal_gain,
        cal_pol,
        cal_selfcal,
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
    tables = {
        "K": cal_delay.gaincal(ms, field_id=0, **unpolarised)[0],
        "G": g,
        "B": cal_bandpass.bandpass(ms, field_id=2, **unpolarised)[0],
        "F": cal_fluxscale.bootstrap(ms, g, [1], weight_column="WEIGHT")[0],
        "Gpol": cal_pol.gpol(ms, **secondary)[0],
        "KCROSS": cal_pol.kcross(ms, **secondary)[0],
        "Xf": cal_pol.xf(ms, **secondary)[0],
        "Df": cal_pol.df(ms, field_id=0, parang=False, **unpolarised)[0],
    }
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
    return [*tables, "Sd"]


def table_hashes(work):
    """Hash the decoded tables, including undefined cells and metadata."""
    from output_hash_gate import array_digest, text_digest
    from snel.formats import caltable, quartical_store

    hashes = {}
    for name in solve_tables(work):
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
    want = reference["common"] | reference["platforms"].get(platform, {})
    with tempfile.TemporaryDirectory(prefix="snel-gains-") as tmp:
        got = table_hashes(Path(tmp))
    checks = {
        k: k in got and got[k] == want.get(k) for k in sorted(got.keys() | want.keys())
    }
    passed = bool(checks) and all(checks.values())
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
            print(f"  {'ok  ' if ok else 'FAIL'} {name} {got.get(name, 'missing')}")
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
