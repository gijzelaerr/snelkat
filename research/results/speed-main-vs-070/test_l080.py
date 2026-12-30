# SPDX-License-Identifier: MIT
"""Local tests with December receipts and stand-ins. No measurement set or wheel needed."""

import json

import l080 as l
import pytest

DEC = l.HERE / "receipts-72/l-score.json"


def inputs():
    m = json.loads(DEC.read_text())["M"]
    # The archive has the five scalar readings, not the raw catalogs or FITS.
    values = {k: v["value"] for k, v in m["bounds_430"]["measures"].items()}
    diff = m["t2"]["imgdiff"]
    for key in ("model_sum", "peak", "resid_rrms"):
        diff[f"{key}_ratio"] = diff[f"{key}_a"] / diff[f"{key}_b"]
    values["imgdiff"] = diff["diff_rms_over_resid_b"] = (
        diff["diff_rms"] / diff["resid_rrms_b"]
    )
    return values, m["images"]["final"], m["t2"]["comparator"], diff


def test_december_28_m():
    m = json.loads(DEC.read_text())["M"]
    reading = l.quality(*inputs())
    assert reading == {k: m[k] for k in ("bounds_430", "t2", "bounds_met")}
    measures = reading["bounds_430"]["measures"]
    assert {
        k: round(measures[k]["value"], places)
        for k, places in (
            ("flux_bdsf", 7),
            ("flux_m1", 7),
            ("imgdiff", 4),
            ("q1_f", 5),
            ("q2", 5),
        )
    } == {
        "flux_bdsf": 1.0000036,
        "flux_m1": 1.0000786,
        "imgdiff": 0.0365,
        "q1_f": 0.99980,
        "q2": 0.99986,
    }
    assert reading["bounds_met"] and len(reading["t2"]["checks"]) == 6
    assert all(reading["t2"]["checks"].values())


def test_both_sets_gate_and_missing_masks_cannot_agree():
    values, final, q, diff = inputs()
    assert not l.quality({**values, "q1_f": 1.0011}, final, q, diff)["bounds_met"]
    assert not l.quality(values, final, q, {**diff, "peak_ratio": 1.02})["bounds_met"]
    with pytest.raises(ValueError, match="non-finite"):
        l.quality(values, final, q, {**diff, "peak_ratio": float("nan")})
    final["mask_iteration"] = q["mask_iteration"] = None
    with pytest.raises(ValueError, match="mask_iteration"):
        l.quality(values, final, q, diff)


@pytest.mark.parametrize("line", ["threshold reached", "mask construction ended"])
def test_candidate_log(tmp_path, line):
    d = tmp_path / "selfcal/selfcal/ACJ0343M3917/final"
    d.mkdir(parents=True)
    (d / "image-report.json").write_text(json.dumps({"run": {"cycles": [{}] * 5}}))
    (d / "snelclean.log").write_text(f"auto-mask: {line} in major iteration 3\n")
    assert l.final_image(tmp_path) == {"mask_iteration": 3, "major_cycles": 5}


def test_wait_for_production_end_not_smoke_or_rounds(tmp_path, monkeypatch):
    g7 = tmp_path / "20261230-g7s12"
    g7.mkdir()
    (g7 / "rounds.json").touch()

    def finish(_):
        l.save(g7 / "DONE", root=str(g7), rc=1)

    monkeypatch.setattr(l.time, "sleep", finish)
    l.wait_for_g7(tmp_path, g7)
    assert l.r.jl(tmp_path / "g7-end.json")["marker"]["rc"] == 1
    l.save(g7 / "DONE", root=str(g7) + "-smoke", rc=0)
    with pytest.raises(ValueError, match="marker"):
        l.wait_for_g7(tmp_path, g7)


def test_smoke_requires_released_holds_and_matching_inputs(tmp_path, monkeypatch):
    monkeypatch.setattr(l, "SMOKE_ROOT", tmp_path, raising=False)
    monkeypatch.setattr(l, "harness", lambda: {"driver": "a"})
    l.save(tmp_path / "inputs.json", harness=l.harness())
    for phase, grant in l.BOOKINGS.items():
        l.save(
            tmp_path / f"hold-{phase}.json",
            grant=grant,
            root=str(tmp_path),
            inputs=l.r.sha(tmp_path / "inputs.json"),
        )
    marker = tmp_path / "DONE"
    marker.write_text("date score rc=1\n")
    with pytest.raises(ValueError, match="smoke"):
        l.clearance()
    marker.write_text("date CHAIN-END rc=0\n")
    assert l.clearance()["harness"] == l.harness()
    l.save(tmp_path / "inputs.json", harness=l.harness(), changed=True)
    with pytest.raises(ValueError, match="smoke"):
        l.clearance()


def test_quota_does_not_round_down(monkeypatch):
    for extra in (0, 1):
        monkeypatch.setattr(
            l,
            "output",
            lambda *_, extra=extra: f"/data {(9700 - 260) * 1048576 + extra}*",
        )
        if extra:
            with pytest.raises(ValueError, match="quota"):
                l.need(260)
        else:
            l.need(260)


@pytest.fixture
def production(tmp_path, monkeypatch):
    monkeypatch.setattr(l, "ROOT", tmp_path, raising=False)
    monkeypatch.setattr(l, "SMOKE", False, raising=False)
    monkeypatch.setattr(l.os, "nice", lambda _: 19, raising=False)
    monkeypatch.setattr(l, "candidate", dict)
    monkeypatch.setattr(l, "harness", dict)
    monkeypatch.setattr(l, "reference", dict)
    monkeypatch.setattr(l.r, "PY", l.PY)
    monkeypatch.setattr(l.r, "TARGET", tmp_path / "R/target.ms")
    monkeypatch.setattr(l.r, "sh", lambda _: None)
    l.save(tmp_path / "inputs.json", harness={}, wheel={}, sha256={})
    monkeypatch.setattr(l, "clearance", lambda: l.r.jl(tmp_path / "inputs.json"))
    (tmp_path / "g7-end.json").touch()
    (tmp_path / "paper.json").touch()
    return tmp_path


def test_failure_still_fingerprints_and_cannot_repeat(production, monkeypatch):
    calls = []

    def fail():
        calls.append("arm")
        raise ValueError("failed")

    monkeypatch.setenv("RANG_HEAVY_LOCK_HELD", l.BOOKINGS["arm"])
    monkeypatch.setattr(l, "run_m", fail)
    monkeypatch.setattr(l, "fingerprint", calls.append)
    with pytest.raises(ValueError, match="failed"):
        l.held("arm")
    with pytest.raises(FileExistsError):
        l.held("arm")
    assert calls == ["arm", "after"]


def test_hold_receipt_preserves_score(production, monkeypatch):
    monkeypatch.setenv("RANG_HEAVY_LOCK_HELD", l.BOOKINGS["score"])
    monkeypatch.setattr(
        l, "score", lambda: l.save(production / "score.json", **l.quality(*inputs()))
    )
    l.held("score")
    assert l.r.jl(production / "score.json")["bounds_met"]
    assert l.r.jl(production / "hold-score.json")["grant"] == "16:64"


def test_cleanup_after_score_only(tmp_path):
    for name in ("R/run.ms", "R/target.ms", "post/score-R.ms", "Q/out"):
        (tmp_path / name).mkdir(parents=True)
    with pytest.raises(ValueError, match="scores missing"):
        l.cleanup(tmp_path)
    l.save(tmp_path / "score.json", bounds_met=False)
    l.cleanup(tmp_path)
    assert not (tmp_path / "R/run.ms").exists()
    assert not (tmp_path / "post/score-R.ms").exists()
    assert (tmp_path / "R/target.ms").is_dir()
    assert (tmp_path / "Q/out").is_dir()
