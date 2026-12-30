# SPDX-License-Identifier: MIT
"""Compare the shipped tables and A1 small in memory. Print the note's dish rows."""

import json
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import numpy as np
from snel import simtruth as st
from snel import simtruth_ms as ms

HERE = Path(__file__).resolve().parent
OLD = HERE / "meerkat.itrf.old.txt"
NEW = st.ITRF


def positions():
    shipped = HERE.parents[2] / "data/meerkat.itrf.txt"
    if NEW.read_bytes() != shipped.read_bytes():
        raise ValueError(
            f"{NEW} differs from {shipped}. Check PYTHONPATH and rerun write_itrf.py."
        )
    with patch.object(st, "ITRF", OLD):
        old, _, names = st.antenna_table()
    new, _, new_names = st.antenna_table()
    assert names == new_names == [f"m{i:03d}" for i in range(64)]
    shift = (new - old).mean(axis=0)
    # Match by distance after translation, independently of dish names.
    distances = np.linalg.norm(new[:, None] - old - shift, axis=2)
    nearest = distances.argmin(axis=1)
    assert len(set(nearest)) == len(names)
    dishes = {}
    for i, j in enumerate(nearest):
        name = names[i].upper()
        dishes[name] = {
            "old_m": old[i].tolist(),
            "new_m": new[i].tolist(),
            "residual_m": (new[i] - old[i] - shift).round(10).tolist(),
            "distance_m": float(distances[i, i]),
            "nearest_old": names[j].upper(),
            "nearest_m": float(distances[i, j]),
        }
        before, after = (" ".join(f"{v:.4f}" for v in row) for row in (old[i], new[i]))
        print(f"| {name} | {before} | {after} | {distances[i, i]:.4f} |")
    return {
        "mean_new_minus_old_m": shift.round(10).tolist(),
        "shift_length_m": float(np.linalg.norm(shift)),
        "dishes": dishes,
    }


def observe(d, table):
    """Use the generator's actual UVW and complex64 DATA path, without MS I/O."""
    times, scans, fields, within = st.schedule(d)
    with patch.object(st, "ITRF", table):
        uvw, q, _ = st.geometry(d, times, fields)
        enu = st.enu_baselines(d)
    a1, a2 = np.triu_indices(len(d.antennas), 1)
    state = {
        "design": d,
        "truth": st.jones(d, times, scans, fields, within),
        "q": q,
        "uvw": uvw,
        "a1": a1,
        "a2": a2,
        "fields": fields,
        "sky": st.target_sky(d),
        "cal": st.calibrator_stokes(d),
        "events": st.rfi_events(d, len(times)),
        "enu": enu,
        "noiseless": False,
    }
    jobs = [
        np.arange(i, min(i + ms.CHUNK_INTS, len(times)))
        for i in range(0, len(times), ms.CHUNK_INTS)
    ]
    with patch.object(ms, "_STATE", state):
        chunks = [ms._chunk(job) for job in jobs]
        # Isolate the effect of the interference without changing the noise.
        state["events"] = []
        no_rfi = np.concatenate([ms._chunk(job)["data"] for job in jobs])
    return (
        q,
        np.concatenate([c["uvw"] for c in chunks]),
        np.concatenate([c["data"] for c in chunks]),
        no_rfi,
    )


def visibilities(v0, v1):
    return {
        "visibilities": v0.size,
        "changed_visibilities": int(np.count_nonzero(v0 != v1)),
        "max_abs_delta_jy": float(np.abs(v1.astype(complex) - v0).max()),
    }


def differences(before, after, antennas):
    q0, uvw0, v0 = before
    q1, uvw1, v1 = after
    a1, a2 = np.triu_indices(len(antennas), 1)
    delta = (uvw1 - uvw0).reshape(len(q0), len(a1), 3)
    norms = np.linalg.norm(delta, axis=2).max(axis=0)
    dq = q1 - q0
    wrapped = np.arctan2(np.sin(dq), np.cos(dq))
    return {
        "integrations": len(q0),
        "max_uvw_norm_m_by_baseline": {
            f"M{antennas[p]:03d}-M{antennas[q]:03d}": float(value)
            for p, q, value in zip(a1, a2, norms, strict=True)
        },
        "max_abs_uvw_components_m": np.abs(delta).max(axis=(0, 1)).tolist(),
        "max_abs_parallactic_rad": float(np.abs(wrapped).max()),
        **visibilities(v0, v1),
    }


def target(d, table):
    """One target integration, sky only, so the swap cannot permute gains or noise."""
    times, _, fields, _ = st.schedule(d)
    i = np.flatnonzero(fields == st.FIELD_OF["T"])[0]
    with patch.object(st, "ITRF", table):
        uvw, q, _ = st.geometry(d, times[[i]], fields[[i]])
    rows = st.chunk_rows([0], *np.triu_indices(len(d.antennas), 1))
    sky, baselines = st.sky_coherency(
        d, rows, uvw, fields[[i]], st.target_sky(d), st.calibrator_stokes(d)
    )
    return q, baselines, sky


def main():
    result = positions()
    d = st.design("small")
    result["small_design"] = d.as_json()
    *before, old_no_rfi = observe(d, OLD)
    *after, new_no_rfi = observe(d, NEW)
    result["small_data"] = differences(before, after, d.antennas)
    result["small_no_rfi"] = visibilities(old_no_rfi, new_no_rfi)
    # A1 small omits both dishes. Keep the new baseline directions fixed,
    # reversing the old 22-23 baseline *before* predicting complex visibilities.
    probe = replace(d, antennas=[0, 22, 23])
    new = target(probe, NEW)
    for key, order in (("same_names", [0, 22, 23]), ("relabelled", [0, 23, 22])):
        old = target(replace(probe, antennas=order), OLD)
        result[f"target_sky_{key}"] = differences(old, new, probe.antennas)
    (HERE / "compare.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )


if __name__ == "__main__":
    main()
