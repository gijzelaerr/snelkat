# SPDX-License-Identifier: MIT
import json
from hashlib import sha256

import numpy as np
import pytest
from snel import core_compare
from snel.core_compare import compare, key_and_parent


def classify(path):
    key, parent = key_and_parent(path)
    if key == "seconds":
        return "excluded"
    if key == "noise":
        return "reported"
    if key == "benefit":
        return "difference"
    if key in ("tv",) or parent == "losses":
        return "float"
    return "exact"


def test_classes_and_failures():
    archived = {
        "seconds": 5.0,
        "trial": "a",
        "tv": 1.0,
        "losses": {"train": 2.0, "test": None},
        "benefit": 1e-13,
        "noise": 1e-17,
        "items": [{"tv": 3.0}],
    }
    core = {
        "trial": "a",
        "tv": 1.0 + 1e-12,
        "losses": {"train": 2.0, "test": None},
        "benefit": 5e-13,
        "noise": 9e-17,
        "items": [{"tv": 3.0}],
    }
    report = compare(archived, core, classify)
    assert report["failures"] == []
    assert report["excluded"] == 1
    assert report["classes"]["reported"]["max_rel"] > 1
    core["items"][0]["tv"] = 3.1
    core["trial"] = "b"
    del core["losses"]
    failures = compare(archived, core, classify)["failures"]
    paths = sorted(str(f["path"]) for f in failures)
    assert paths == sorted([str(["items", 0, "tv"]), str(["trial"]), str(["losses"])])


def test_key_and_parent_skip_indices():
    assert key_and_parent(["cases", 0, "losses", "train"]) == ("train", "losses")
    assert key_and_parent(["cases", 3]) == ("cases", None)


@pytest.mark.parametrize("empty", [{}, {"seconds": 1}, {"noise": 2}, {"tv": []}])
def test_compare_requires_a_judged_value(empty):
    assert compare(empty, empty, classify)["failures"]
    complete = {**empty, "trial": "clean"}
    assert not compare(complete, complete, classify)["failures"]


@pytest.mark.parametrize(
    "name, keys, result",
    [
        (
            "actions",
            core_compare.ACT_CONFIG_EQUAL,
            {"selected": {"trial": "clean"}, "actions": [{"trial": "clean"}]},
        ),
        (
            "prospective",
            core_compare.PRO_CONFIG_EQUAL,
            {"cases": [{"case_id": 1, "selected": {}}]},
        ),
        ("signal", core_compare.SIG_CONFIG_EQUAL, {"common_TEST_samples": 1}),
    ],
)
def test_missing_configuration_keys_are_not_equal(tmp_path, name, keys, result):
    paths = [tmp_path / p for p in ("core.json", "oracle.json", "receipt.json")]
    config = dict.fromkeys(keys, 1)

    def check():
        for path in paths[:2]:
            path.write_text(json.dumps({**result, "configuration": config}))
        return core_compare.run(name, paths)

    del config[keys[0]]
    bad = check()
    assert not bad["passed"] and bad["exit"] == 1
    assert not json.loads(paths[2].read_text())["configuration_equal"][keys[0]]
    config[keys[0]] = 1
    assert check()["passed"]


# --- Task P9 (research/p9-cli.md): the engine holds every comparator.


def test_tolerance_table_accumulated_reports_and_reason():
    from snel.core_compare import INJ_TOLERANCES, injections_classify

    archived = {
        "polar_gauge_gain_mse_to_clean": 1e-13,
        "target_train_occupancy": 0.5,
        "tv": 2.0,
        "nested": {"a": 1},
    }
    core = {
        "polar_gauge_gain_mse_to_clean": 9e-13,  # abs 8e-13 <= 1e-12: passes
        "target_train_occupancy": 0.5 * (1 + 1e-11),  # 1e-11 > 1e-12: fails
        "tv": 2.0 * (1 + 1e-10),  # 1e-10 <= 1e-9: passes
        "nested": 3,
    }
    report = {"classes": {}, "excluded": 0, "failures": []}
    for key, value in archived.items():
        compare(
            value,
            core[key],
            injections_classify,
            root=[key],
            tolerances=INJ_TOLERANCES,
            report=report,
            not_dict="missing or not a dict",
        )
    assert sorted(report["classes"]) == ["distance", "float", "injection_float"]
    reasons = {
        str(f["path"]): f.get("reason", f.get("class")) for f in report["failures"]
    }
    assert reasons == {
        str(["target_train_occupancy"]): "injection_float",
        str(["nested"]): "missing or not a dict",
    }


def test_injections_classify_takes_the_key_before_a_trailing_index():
    from snel.core_compare import injections_classify

    assert injections_classify(["cases", 0, "delta_abs_jy_quantiles", 2]) == (
        "injection_float"
    )
    assert injections_classify(["cases", 0, "losses", "train"]) == "float"


def test_unwrap_reads_the_new_archive_and_the_legacy_layouts():
    from snel.core_compare import unwrap

    result = {"x": 1}
    assert unwrap({"schema": "snel.archive", "version": 1, "result": result}) is result
    assert unwrap({"raw_result": result}, "raw_result") is result
    assert unwrap(result, "raw_result") is result
    assert unwrap(result) is result


@pytest.mark.parametrize(
    "empty", [{}, {"records": []}, {"status": "ok"}, {"condition": 1}]
)
def test_imaging_requires_judged_values(tmp_path, empty):
    source = tmp_path / "result.json"
    source.write_text(json.dumps(empty))
    result = core_compare.run(
        "imaging", [str(source), str(source), str(tmp_path / "receipt.json")]
    )
    assert result["exit"] == 1 and not result["passed"] and result["failures"]


@pytest.mark.parametrize(
    "name, key, config",
    [
        ("actions", "actions", core_compare.ACT_CONFIG_EQUAL),
        ("prospective", "cases", core_compare.PRO_CONFIG_EQUAL),
        ("trend", "records", ()),
    ],
)
@pytest.mark.parametrize("empty", [[], None])
def test_unrelated_values_cannot_replace_trials(tmp_path, name, key, config, empty):
    result = {
        "tv": 1.0,
        "selected": {"trial": "clean"},
        "configuration": dict.fromkeys(config, 1),
    }
    if empty is not None:
        result[key] = empty
    core, oracle, receipt = [
        tmp_path / p for p in ("core.json", "oracle.json", "out.json")
    ]
    core.write_text(json.dumps(result))
    oracle.write_text(json.dumps({"schema": "snel.archive", "result": result}))
    verdict = core_compare.run(name, [core, oracle, receipt])
    assert verdict["exit"] == 1 and not verdict["passed"]
    assert any(f["path"] == [key] for f in json.loads(receipt.read_text())["failures"])


def test_run_returns_the_verdict_contract(tmp_path, capsys):
    result = tmp_path / "result.json"
    oracle = tmp_path / "oracle.json"
    data = {"records": [{"tv": 1.0}]}
    result.write_text(json.dumps(data))
    oracle.write_text(json.dumps({"raw_result": data}))
    verdict = core_compare.run(
        "trend", [str(result), str(oracle), str(tmp_path / "r.json")]
    )
    assert set(verdict) == {"name", "exit", "passed", "failures", "counts", "receipt"}
    assert verdict["passed"] is True and verdict["exit"] == 0
    assert verdict["counts"] == {"classes": {"exact": 1}, "excluded": 0}
    assert json.loads(capsys.readouterr().out)["passed"] is True
    assert (
        core_compare.main("trend", [str(result), str(oracle), str(tmp_path / "s.json")])
        == 0
    )
    assert (tmp_path / "r.json").read_bytes() == (tmp_path / "s.json").read_bytes()


def test_backends_skips_cli_receipts(tmp_path):
    from snel.core_compare import backends_files

    (tmp_path / "a.json").write_text("{}")
    (tmp_path / "a.run.snel-receipt.json").write_text("{}")
    (tmp_path / "x.log").write_text("")
    assert [p.as_posix() for p in backends_files(tmp_path)] == ["a.json"]


@pytest.mark.parametrize("suffix", [".npy", ".npz", ".bin"])
def test_backends_requires_nonempty_data(tmp_path, suffix):
    paths = [tmp_path / p for p in ("reference", "candidate", "receipt.json")]
    for root in paths[:2]:
        root.mkdir()

    def check(values):
        for root in paths[:2]:
            path = root / f"values{suffix}"
            if suffix == ".npy":
                np.save(path, values)
            elif suffix == ".npz":
                np.savez(path, data=values)
            else:
                path.write_bytes(bytes(values))
        return core_compare.run("backends", paths)

    bad = check([])
    assert bad["exit"] == 1 and not bad["passed"]
    assert check([0])["passed"]


@pytest.mark.parametrize("table", [False, True])
def test_backends_counts_only_fits_hdus_with_data(tmp_path, table):
    from astropy.io import fits

    paths = [tmp_path / p for p in ("reference", "candidate", "receipt.json")]
    for root in paths[:2]:
        root.mkdir()

    def check(size):
        for root in paths[:2]:
            hdus = [fits.PrimaryHDU()]
            if table:
                hdus.append(fits.BinTableHDU(np.zeros(size, dtype=[("x", "f4")])))
            elif size:
                hdus.append(fits.ImageHDU(np.zeros(size)))
            fits.HDUList(hdus).writeto(root / "data.fits", overwrite=True)
        return core_compare.run("backends", paths)

    bad = check(0)
    assert bad["exit"] == 1 and bad["counts"]["fits_hdus"] == 0
    good = check(1)
    assert good["passed"] and good["counts"]["fits_hdus"] == 1


@pytest.mark.parametrize(
    "left, right",
    [
        ({"a": []}, {}),
        ({}, {"a": {}}),
        ({"a": [[]]}, {"a": []}),
        ({"a": []}, {"a": {}}),
    ],
)
def test_backends_compares_empty_containers_without_counting_them(
    tmp_path, left, right
):
    paths = [tmp_path / p for p in ("reference", "candidate", "receipt.json")]
    for root in paths[:2]:
        root.mkdir()

    def check(a, b):
        for root, data in zip(paths[:2], (a, b)):
            (root / "data.json").write_text(json.dumps(data))
        return core_compare.run("backends", paths)

    bad = check({**left, "x": 1}, {**right, "x": 1})
    assert bad["exit"] == 1 and not bad["passed"]
    assert not check(left, left)["passed"]
    good = check({**left, "x": 1}, {**left, "x": 1, "timings": []})
    assert good["passed"] and good["counts"]["json_leaves"] == 1


def test_backends_ignores_volatile_values_in_an_otherwise_empty_object(tmp_path):
    paths = [tmp_path / p for p in ("reference", "candidate", "receipt.json")]
    for root, data in zip(paths[:2], ({}, {"timings": [1]})):
        root.mkdir()
        (root / "result.json").write_text(json.dumps({"metadata": data, "x": 1}))
    verdict = core_compare.run("backends", paths)
    assert verdict["passed"] and verdict["counts"]["json_leaves"] == 1


@pytest.mark.parametrize("missing", ["dirty", "psf"])
def test_weights_requires_both_archive_checks(missing):
    jobs, repeats, extra = core_compare.weights_expected_runs()
    weights = np.zeros((1, 1025, 4), np.float32)
    weights[0, 1024, [0, 3]] = 1
    arrays = {
        "FIELD_ID": np.array([0]),
        "ANTENNA1": np.array([0]),
        "ANTENNA2": np.array([1]),
        "DATA_DESC_ID": np.array([0]),
        "IMAGING_WEIGHT_SPECTRUM": weights,
        "dirty_pixels": np.ones(1),
        "psf_pixels": np.ones(1),
    }
    check = {"max_abs_pixel_difference": 0, "header_max_relative_difference": 0}
    runs = {
        name: {
            "archive_label": None if name in extra else name.removesuffix("--repeat"),
            "archive_checks": {"dirty": check, "psf": check},
            "arrays": arrays,
        }
        for name in jobs + repeats + extra
    }
    checks = runs[jobs[0]]["archive_checks"]
    del checks[missing]
    assert not core_compare.weights_oracle_only(runs)["summary"]["archive_pass"]
    checks[missing] = check
    assert core_compare.weights_oracle_only(runs)["summary"]["archive_pass"]


@pytest.mark.parametrize(
    "missing", ["all", "archive", "host", "host_label", "snapshot"]
)
def test_flags_archive_host_requires_complete_controls(tmp_path, missing):
    from copy import deepcopy

    controls = []
    for label in core_compare.FLAG_CONTROLS:
        control = {"native": {"label": label}, "metrics": {}}
        for path in core_compare.FLAG_EXACT + core_compare.FLAG_FLOAT:
            parent = control if len(path) == 1 else control[path[0]]
            parent[path[-1]] = 1
        controls.append(control)
        directory = tmp_path / "native" / label
        directory.mkdir(parents=True)
        for name in ("before-native", "after-native"):
            np.savez(directory / name, FLAG=np.zeros((1, 1, 4), bool), FLAG_ROW=[False])

    def check(archive, host, out, baseline=None):
        baseline = baseline or {}
        path = tmp_path / "archive.json"
        path.write_text(
            json.dumps({"result": {"controls": archive, "baseline": baseline}})
        )
        (tmp_path / "result.json").write_text(
            json.dumps({"controls": host, "baseline": baseline})
        )
        return core_compare.run(
            "flags", ["archive-host", path, tmp_path, tmp_path / out]
        )

    good = check(controls, controls, "good")
    assert good["exit"] == 0 and good["passed"]
    assert good["counts"] == {"fields_compared": 68, "baseline_fields_compared": 0}
    with_baseline = check(
        controls, controls, "baseline", {"metrics": {"added_count": 0}}
    )
    assert with_baseline["counts"] == {
        "fields_compared": 69,
        "baseline_fields_compared": 1,
    }

    archive, host = deepcopy(controls), deepcopy(controls)
    if missing == "all":
        archive = host = [
            {"native": {"label": label}} for label in core_compare.FLAG_CONTROLS
        ]
    elif missing == "host_label":
        del host[1]["native"]["label"]
    elif missing == "snapshot":
        directory = tmp_path / "native" / core_compare.FLAG_CONTROLS[1]
        for name in ("before-native", "after-native"):
            np.savez(directory / name, FLAG=np.zeros((0, 1, 4), bool), FLAG_ROW=[])
    else:
        side = archive if missing == "archive" else host
        del side[1]["metrics"]["added_count"]
    bad = check(archive, host, "bad")
    assert bad["exit"] == 1 and not bad["passed"] and bad["failures"]


@pytest.mark.parametrize("empty", ["FLAG", "added", "stage", "intensity"])
def test_flags_run_requires_samples_for_each_comparison(tmp_path, empty):
    core, host, oracle = (tmp_path / path for path in ("core", "host", "oracle"))
    flags = np.zeros((1, 1, 4), bool)
    hashes = {}
    for label in core_compare.FLAG_CONTROLS:
        directory = host / "native" / label
        (directory / "diagnostic.ms").mkdir(parents=True)
        (directory / "diagnostic.ms" / "table.dat").write_bytes(b"input")
        np.savez(directory / "before-native.npz", FLAG=flags)
        for parent in (core, oracle):
            (parent / label).mkdir(parents=True)

    def check(fault):
        for label in core_compare.FLAG_CONTROLS:
            directory = host / "native" / label
            missing = fault if label == core_compare.FLAG_CONTROLS[1] else None
            final = flags[:0] if missing == "FLAG" else flags
            added = flags[:0] if missing == "added" else flags
            np.savez(core / label / "flags.npz", FLAG=final, added=added)
            np.savez(directory / "after-native.npz", FLAG=final)
            np.savez(directory / "frozen-proposal.npz", added=added)
            for parent in (core, oracle):
                stage = flags[:0] if missing == "stage" else flags
                intensity = np.ones(0 if missing == "intensity" else 1, np.float32)
                np.savez(parent / label / "stages.npz", window=stage)
                np.savez(parent / label / "intensity.npz", intensity=intensity)
            hashes[label] = {
                name: sha256((directory / name).read_bytes()).hexdigest()
                for name in ("before-native.npz", "after-native.npz")
            }
            hashes[label]["diagnostic.ms"] = core_compare.tree_sha256(
                directory / "diagnostic.ms"
            )
        receipt = {
            "host_hashes": hashes,
            "archive_added_count": dict.fromkeys(hashes, 0),
        }
        for parent in (core, oracle):
            control = {"steps": 1} if parent == core else {"stages": ["window"]}
            receipt["controls"] = dict.fromkeys(hashes, control)
            (parent / "receipt.json").write_text(json.dumps(receipt))
        return core_compare.flags_run(core, host, oracle, tmp_path)

    assert not check(empty)["pass"]
    assert check(None)["pass"]
