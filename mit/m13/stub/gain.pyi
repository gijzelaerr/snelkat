# SPDX-License-Identifier: MIT
"""Boundary for the B caller. Retain the project gain solver at integration."""

from pathlib import Path
from typing import Any

import numpy as np

class GainSolution:
    gains: np.ndarray
    flags: np.ndarray
    snr: np.ndarray
    err: np.ndarray
    iterations: int
    converged_fraction: float
    refant_used: np.ndarray
    used_alternate_refant: bool
    kernel_flags: np.ndarray
    settings: dict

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
    freq_bin=None,
    calmode="ap",
    refant=0,
    refantmode="flex",
    minsnr=3.0,
    minblperant=4,
    positions=None,
    casa_rules=True,
    max_iterations=50,
    stop_criterion=1e-7,
    stop_fraction=0.99,
) -> GainSolution: ...
def solint_bins(
    time, scan, field_id, solint="inf", combine=""
) -> tuple[np.ndarray, list]: ...

# tests/test_e2_average_time.py::prepared
class _Field:
    ms: Path
    meta: dict[str, np.ndarray]
    rows: np.ndarray
    cells: list[str]
    auto: np.ndarray
    flag_row: np.ndarray
    model_divided: bool
    def __init__(
        self,
        ms,
        rows,
        *,
        data_column,
        model,
        model_column,
        weight_column,
        sigma_column,
        tables,
        interp,
        nant,
        field_id,
        solved,
        freq,
        uvrange,
    ) -> None: ...
    def prepare(self, pos, cols, chans=...) -> dict[str, Any]: ...

# tests/test_run_speed_pass_cache.py and tests/test_selfcal_memory.py
def _solve_gain_field(
    fld,
    tb,
    *,
    nchan,
    per_channel,
    budget,
    what,
    average,
    nant,
    calmode,
    refant,
    refantmode,
    minsnr,
    minblperant,
    positions,
    casa_rules,
    max_iterations,
    stop_criterion,
    stop_fraction,
) -> tuple[GainSolution, np.ndarray]: ...
