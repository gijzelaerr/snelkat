# SPDX-License-Identifier: MIT
"""Reproducers for research/results/silent-failures."""

import json
import shutil
from contextlib import nullcontext
from hashlib import sha256
from unittest.mock import Mock

import numpy as np
import pytest
from astropy.io import fits
from snel import (
    cal_pol,
    check,
    core_cli,
    core_compare,
    core_pipeline,
    line_imcontsub,
    report,
)
from snel.formats import flagversions, weightversions


def test_check_must_run_a_step(tmp_path, monkeypatch):
    monkeypatch.setattr(check, "host_lock", nullcontext)
    log = tmp_path / "steps.json"
    code = check.main(
        ["--rust", "--only", "pytest", "--json", str(log)],
        runner=lambda *_: pytest.fail("unexpected step"),
        root=tmp_path,
    )
    assert code != 0, log.read_text(encoding="utf-8")


def test_run_cannot_drop_forced_stage(tmp_path):
    config = tmp_path / "config.yaml"
    config.write_text(
        "version: 1\nrun: {stages: []}\naverage: {chanbin: 2}\n", encoding="utf-8"
    )
    try:
        code = core_cli.main(
            [
                "--no-receipt",
                "run",
                str(config),
                str(tmp_path / "missing.ms"),
                "--force",
                "image",
            ]
        )
    except SystemExit as exc:
        code = exc.code
    assert code != 0


def test_backends_requires_suites(tmp_path):
    paths = [tmp_path / name for name in ("reference", "candidate", "result.json")]
    verdict = core_compare.run("backends", paths)
    assert not verdict["passed"], verdict
    for root in paths[:2]:
        root.mkdir()
    # A log is excluded, so the two suites still hold nothing to compare.
    (paths[0] / "run.log").write_text("", encoding="utf-8")
    assert not core_compare.run("backends", paths)["passed"]
    for root in paths[:2]:
        (root / "values.json").write_text('{"tv": 1.0}', encoding="utf-8")
    assert core_compare.run("backends", paths)["passed"]


def _weight_runs(tmp_path):
    """The protocol's 21 oracle records, one selected row each."""
    oracle = tmp_path / "oracle"
    oracle.mkdir()
    weights = np.zeros((1, 1025, 4), np.float32)
    weights[0, 1024, [0, 3]] = 2.0
    check = {"max_abs_pixel_difference": 0.0, "header_max_relative_difference": 0.0}
    jobs, repeats, extra = core_compare.weights_expected_runs()
    assert len(jobs + repeats + extra) == 21
    for name in jobs + repeats + extra:
        label = None if name in extra else name.removesuffix("--repeat")
        record = {
            "name": name,
            "archive_label": label,
            "archive_checks": {"dirty": check, "psf": check} if label else {},
        }
        (oracle / f"{name}.json").write_text(json.dumps(record), encoding="utf-8")
        np.savez(
            oracle / f"{name}.npz",
            IMAGING_WEIGHT_SPECTRUM=weights,
            FIELD_ID=[0],
            ANTENNA1=[0],
            ANTENNA2=[1],
            DATA_DESC_ID=[0],
            dirty_pixels=np.ones(2),
            psf_pixels=np.ones(2),
        )
    return oracle


@pytest.mark.parametrize(
    "lost, failed",
    [
        (None, set()),
        ("unit-compact", {"archive_pass", "structure_pass"}),
        ("clean-full--natural", {"structure_pass"}),
        ("clean-full--repeat", {"structure_pass", "repeat_pattern_pass"}),
        ("clean-full", {"archive_pass", "structure_pass", "repeat_pattern_pass"}),
    ],
)
def test_weights_needs_every_run_of_the_protocol(tmp_path, lost, failed):
    oracle = _weight_runs(tmp_path)
    if lost:
        (oracle / f"{lost}.json").unlink()
    verdict = core_compare.run("weights", [str(tmp_path), "--oracle-only"])
    assert {k for k, v in verdict["counts"].items() if not v} == failed
    assert verdict["passed"] is (not failed) and verdict["exit"] == bool(failed)
    summary = json.loads((tmp_path / "precondition.json").read_text(encoding="utf-8"))
    assert summary["summary"]["missing_runs"] == ([lost] if lost else [])


def _passing_job(run, tolerance):
    names = ("stokes_i_exact", "stokes_weight_exact", "weights_pass", "sums_pass")
    return {
        **dict.fromkeys((*names, "weights_identical", "pass"), True),
        "mode": core_compare._run_mode(run),
        "weights_max_relative_difference": 0.0,
        "sums": {"WSCVWSUM": {"relative_difference": 0.0}},
    }


def test_weights_refuses_a_repeat_without_its_first_run(tmp_path, monkeypatch):
    """All 21 runs and a repeat of a run that is not there."""
    oracle = _weight_runs(tmp_path)
    record = json.loads((oracle / "clean-full--repeat.json").read_text("utf-8"))
    record["name"] = "stale--repeat"
    (oracle / "stale--repeat.json").write_text(json.dumps(record), encoding="utf-8")
    shutil.copy(oracle / "clean-full--repeat.npz", oracle / "stale--repeat.npz")
    verdict = core_compare.run("weights", [str(tmp_path), "--oracle-only"])
    assert verdict["exit"] == 1 and not verdict["passed"], verdict
    assert verdict["counts"]["repeat_pattern_pass"] is False
    summary = json.loads((tmp_path / "precondition.json").read_text(encoding="utf-8"))
    assert summary["summary"]["unmatched_repeats"] == ["stale--repeat"]

    # The full comparison refuses it too, with every job itself passing.
    monkeypatch.setattr(core_compare, "weights_core_job", _passing_job)
    argv = [str(tmp_path), "--tolerance", "1e-6"]
    assert core_compare.run("weights", argv)["exit"] == 1
    (oracle / "stale--repeat.json").unlink()
    assert core_compare.run("weights", argv)["exit"] == 0


@pytest.mark.parametrize("fault", ["pattern", "briggs", "natural", "swapped"])
def test_weights_full_checks_repeats_and_modes(tmp_path, monkeypatch, fault):
    oracle = _weight_runs(tmp_path)
    monkeypatch.setattr(core_compare, "weights_core_job", _passing_job)
    if fault == "pattern":
        # Both spectra have a nonzero selected weight, in different channels.
        for suffix in ("", "--repeat"):
            path = oracle / f"clean-full{suffix}.npz"
            with np.load(path) as data:
                arrays = dict(data)
            weights = np.zeros((1, 1026, 4), np.float32)
            weights[0, 1025 if suffix else 1024, [0, 3]] = 2
            arrays["IMAGING_WEIGHT_SPECTRUM"] = weights
            np.savez(path, **arrays)
    else:
        for path in oracle.glob("*.json"):
            record = json.loads(path.read_text())
            if fault == "swapped":
                if record["name"] != "clean-full--natural":
                    continue
                record["mode"] = "uniform"
            else:
                record["mode"] = fault
            path.write_text(json.dumps(record))
    verdict = core_compare.run("weights", [str(tmp_path), "--tolerance", "1e-6"])
    assert verdict["exit"] == 1 and not verdict["passed"]
    assert not core_compare.run("weights", [str(tmp_path), "--oracle-only"])["passed"]


@pytest.mark.parametrize(
    "name", ["clean-full", "clean-full--repeat", "clean-full--uniform"]
)
def test_weights_archive_label_must_match_run(tmp_path, name):
    path = _weight_runs(tmp_path) / f"{name}.json"
    record = json.loads(path.read_text())
    record["archive_label"] = "unit-compact"
    record["archive_checks"] = json.loads(
        (path.parent / "unit-compact.json").read_text()
    )["archive_checks"]
    path.write_text(json.dumps(record))
    verdict = core_compare.run("weights", [str(tmp_path), "--oracle-only"])
    assert verdict["exit"] == 1 and not verdict["counts"]["archive_pass"]


@pytest.mark.parametrize(
    "name, channels",
    [
        ("unit-compact", 0),
        ("unit-compact", 1024),
        ("unit-compact", 1025),
        ("clean-full--repeat", 1024),
    ],
)
def test_weights_requires_nonzero_in_band(tmp_path, name, channels):
    path = _weight_runs(tmp_path) / f"{name}.npz"
    with np.load(path) as data:
        arrays = dict(data)
    arrays["IMAGING_WEIGHT_SPECTRUM"] = np.zeros((1, channels, 4), np.float32)
    np.savez(path, **arrays)
    verdict = core_compare.run("weights", [str(tmp_path), "--oracle-only"])
    assert verdict["exit"] == 1 and not verdict["counts"]["structure_pass"]


def test_weights_compare_without_runs_fails(tmp_path):
    verdict = core_compare.run("weights", [str(tmp_path), "--tolerance", "1e-6"])
    assert verdict["exit"] == 1 and not verdict["passed"], verdict
    assert not any(verdict["counts"]["criteria"].values())


def test_weights_requires_oracles(tmp_path):
    verdict = core_compare.run("weights", [str(tmp_path), "--oracle-only"])
    assert not verdict["passed"], verdict


def test_weights_failed_structure_exits_nonzero(tmp_path):
    oracle = tmp_path / "oracle"
    oracle.mkdir()
    (oracle / "bad.json").write_text(
        json.dumps({"name": "bad", "archive_label": None}), encoding="utf-8"
    )
    np.savez(
        oracle / "bad.npz",
        IMAGING_WEIGHT_SPECTRUM=np.ones((1, 1, 4)),  # cross hands must be zero
        FIELD_ID=[0],
        ANTENNA1=[0],
        ANTENNA2=[1],
        DATA_DESC_ID=[0],
    )
    verdict = core_compare.run("weights", [str(tmp_path), "--oracle-only"])
    assert verdict["exit"] != 0 and not verdict["passed"], verdict


@pytest.fixture
def injection_archive():
    trial = {"case": "burst-s1", "controls": {"selected_policy": {"trial": "clean"}}}
    return {
        "clean_reference": {},
        "cases": [trial],
        "post_selection_candidate_recovery": [],
        "configuration": {
            "seed": 1,
            "strengths_inverse_weight_units": [1],
            "patterns": ["burst"],
            "time_interval": 1,
            "freq_interval": 1,
            "iterations": 1,
            "clean_split_seed": 2,
        },
    }


def test_injections_requires_checks_for_each_case(injection_archive):
    archive = injection_archive
    result = core_compare.injections_compare(dict(archive), archive)
    assert not result["passed"], result
    checks = dict.fromkeys(core_compare.INJ_CHECKS, True)
    core = {**archive, "injection_checks": {"burst-s1": checks}}
    assert core_compare.injections_compare(core, archive)["passed"]
    core["injection_checks"] = {"burst-s1": {**checks, "data_equal": False}}
    assert not core_compare.injections_compare(core, archive)["passed"]
    del core["injection_checks"]["burst-s1"]["data_equal"]
    assert not core_compare.injections_compare(core, archive)["passed"]
    nothing = {**archive, "cases": []}
    assert not core_compare.injections_compare(nothing, nothing)["passed"]


def test_injections_distinguishes_null_from_missing_configuration(injection_archive):
    checks = dict.fromkeys(core_compare.INJ_CHECKS, True)
    injection_archive["configuration"]["seed"] = None
    core = {**injection_archive, "injection_checks": {"burst-s1": checks}}
    assert core_compare.injections_compare(core, injection_archive)["passed"]
    core["configuration"] = dict(injection_archive["configuration"])
    del core["configuration"]["seed"]
    result = core_compare.injections_compare(core, injection_archive)
    assert not result["passed"] and not result["configuration_equal"]["seed"]


@pytest.mark.parametrize("value", ["false", 1])
def test_injections_requires_true_booleans(injection_archive, value):
    checks = dict.fromkeys(core_compare.INJ_CHECKS, True)
    checks["data_equal"] = value
    core = {**injection_archive, "injection_checks": {"burst-s1": checks}}
    result = core_compare.injections_compare(core, injection_archive)
    assert not result["passed"] and result["failures"]


@pytest.mark.parametrize(
    "fault",
    [
        None,
        "short_flags",
        "no_stages",
        "short_stage",
        "extra_stage",
        "truncated",
        "renamed",
        "wrong_count",
        "missing_stages",
        "missing_steps",
        "missing_ms",
        "empty_ms",
        "lock_only",
    ],
)
def test_flags_requires_matching_shapes_and_stages(tmp_path, fault):
    core, host, oracle = (tmp_path / p for p in ("core", "host", "oracle"))
    hashes = {}
    for label in core_compare.FLAG_CONTROLS:
        c, h, o = core / label, host / "native" / label, oracle / label
        for directory in (c, h, o):
            directory.mkdir(parents=True)
        flags = np.zeros((2, 1, 4), bool)
        np.savez(
            c / "flags.npz",
            FLAG=flags[:1] if fault == "short_flags" else flags,
            added=flags,
        )
        np.savez(h / "frozen-proposal.npz", added=flags)
        stages = {"window": flags[:1] if fault == "short_stage" else flags}
        if fault == "extra_stage":
            stages["other"] = flags
        np.savez(c / "stages.npz", **stages)
        np.savez(
            o / "stages.npz", **({} if fault == "no_stages" else {"window": flags})
        )
        for directory in (c, o):
            np.savez(directory / "intensity.npz", intensity=np.ones(2, np.float32))
        hashes[label] = {}
        for name in ("before-native.npz", "after-native.npz"):
            np.savez(h / name, FLAG=flags)
            hashes[label][name] = sha256((h / name).read_bytes()).hexdigest()
        ms = h / "diagnostic.ms"
        if fault != "missing_ms":
            ms.mkdir()
        if fault == "lock_only":
            (ms / "table.lock").touch()
        if fault in ("missing_ms", "empty_ms", "lock_only"):
            hashes[label]["diagnostic.ms"] = sha256(b"").hexdigest()
        else:
            (ms / "table.dat").write_bytes(b"input")
            hashes[label]["diagnostic.ms"] = core_compare.tree_sha256(ms)
    receipt = {"host_hashes": hashes, "archive_added_count": dict.fromkeys(hashes, 0)}
    names = ["window", "second"] if fault == "truncated" else ["window"]
    if fault == "renamed":
        names = ["other"]
    steps = 2 if fault == "wrong_count" else len(names)
    for directory, control in (
        (core, {} if fault == "missing_steps" else {"steps": steps}),
        (oracle, {} if fault == "missing_stages" else {"stages": names}),
    ):
        receipt["controls"] = dict.fromkeys(hashes, control)
        (directory / "receipt.json").write_text(json.dumps(receipt), encoding="utf-8")
    result = core_compare.flags_run(core, host, oracle, tmp_path)
    assert result["pass"] is (fault is None), result["criteria"]
    if fault in ("missing_ms", "empty_ms", "lock_only"):
        assert not result["criteria"]["5"]["pass"]
    elif fault:
        assert not result["criteria"]["1" if fault == "short_flags" else "3"]["pass"]
    json.dumps(result)


def test_continuum_reports_underdetermined_pixel(tmp_path):
    # Six samples for four coefficients, but no support for the last basis function.
    cube, mask = tmp_path / "flat.fits", tmp_path / "mask.fits"
    header = fits.Header(
        {"CTYPE3": "FREQ", "CRVAL3": 1e9, "CRPIX3": 1.0, "CDELT3": 1e6}
    )
    fits.writeto(cube, np.ones((12, 1, 1)), header)
    fits.writeto(mask, (np.arange(12) >= 6).astype(np.uint8)[:, None, None], header)
    result = line_imcontsub.subtract(
        cube, mask=mask, order=1, segments_kms=1200, jitter=False
    )
    line = fits.getdata(result["line"]).ravel()
    assert result["underdetermined"] == 1, (result, line)
    assert np.isnan(line[-1]) and np.allclose(line[:6], 0, atol=1e-9)


@pytest.mark.parametrize("error", [OSError, ValueError])
def test_pipeline_rejects_weight_io_error(error):
    table = Mock()
    table.getcol.side_effect = error("short read of table.f3_TSM1")
    with pytest.raises(OSError, match=r"x\.ms: WEIGHT_SPECTRUM.*row 0.*table\.f3_TSM1"):
        core_pipeline._weight_spectrum_state("x.ms", table, np.array([0]), (2, 4))


@pytest.mark.parametrize("with_data", [True, False])
def test_weight_backup_rejects_weight_io_error(tmp_path, with_data):
    def read(column, start, count):
        if column == "DATA" and not with_data:
            raise KeyError(column)
        if column == "WEIGHT_SPECTRUM":
            raise OSError("truncated table.f3_TSM1")
        return {
            "DATA": np.ones((1, 2, 4), np.complex64),
            "WEIGHT": np.ones((1, 4), np.float32),
            "DATA_DESC_ID": np.array([0]),
        }[column]

    ms = tmp_path / "x.ms"
    with pytest.raises(OSError, match=r"x\.ms: WEIGHT_SPECTRUM.*row 0.*table\.f3_TSM1"):
        weightversions.save(ms, "before", read, ["WEIGHT", "WEIGHT_SPECTRUM"], 1)
    assert not weightversions.exists(ms, "before")


def test_receptor_angles_require_readable_feed_types(tmp_path, monkeypatch):
    def read(name, *rows):
        if name == "POLARIZATION_TYPE":
            raise OSError("damaged FEED column")
        return {"NAME": ["m000"], "ANTENNA_ID": [0], "RECEPTOR_ANGLE": [[0.1, 0.2]]}[
            name
        ]

    table = Mock(columns=["POLARIZATION_TYPE"], nrows=1, getcol=read)
    monkeypatch.setattr(cal_pol.core_ms, "open_table", lambda path: nullcontext(table))
    try:
        angles = cal_pol.receptor_angles(tmp_path)
    except (OSError, ValueError):
        return
    assert not angles.size, f"accepted angles {angles} without verifying linear feeds"


def test_model_write_requires_actual_average(tmp_path, monkeypatch):
    prefix = tmp_path / "image"
    img = {
        "average_channels": 8,
        "average_channels_max_loss": 0.01,
        "channels_out": 1,
        "extra_args": [],
        "wgridder_accuracy": 1e-6,
    }
    write = Mock()
    monkeypatch.setattr(core_pipeline.core_model, "write_model_data", write)
    (tmp_path / "image-report.json").write_text('{"averaging":', encoding="utf-8")
    try:
        core_pipeline.write_model(img, tmp_path / "x.ms", 0, prefix)
    except (OSError, ValueError, core_pipeline.Refused):
        return
    assert not write.called, write.call_args


def test_report_rejects_truncated_state(tmp_path):
    (tmp_path / "state.json").write_text('{"stages":', encoding="utf-8")
    assert report.main([str(tmp_path), "--no-ms"]) != 0


def test_report_identifies_unreadable_calibration_table(tmp_path):
    path = tmp_path / "calibrate" / "gain.G"
    path.mkdir(parents=True)
    (path / "table.dat").write_bytes(b"cut")
    calibration = report.calibration(tmp_path)
    assert any("error" in t for t in calibration["tables"]), calibration


@pytest.mark.parametrize("kind", ["flag", "weight"])
def test_restore_requires_readable_stage_state(tmp_path, monkeypatch, kind):
    ms = tmp_path / "x.ms"
    ms.mkdir()
    run = core_pipeline.default_run_dir(ms)
    run.mkdir()
    (run / "state.json").write_text('{"stages":', encoding="utf-8")
    versions = flagversions if kind == "flag" else weightversions
    monkeypatch.setattr(versions, "exists", lambda *_: True)
    restore = Mock(return_value={"columns": ["WEIGHT"], "spread": []})
    monkeypatch.setattr(core_pipeline.core_writeback, f"restore_{kind}s", restore)
    try:
        core_cli.main(
            [f"{kind}versions", str(ms), "restore", "original", "--no-backup"]
        )
    except SystemExit as exc:
        assert exc.code != 0
    assert not restore.called, restore.call_args
