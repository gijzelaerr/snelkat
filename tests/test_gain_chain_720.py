"""Antenna amplitudes applied once, in what `snel config from-caracal` writes
and in a hand-written chain (issue #720)."""

import copy
import shutil
import subprocess
import sys

import numpy as np
import pytest
import yaml
from snel import caracal_config, core_config, core_ms
from snel import core_pipeline as pipe
from snel.core_cli import main

PHASES = ["a", "p", "ap"]  # of KGB: G has phases only, so B holds the amplitudes
AMPLITUDES = ["a", "ap", "ap"]


def _caracal(apply, order="F", calmode=PHASES):
    n = len(order)
    return {
        "obsconf": {"fcal": ["J1939-6342"], "gcal": ["SIM-GCAL"],
                    "target": ["SIM-TARGET"], "refant": "0"},
        "crosscal": {
            "uvrange": ">0",
            "primary": {"order": "KGB", "calmode": calmode, "solint": ["inf"] * 3,
                        "combine": ["", "", "scan"]},
            "secondary": {"order": order, "apply": apply, "calmode": ["ap"] * n,
                          "solint": ["inf"] * n, "combine": [""] * n},
        },
    }  # fmt: skip


def _convert(*args, **kwargs):
    out = caracal_config.convert(_caracal(*args, **kwargs))
    notes = [n for n in out.notes if n.startswith("calibrate.secondary")]
    secondary = out.config["calibrate"]["secondary"]["terms"]
    front = {t["name"]: t["preapply"] for t in secondary if t["type"] != "A"}
    return out.config, front, out.config["apply"]["targets"][0], notes


def _warnings(config, stages=core_config.STAGES):
    resolved, errors = core_config.resolve(copy.deepcopy(config))
    assert not errors
    return pipe.gain_warnings(resolved, stages)


@pytest.mark.parametrize("calmode", [PHASES, AMPLITUDES])
@pytest.mark.parametrize("apply", ["K", "G", ""])
def test_a_bandpass_that_caracal_leaves_out_is_left_out(apply, calmode):
    """CARACal 1.2.2 applies the tables its secondary segment starts from and
    those it solves (crosscal_worker.py, `solve` and `get_caltab_final`). The K
    is always applied here, with a note where CARACal does not."""
    config, front, target, notes = _convert(apply, calmode=calmode)
    assert front == {"F": ["K"]}
    assert target["tables"] == ["K", "F"]
    assert target["gainfield"] == ["J1939-6342", "SIM-GCAL"]
    assert target["interp"] == ["linear"] * 2
    assert ("K" in apply) == (not any("applies no K" in n for n in notes))
    (note,) = [n for n in notes if "applies no bandpass" in n]
    assert ("flux scale" in note) == (calmode is PHASES)
    assert _warnings(config) == []


@pytest.mark.parametrize("order", ["F", "GF", "GAF"])
@pytest.mark.parametrize("apply", ["B", "KB", "KGB"])
def test_the_primary_g_is_never_in_front_of_the_secondary_gains(apply, order):
    """CARACal's `get_last_gain` drops it; with it in front, F held only the
    difference from it, and nothing applied the primary's G."""
    config, front, target, notes = _convert(apply, order=order)
    assert set(map(tuple, front.values())) == {("K", "B")}
    assert target["tables"] == ["K", "F", "B"]
    assert len(notes) == (0 if "K" in apply else 1)
    assert all("applies no K" in n for n in notes)
    assert _warnings(config) == []


def test_a_bandpass_of_the_gain_calibrator_is_the_primary_one():
    config, front, target, notes = _convert("K", order="BF")
    assert front == {"F": ["K", "B"]}
    assert target["tables"] == ["K", "F", "B"]
    assert "pre-applies the primary's B" in notes[0]
    assert _warnings(config) == []


def _double(calmode=PHASES):
    """The chain that the converter wrote before: B beside an F solved without it."""
    config, _, target, _ = _convert("K", calmode=calmode)
    target["tables"].append("B")
    target["gainfield"].append("J1939-6342")
    target["interp"].append("linear")
    return config


def test_a_hand_written_double_correction_is_a_warning(tmp_path, capsys):
    config = _double()
    (text,) = _warnings(config)
    assert text.startswith("apply.targets[0]: F and B each hold")
    assert _warnings(config, ["image"]) == []
    path = tmp_path / "c.yaml"
    path.write_text(yaml.safe_dump(config), encoding="utf-8")
    main(["config", "check", str(path)])
    done = capsys.readouterr()
    assert "corrects the amplitudes twice" in done.out + done.err


def test_tables_that_share_no_amplitudes_are_no_warning():
    assert _warnings(_double(AMPLITUDES)) == []  # G in front of B holds them
    config = _double()
    config["calibrate"]["primary"]["terms"][2]["solnorm"] = True
    assert _warnings(config) == []
    config = _double()
    config["calibrate"]["secondary"]["terms"][0]["calmode"] = "p"
    assert _warnings(config) == []


@pytest.fixture(scope="module")
def a1_small(tmp_path_factory):
    # A fresh process, as tests/test_a1_simtruth.py.
    out = tmp_path_factory.mktemp("a1")
    subprocess.run(
        [sys.executable, "-m", "snel.simtruth_ms", "generate", "small", str(out),
         "--workers", "1"],
        check=True, capture_output=True, timeout=600,
    )  # fmt: skip
    return out / "a1-small.ms"


def _calibrated(config, source, where):
    """(median |XX| of the gain calibrator, its relative spread over antennas)."""
    where.mkdir()
    ms = where / "x.ms"
    shutil.copytree(source, ms)
    config["run"] = {"stages": ["calibrate", "apply"]}
    path = where / "c.yaml"
    path.write_text(yaml.safe_dump(config), encoding="utf-8")
    main(["run", str(path), str(ms)])
    with core_ms.open_table(ms / "FIELD") as t:
        field = list(t.getcol("NAME")).index("SIM-GCAL")
    with core_ms.open_table(ms) as t:
        a, b = t.getcol("ANTENNA1"), t.getcol("ANTENNA2")
        keep = (t.getcol("FIELD_ID") == field) & (a != b)
        x = np.abs(t.getcol("CORRECTED_DATA")[keep][..., 0])
        x[t.getcol("FLAG")[keep][..., 0]] = np.nan
    a, b = a[keep], b[keep]
    each = [np.nanmedian(x[(a == k) | (b == k)]) for k in np.unique([a, b])]
    return np.nanmedian(x), np.std(each) / np.mean(each)


def test_the_flux_scale_with_and_without_the_double_correction(a1_small, tmp_path):
    good, even = _calibrated(_convert("KB")[0], a1_small, tmp_path / "good")
    _, once = _calibrated(_convert("K")[0], a1_small, tmp_path / "once")
    twice, uneven = _calibrated(_double(), a1_small, tmp_path / "twice")
    assert even < 0.01 and once < 0.03  # no bandpass, but the antennas agree
    assert uneven > 0.1 and abs(twice / good - 1) > 0.1
