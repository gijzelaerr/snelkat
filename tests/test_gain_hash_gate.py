# SPDX-License-Identifier: MIT
"""Issue #104: the small calibration gate must work on both CI runners."""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
TERMS = {
    "K",
    "G",
    "B",
    "F",
    "Gpol",
    "KCROSS",
    "Xf",
    "Df",
    "Sd",
    "G-flex",
    "G-strict",
    "G-hands",
    "G-unit",
    "K-delay",
    "K-casa",
    "B-filled",
    "G-preapplied",
    "apply",
    "apply-Df",
    "apply-Xf",
    "apply-KCROSS",
    "apply-order",
    "apply-nearest",
    "apply-nearest-freq",
    "apply-linearvalid",
    "Gpol-parang",
    "G-polfromgain",
    "Df-parang",
    "F-record",
    "F-multi",
    "F-multi-record",
}


def test_flux_record_changes_the_gate(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(ROOT / "tools"))
    import gain_hash_gate as gate
    from snel import cal_fluxscale

    bootstrap = cal_fluxscale.bootstrap

    def double_flux(*args, **kwargs):
        table, record, merged = bootstrap(*args, **kwargs)
        record["1"]["0"]["fluxd"][0] *= 2
        return table, record, merged

    monkeypatch.setattr(cal_fluxscale, "bootstrap", double_flux)
    hashes = gate.table_hashes(tmp_path)
    expected = json.loads(gate.REFERENCE.read_text())["common"]
    assert {k for k in hashes if hashes[k] != expected[k]} == {"F-record"}


def test_solution_boundaries(monkeypatch, tmp_path):
    """Check what a future regeneration of the hashes must still exercise."""
    monkeypatch.syspath_prepend(str(ROOT / "tools"))
    import gain_hash_gate as gate
    from snel.formats import caltable

    _, records = gate.solve_tables(tmp_path)
    flex = caltable.read(tmp_path / "G-flex")
    strict = caltable.read(tmp_path / "G-strict")
    assert flex.column("ANTENNA2")[::6].tolist() == [0, 3, 3, -1, 0, 0, 0, 0]
    assert strict.column("ANTENNA2")[::6].tolist() == [0, -1, 0, -1, 0, 0, 0, 0]
    flags = flex.flags.reshape(8, 6, 2)
    assert flags[1, 0].all() and flags[2, 5].all() and flags[3].all()
    snr = flex.column("SNR").reshape(8, 6, 2)
    assert 2.7 < snr[4, 5, 0] < 3 < snr[4, 5, 1] < 10
    assert flags[4, 5].tolist() == [True, False]
    hands = caltable.read(tmp_path / "G-hands")
    assert hands.column("ANTENNA2")[::6].tolist() == [0, 5, 5, 0]
    bad = hands.flags.reshape(4, 6, 2)
    assert bad[0, 3].all() and bad[1, 0].tolist() == [False, True]
    assert bad.sum() == 3  # antenna 3 is eligible again at the third choice
    casa_error = caltable.read(tmp_path / "K-casa").column("PARAMERR")
    assert (casa_error[0] == 0).all() and (casa_error[1:] > 0).all()
    assert np.all(caltable.read(tmp_path / "G-unit").column("SNR") == 9_999_999)
    assert caltable.read(tmp_path / "B").flags[:, 5].all()
    assert not caltable.read(tmp_path / "B-filled").flags[:, 5].any()
    df = caltable.read(tmp_path / "Df-parang")
    assert df.flags[5, 7].all() and df.flags.sum() == 2
    corrected = caltable.read(tmp_path / "G-polfromgain")
    assert not corrected.flags.any()
    # Before removal the first antenna's Y amplitude is above 1.03.
    assert np.all(np.abs(np.abs(corrected.params[::6, 0, 1]) - 1) < 0.01)
    record = records["F-multi-record"]["1"]
    assert [record[str(w)]["numSol"][0] for w in range(3)] == [8, 8, 8]
    assert record["spidx"][1] != 0 and record["fitFluxdErr"] > 0
    assert set(records["apply"]) == {"CORRECTED_DATA", "FLAG", "WEIGHT"}
    # The flagged X slot is selected at its own time by nearest and
    # bridged by linearvalid. The other hand has all three slots.
    nearest = records["apply-nearest"]
    valid = records["apply-linearvalid"]
    assert nearest["FLAG"][:, 0, 0].tolist() == [False, True, False, False]
    assert not nearest["FLAG"][..., 2:].any() and not valid["FLAG"].any()
    assert not np.array_equal(nearest["CORRECTED_DATA"], valid["CORRECTED_DATA"])


@pytest.mark.parametrize("fault", ["B-wrap", "apply-unwrap"])
def test_phase_failure_with_matching_hashes(monkeypatch, capsys, fault):
    monkeypatch.syspath_prepend(str(ROOT / "tools"))
    import gain_hash_gate as gate
    from snel import cal_apply, cal_bandpass

    module, name = (
        (cal_bandpass, "fill_gaps") if fault == "B-wrap" else (cal_apply, "apply")
    )
    original = getattr(module, name)

    def reverse_phase(*args, **kwargs):
        values, flags = original(*args, **kwargs)
        return values.conj(), flags

    expected = json.loads(gate.REFERENCE.read_text())["common"]
    monkeypatch.setattr(gate, "table_hashes", lambda work: expected)
    monkeypatch.setattr(module, name, reverse_phase)
    assert gate.main(["--tables", "--json"]) == 1
    checks = json.loads(capsys.readouterr().out)["checks"]
    assert [k for k, ok in checks.items() if not ok] == [fault]


def test_table_gate_never_consults_the_archive(monkeypatch, tmp_path, capsys):
    monkeypatch.syspath_prepend(str(ROOT / "tools"))
    import gain_hash_gate as gate
    import output_hash_gate as output

    monkeypatch.setattr(gate, "archive_root", lambda: pytest.fail("archive lookup"))
    monkeypatch.setenv("SNEL_GAIN_HASHES", "optional")
    ref = tmp_path / "ref.json"
    ref.write_text(
        json.dumps({"common": {"G": "a", "K": "b"}, "platforms": {"host": {"G": "c"}}})
    )
    monkeypatch.setattr(gate, "REFERENCE", ref)
    monkeypatch.setattr(output, "reference_key", lambda: "host")
    monkeypatch.setattr(gate, "table_hashes", lambda work: {"G": "c", "B": "d"})
    monkeypatch.setattr(gate, "phase_checks", dict)
    assert gate.main(["--tables", "--json"]) == 1
    assert json.loads(capsys.readouterr().out)["checks"] == {
        "G": False,  # host-specific hashes cannot override the common set
        "K": False,  # missing
        "B": False,  # unexpected
    }


def test_table_hashes_repeat_in_fresh_processes():
    cmd = [sys.executable, str(ROOT / "tools/gain_hash_gate.py"), "--tables", "--json"]
    expected = json.loads((ROOT / "tests/data/gain-hashes.json").read_text())["common"]
    assert set(expected) == TERMS
    for threads in (1, 4, 16):
        args = cmd if threads == 4 else [*cmd, "--threads", str(threads)]
        run = subprocess.run(args, check=False, text=True, capture_output=True)
        assert run.returncode == 0, run.stdout + run.stderr
        report = json.loads(run.stdout)
        assert report["pass"] and report["threads"] == threads
        assert report["hashes"] == expected
        assert set(report["checks"]) == TERMS | {"B-wrap", "apply-unwrap"}
