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


def _caracal(apply, order="F", calmode=PHASES, primary="KGB"):
    n, m = len(order), len(primary)
    return {
        "obsconf": {"fcal": ["J1939-6342"], "gcal": ["SIM-GCAL"],
                    "target": ["SIM-TARGET"], "refant": "0"},
        "crosscal": {
            "uvrange": ">0",
            "primary": {"order": primary, "calmode": calmode, "solint": ["inf"] * m,
                        "combine": [""] * (m - 1) + ["scan"]},
            "secondary": {"order": order, "apply": apply, "calmode": ["ap"] * n,
                          "solint": ["inf"] * n, "combine": [""] * n},
        },
    }  # fmt: skip


def _convert(*args, **kwargs):
    out = caracal_config.convert(_caracal(*args, **kwargs))
    return out.config, out.notes


def _warnings(config, stages=core_config.STAGES):
    resolved, errors = core_config.resolve(copy.deepcopy(config))
    assert not errors
    return pipe.gain_warnings(resolved, stages)


def _said(*args, fcal=(), **kwargs):
    raw = _caracal(*args, **kwargs)
    raw["obsconf"]["fcal"] += fcal
    return [n for n in caracal_config.convert(raw).notes if n.startswith("WARNING")]


def test_each_known_fault_is_named_with_what_to_write():
    assert _said("B") == _said("KB", order="GAF") == []
    (text,) = _said("K")
    assert "'K' has no B, so F is solved without" in text
    assert "Put B in crosscal.secondary.apply" in text
    (text,) = _said("KGB")
    assert "Take G out of crosscal.secondary.apply" in text
    (text,) = _said("KB", order="G", primary="KB", calmode=["ap"] * 2)
    assert "Gsec is solved on the gain calibrator and never applied" in text
    (text,) = _said("KB", order="A")
    assert "the primary's G is not applied" in text
    (text,) = _said("KB", fcal=["3C286-SIM"])
    assert "of all of them, interpolated in time" in text and "Name one field" in text
    assert len(_said("KG", fcal=["3C286-SIM"])) == 3


def test_phases_only_in_the_place_of_the_amplitudes_is_a_warning():
    for order, part in (("F", "differ per antenna"), ("G", "stay in the data")):
        raw = _caracal("B", order=order, calmode=AMPLITUDES)
        raw["crosscal"]["secondary"]["calmode"] = ["p"]
        notes = caracal_config.convert(raw).notes
        (text,) = [n for n in notes if n.startswith("WARNING")]
        assert part in text and f"Give {order} calmode ap" in text
        raw["crosscal"]["primary"]["calmode"] = PHASES  # B holds the amplitudes
        assert not any("WARNING" in n for n in caracal_config.convert(raw).notes)


def test_a_secondary_without_f_sets_no_flux_scale_and_says_so():
    assert any("units of the gain" in n for n in _convert("KB", order="G")[1])


def _double(calmode=PHASES):
    """B beside an F solved without it."""
    return _convert("K", calmode=calmode)[0]


def test_a_double_correction_is_also_a_warning_of_check_and_run(tmp_path, capsys):
    config = _double()
    (text,) = _warnings(config)
    assert text.startswith("apply.targets[0]: B and F each hold")
    assert "Put B in the preapply of F" in text  # the order they are solved in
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


def test_the_advice_of_the_warning_is_accepted_and_ends_it():
    config = _double()
    term = config["calibrate"]["secondary"]["terms"][0]
    term.update(preapply=["K", "B"], interp=["linear"] * 2)
    assert _warnings(config) == []


@pytest.mark.parametrize("calmode, count", [(None, 0), ("p", 0), ("ap", 1)])
def test_the_default_calmode_of_gpol_is_phases(calmode, count):
    config = _convert("KB")[0]
    term = {"type": "Gpol", "preapply": ["K"], "interp": ["linear"]}
    config["calibrate"]["polcal"] = {
        "field": ["SIM-GCAL"], "terms": [term | ({"calmode": calmode} if calmode else {})]
    }  # fmt: skip
    config["apply"]["targets"][1]["tables"].append("Gpol")
    config["apply"]["targets"][1]["interp"].append("linear")
    config["calibrate"]["primary"]["terms"][1]["calmode"] = "ap"
    assert len(_warnings(config)) == count


def test_a_circle_of_preapply_is_refused_not_a_crash(tmp_path, capsys):
    config = _convert("KB")[0]
    config["calibrate"]["primary"]["terms"][1].update(
        preapply=["K", "B"], interp=["linear"] * 2
    )
    _warnings(config)  # stops by itself
    path = tmp_path / "c.yaml"
    path.write_text(yaml.safe_dump(config), encoding="utf-8")
    with pytest.raises(SystemExit):
        main(["config", "check", str(path)])
    done = capsys.readouterr()
    assert "'B' is not an earlier term" in done.out + done.err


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


def _corrected(config, source, where):
    """(CORRECTED_DATA XX of the gain calibrator, NaN where flagged, its antennas)."""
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
        x = t.getcol("CORRECTED_DATA")[keep][..., 0]
        x[t.getcol("FLAG")[keep][..., 0]] = np.nan
    return x, a[keep], b[keep]


def _calibrated(config, source, where):
    """(median |XX| of the gain calibrator, its relative spread over antennas)."""
    x, a, b = _corrected(config, source, where)
    x = np.abs(x)
    each = [np.nanmedian(x[(a == k) | (b == k)]) for k in np.unique([a, b])]
    return np.nanmedian(x), np.std(each) / np.mean(each)


def test_the_warned_chains_are_wrong_and_the_advised_ones_right(a1_small, tmp_path):
    def spread(name, config):
        return _calibrated(config, a1_small, tmp_path / name)

    good, even = spread("good", _convert("KB")[0])
    twice, uneven = spread("twice", _double())
    assert even < 0.01 and uneven > 0.1 and abs(twice / good - 1) > 0.1
    raw = _caracal("B", order="F", calmode=AMPLITUDES)
    raw["crosscal"]["secondary"]["calmode"] = ["p"]
    assert spread("phases", caracal_config.convert(raw).config)[1] > 0.05
    raw["crosscal"]["secondary"]["calmode"] = ["ap"]
    assert spread("both", caracal_config.convert(raw).config)[1] < 0.01
