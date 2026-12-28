# SPDX-License-Identifier: MIT
"""Issue #104: the small calibration gate must work on both CI runners."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TERMS = {"K", "G", "B", "F", "Gpol", "KCROSS", "Xf", "Df", "Sd"}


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
    assert gate.main(["--tables", "--json"]) == 1
    assert json.loads(capsys.readouterr().out)["checks"] == {
        "G": True,  # platform override
        "K": False,  # missing
        "B": False,  # unexpected
    }


def test_table_hashes_repeat_in_fresh_processes():
    cmd = [sys.executable, str(ROOT / "tools/gain_hash_gate.py"), "--tables", "--json"]
    hashes = []
    for _ in range(2):
        run = subprocess.run(cmd, check=False, text=True, capture_output=True)
        assert run.returncode == 0, run.stdout + run.stderr
        report = json.loads(run.stdout)
        assert report["pass"] and report["threads"] == 4
        assert set(report["hashes"]) == TERMS
        hashes.append(report["hashes"])
    assert hashes[0] == hashes[1]
