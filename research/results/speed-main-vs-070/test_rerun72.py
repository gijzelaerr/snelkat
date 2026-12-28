# SPDX-License-Identifier: MIT
"""rerun72.py without nash: the scoring and the deletion, on receipts and stand-ins."""

import json
import tarfile
from pathlib import Path

import pytest
import rerun72 as r

RECEIPTS = r.RES / "fast-subminor-r3/receipts/run-20261224-receipts.tar.gz"
FIVE = {"q1_f": 1.0, "q2": 1.0, "flux_m1": 1.0, "flux_bdsf": 1.0, "imgdiff": 0.03}
DIFF = {
    "model_sum_ratio": 1.0,
    "diff_rms_over_resid_b": 0.03,
    "resid_rrms_ratio": 1.0,
    "peak_ratio": 1.0,
}
FINAL = {"mask_iteration": 3, "major_cycles": 5}


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))


@pytest.fixture
def uhf(tmp_path, monkeypatch):
    for module in (r, r.speed, r.fsd):
        monkeypatch.setattr(module, "T", tmp_path)
    monkeypatch.setattr(r, "W38", tmp_path / "w38")
    for name in r.RUNS:
        hashes = {"final/image.fits": name[0], "gains": name}
        res = {"rc": 0, "valid": True, "arm": name[0], "hashes": hashes}
        write(tmp_path / name / "result.json", res)
        for k in ("F", "N", "cat"):
            write(tmp_path / f"post-{name}/post/{k}-R.json", {})
    for q in r.Q38:
        for k in ("F", "N", "cat"):
            write(tmp_path / f"w38/post-{q}/post/{k}-Q.json", {})
    changed = {}

    def pair(P, a, b):
        write(P / f"diff-{a}-{b}.json", {**DIFF, **changed.get((a, "t2"), {})})
        return {**FIVE, **changed.get(a, {})}

    monkeypatch.setattr(r.scatter, "pair", pair)
    monkeypatch.setattr(r.r3rf, "wsc_final", lambda d: FINAL)
    monkeypatch.setattr(r.fsd, "images", lambda d: {"final": FINAL})
    return tmp_path, changed


def scored(root):
    r.score()
    return json.loads((root / "score.json").read_text())


def test_rounds_that_differ_are_scored(uhf):
    root, _ = uhf
    assert r.to_score() == ["V-r1", "M-r1"]  # gains differ, the FITS do not
    res = json.loads((root / "M-r3/result.json").read_text())
    res["hashes"]["final/image.fits"] = "other"
    write(root / "M-r3/result.json", res)
    assert r.to_score() == ["V-r1", "M-r1", "M-r3"]


@pytest.mark.parametrize(
    "change,met",
    [
        ({}, {"V": True, "M": True}),
        ({"M-r1": {"flux_m1": 1.0021}}, {"V": True, "M": False}),
        ({("M-r1", "t2"): {"model_sum_ratio": 1.02}}, {"V": True, "M": False}),
        ({"V-r1": {"imgdiff": 0.11}}, {"V": False, "M": True}),
    ],
)
def test_the_bounds_gate_main(uhf, change, met):
    root, changed = uhf
    changed.update(change)
    answer = scored(root)
    assert answer["bounds_met"] == met
    assert answer["speed_figure_counts"] == met["M"]
    assert len(answer["against_Q38"]) == 6 and "not for the paper" in answer["label"]


def test_a_missing_round_does_not_count(uhf):
    root, _ = uhf
    (root / "V-r2/result.json").unlink()
    assert not scored(root)["speed_figure_counts"]


def test_clean_removes_only_this_roots_copies(uhf, tmp_path_factory):
    root, _ = uhf
    for name in ("target-flagged.ms", "smoke.ms", "kept.ms"):
        (root / "K" / name).mkdir(parents=True)
    with pytest.raises(SystemExit, match="nothing removed"):
        r.clean()
    write(root / "score.json", {})
    write(root / "compare.json", {})
    r.clean()
    assert [p.name for p in (root / "K").iterdir()] == ["kept.ms"]
    other = tmp_path_factory.mktemp("other")
    (root / "K/smoke.ms").symlink_to(other, target_is_directory=True)
    with pytest.raises(SystemExit, match="not in this root"):
        r.clean()
    assert other.exists()


def test_l_band_reads_the_recorded_runs(tmp_path, monkeypatch, capsys):
    """R3's receipts of 24 December, RF in main's place: its published numbers again."""
    with tarfile.open(RECEIPTS) as tar:
        tar.extractall(tmp_path, filter="data")
    names = {"V": "R-img", "M": "RF-img"}
    for arm, old in names.items():
        (tmp_path / f"arms/{old}").rename(tmp_path / f"arms/{arm}")
        (tmp_path / f"score-{old}").rename(tmp_path / f"score-{arm}")
        write(tmp_path / f"venv-{arm}/BUILD", {"commit": {"V": "3e354051", "M": "72c1b796"}[arm]})  # fmt: skip
    monkeypatch.setattr(r, "L", tmp_path)
    monkeypatch.setattr(r, "T", tmp_path)
    monkeypatch.setattr(r.r3rf, "wsc_final", lambda d: FINAL)
    monkeypatch.setattr(r.fsd, "images", lambda d: {"final": FINAL})
    r.l_score()
    answer = json.loads((tmp_path / "score.json").read_text())
    assert answer["speed_figure_counts"] and "single pair" in answer["pairs"]
    assert answer["M_over_V"]["wall_s"] == pytest.approx(4246.75 / 4219.64)
    measures = answer["M"]["bounds_430"]["measures"]
    assert measures["q1_f"]["value"] == pytest.approx(0.999764, abs=1e-6)
    assert answer["M"]["t2"]["imgdiff"]["model_sum_ratio"] == pytest.approx(1.00062, abs=1e-5)  # fmt: skip


def test_preflight_names_what_is_missing(capsys):
    with pytest.raises(SystemExit) as stop:
        r.preflight()
    told = json.loads(capsys.readouterr().out)
    assert stop.value.code == 1 and not told["wrong"]
    assert any("q38-1" in p for p in told["missing"])


def test_both_arms_have_the_rows_configuration(tmp_path):
    for arm in "VM":
        r.r3rf.write_cfg(arm, tmp_path / arm)
        assert (tmp_path / arm).read_text() == Path(r.r3rf.CFG).read_text()
        assert "fast-subminor" not in (tmp_path / arm).read_text()
    assert "fast-subminor" not in Path(r.speed.CFG).read_text()
