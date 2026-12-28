# SPDX-License-Identifier: MIT
"""The arithmetic and the configurations of research/results/caracal-rows-605 (issue #605)."""

import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from test_heavy_lock_msys import git_bash

HERE = Path(__file__).resolve().parents[1] / "research/results/caracal-rows-605"


@pytest.fixture(scope="module")
def r605():
    spec = importlib.util.spec_from_file_location("rows605", HERE / "rows605.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def gains(seed=1, shape=(2, 6, 8, 2)):
    rng = np.random.default_rng(seed)
    return rng.uniform(0.5, 2, shape) * np.exp(1j * rng.uniform(-3, 3, shape))


def test_a_free_phase_per_interval_channel_and_hand_is_no_difference(r605):
    g, none = gains(), np.zeros((2, 6, 8, 2), bool)
    turn = np.exp(1j * np.random.default_rng(2).uniform(-3, 3, (2, 1, 8, 2)))
    c = r605.compare_gains(g, g * turn, none, none)
    assert c["cells"] == g.size and r605.within(c) == []
    assert c["phase_p95_deg"] < 1e-9 and abs(c["flux_scale"]) < 1e-12


def test_each_limit_sees_its_own_difference(r605):
    g, none = gains(), np.zeros((2, 6, 8, 2), bool)
    scale = r605.compare_gains(g, 1.006 * g, none, none)
    assert scale["flux_scale"] == pytest.approx(1.006**2 - 1)
    assert r605.within(scale) == ["amplitude_median", "flux_scale"]
    off = np.exp(1j * np.radians([0, 2, -2, 2, -2, 2]))[None, :, None, None]
    assert r605.within(r605.compare_gains(g, g * off, none, none)) == [
        "phase_median_deg"
    ]


def test_flagged_solutions_are_counted_and_a_flagged_reference_is_survived(r605):
    g, fk = gains(), np.zeros((2, 6, 8, 2), bool)
    fr = fk.copy()
    fk[:, 0], fr[:, 3, :4] = True, True
    bad = g.copy()
    bad[:, 0] = 0
    c = r605.compare_gains(bad, g * np.exp(0.7j), fk, fr)
    assert (c["only_snelkat"], c["only_caracal"]) == (32, 16)
    assert r605.within(c) == []
    nothing = r605.compare_gains(g, g, ~fk | fk, fr)
    assert nothing["cells"] == 0 and r605.within(nothing) == list(r605.LIMITS)


def test_a_bin_with_few_common_cells_is_not_read(r605):
    n, tot = np.array([50.0, 5.0]), np.array([100.0, 100.0])
    b = r605.read_bins(n * 10, n * np.array([10.1, 99.0]), n, tot)
    assert b["difference"] == [pytest.approx(0.01), None] and b["agree"]
    assert not r605.read_bins(n * 10, n * 10.3, n, tot)["agree"]
    assert not r605.read_bins(n * 10, n * 10, n * 0, tot)["agree"]  # nothing read


def test_flag_agreement(r605):
    a = r605.agreement(40, 30, 20, 100)
    assert (a["caracal_only"], a["snelkat_only"], a["jaccard"]) == (0.2, 0.1, 0.4)
    assert r605.agreement(0, 0, 0, 100)["jaccard"] == 1.0


@pytest.fixture(scope="module")
def loss():
    spec = importlib.util.spec_from_file_location(
        "antenna_loss", HERE / "antenna_loss.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_smoke_flags_count_cross_pairs_once_and_use_antenna_names(loss, tmp_path):
    # At exactly 80% on the m000 link in dump one, above it in dump two.
    flag = np.zeros((5, 5, 4), bool)
    flag[0, :4, 0] = flag[1, :, 3] = flag[2] = flag[4] = True
    path = tmp_path / "flags.npz"
    np.savez(
        path,
        fields=["J1609+2641"],
        f=np.zeros(5, int),
        t=[1, 2, 1, 1, 1],
        a=[0, 0, 6, 0, 6],
        b=[6, 6, 7, 7, 6],
        flags=np.packbits(flag.reshape(5, -1), axis=1),
        shape=flag.shape[1:],
    )
    with np.load(path) as data:
        rows = dict(loss.visibility_counts(data, {"J1609+2641": {3: 2}}))
    assert rows["J1609+2641", "all", "all", "flag"] == (29, 80)
    assert rows["J1609+2641", "3", "m006", "flag"] == (29, 60)
    assert rows["J1609+2641", "all", "m006", "m000_flag"] == (9, 40)
    assert rows["J1609+2641", "3", "m006", "m000_over80"] == (1, 2)
    assert rows["J1609+2641", "3", "m007", "m000_flag"] == (0, 20)


def test_smoke_solutions_separate_appended_fields_and_absent_scans(loss):
    rows = dict(
        loss.solution_counts(
            np.array(["m006", "m000", "m006"]),
            np.array(["flux", "gain", "gain"]),
            np.array([1, 3, 3]),
            np.array([[[0, 0]], [[1, 1]], [[1, 0]]], bool),
        )
    )
    assert rows["flux", "all", "m006", "flag"] == (0, 2)
    assert rows["gain", "3", "m006", "flag"] == (1, 2)
    assert rows["gain", "all", "all", "flag"] == (3, 4)
    assert not any(scan == "6" for _, scan, _, _ in rows)
    groups = dict(loss.group_counts(rows.items(), {"m006"}))
    assert groups["gain", "all", "lost", "flag"] == (1, 2)
    assert groups["gain", "3", "kept", "fully_flagged"] == (1, 1)
    assert groups["flux", "all", "lost", "fully_flagged"] == (0, 1)


def test_the_frozen_reading(r605):
    def words(solutions, rows, enough=True):
        parts = (("solutions", {"agree": solutions}), ("calrows", {"agree": rows}),
                 ("antennas", {"enough": enough}))  # fmt: skip
        return r605.reading({"C": dict(parts)})["C"]

    assert words(True, True) == "calibration agrees with CARACal"
    assert "fluxes agree" in words(False, True) and "does not agree" in words(
        True, False
    )
    assert words(True, True, enough=False).startswith("reported only")
    t = lambda k, q: r605.reading(
        {"T": {"K": {"comparable": k}, "Q": {"comparable": q}}}
    )["T"]
    assert t(True, False) == "full chain comparable with CARACal"
    assert "not with CARACal" in t(False, True) and "find the cause" in t(False, False)


def test_only_own_measurement_sets_are_removed(r605, tmp_path, monkeypatch, symlink):
    monkeypatch.setattr(r605, "T", tmp_path / "root")
    mine, other = tmp_path / "root/R/cal.ms", tmp_path / "1752418159.ms"
    for p in (mine, other):
        p.mkdir(parents=True)
    for bad in (other, tmp_path / "root/K", tmp_path / "root/../1752418159.ms"):
        with pytest.raises(AssertionError):
            r605.remove(str(bad))
    symlink(tmp_path / "root/link.ms", other)
    with pytest.raises(AssertionError):
        r605.remove(str(tmp_path / "root/link.ms"))
    r605.remove(str(mine))
    assert other.exists() and not mine.exists()


def test_the_configurations_are_valid_and_change_only_what_the_note_says(
    r605, tmp_path
):
    import yaml
    from snel import core_config

    r605.configs(tmp_path, "firstpass_UHF.yaml")
    c = {p.stem: yaml.safe_load(p.read_text()) for p in tmp_path.glob("*.yaml")}
    frozen = yaml.safe_load((r605.H430 / "rang-r1.yaml").read_text())
    assert c["1gc"] == frozen
    own = c["own-1gc"]
    assert own.pop("flag") == {"strategy": "firstpass_UHF.yaml"}
    assert own.pop("run") == {"stages": ["flag", "calibrate", "apply"]}
    assert own == {k: v for k, v in frozen.items() if k != "run"}
    assert c["selfcal"]["image"]["extra_args"][-2:] == [
        "-major-iteration-mode",
        "single",
    ]
    for name in ("1gc", "own-flag", "own-1gc", "selfcal"):
        whole = yaml.safe_load((tmp_path / f"{name}.yaml").read_text())
        core_config.validate(whole, whole["run"]["stages"])


@pytest.mark.parametrize("name", ["chain.sh", "r605.sh", "../caracal-compare-430/k.sh"])
def test_the_shell_scripts_parse(name):
    # On Windows a bare `bash` can be WSL's launcher in System32.
    bash = (
        git_bash()
        if sys.platform == "win32"
        else shutil.which("bash") or pytest.skip("bash unavailable")
    )
    subprocess.run([bash, "-n", str(HERE / name)], check=True)
