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
    notes = [n for n in out.notes if n.startswith("calibrate.secondary")]
    secondary = out.config["calibrate"]["secondary"]["terms"]
    front = {t["name"]: t["preapply"] for t in secondary if t["type"] != "A"}
    return out.config, front, out.config["apply"]["targets"][0], notes


def _warnings(config, stages=core_config.STAGES):
    resolved, errors = core_config.resolve(copy.deepcopy(config))
    assert not errors
    return pipe.gain_warnings(resolved, stages)


@pytest.mark.parametrize("calmode", [PHASES, AMPLITUDES])
@pytest.mark.parametrize("order", ["F", "GF", "GAF"])
@pytest.mark.parametrize("apply", ["B", "KB", "KGB", "K", "G", ""])
def test_the_gains_are_solved_behind_what_is_applied_beside_them(apply, order, calmode):
    """K and B of the primary are always applied, with a note where CARACal 1.2.2
    leaves one out; its G never is, as the secondary's gains take its place."""
    config, front, target, notes = _convert(apply, order=order, calmode=calmode)
    assert set(map(tuple, front.values())) == {("K", "B")}
    assert target["tables"] == ["K", "F", "B"]
    assert target["gainfield"] == ["J1939-6342", "SIM-GCAL", "J1939-6342"]
    assert target["interp"] == ["linear"] * 3
    left_out = [name for name in "KB" if name not in apply]
    assert len(notes) == len(left_out)
    for name, note in zip(left_out, notes, strict=True):
        assert f"CARACal then leaves {name} out" in note
    assert _warnings(config) == []


@pytest.mark.parametrize(
    "primary, apply, tables",
    [("KB", "K", ["K", "B", "Gsec"]), ("KB", "KB", ["K", "B", "Gsec"]),
     ("B", "", ["B", "Gsec"]), ("KGB", "KB", ["K", "Gsec", "B"])],
)  # fmt: skip
def test_the_secondary_gains_are_applied_also_without_a_primary_g(
    primary, apply, tables
):
    config, front, target, notes = _convert(
        apply, order="G", calmode=["ap"] * len(primary), primary=primary
    )
    assert front == {"Gsec": [n for n in primary if n != "G"]}
    assert target["tables"] == tables
    assert len(target["gainfield"]) == len(target["interp"]) == len(tables)
    assert target["gainfield"][tables.index("Gsec")] == "SIM-GCAL"
    assert any("units of the gain calibrator" in n for n in notes)
    assert _warnings(config) == []


def test_without_gains_on_the_gain_calibrator_the_primary_g_is_applied():
    config, _, target, notes = _convert("KGB", order="A")
    assert target["tables"] == ["K", "G", "B"]
    assert target["gainfield"] == ["J1939-6342"] * 3
    assert "the primary's G is applied" in notes[0]
    assert _warnings(config) == []


def test_a_bandpass_of_the_gain_calibrator_is_the_primary_one():
    config, front, target, notes = _convert("K", order="BF")
    assert front == {"F": ["K", "B"]}
    assert target["tables"] == ["K", "F", "B"]
    assert "pre-applies the primary's B" in notes[0]
    assert _warnings(config) == []


def _double(calmode=PHASES):
    """The chain that the converter wrote before: B beside an F solved without it."""
    config = _convert("K", calmode=calmode)[0]
    config["calibrate"]["secondary"]["terms"][0].update(
        preapply=["K"], interp=["linear"]
    )
    return config


def test_a_hand_written_double_correction_is_a_warning(tmp_path, capsys):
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


def test_the_flux_scale_with_and_without_the_double_correction(a1_small, tmp_path):
    good, even = _calibrated(_convert("KB")[0], a1_small, tmp_path / "good")
    same, once = _calibrated(_convert("K")[0], a1_small, tmp_path / "once")
    twice, uneven = _calibrated(_double(), a1_small, tmp_path / "twice")
    assert same == good and once == even < 0.01  # whatever CARACal's apply says
    assert uneven > 0.1 and abs(twice / good - 1) > 0.1


@pytest.mark.parametrize("primary", ["KGB", "KG", "GB"])
@pytest.mark.parametrize("order", ["G", "F", "GF"])
def test_gains_with_phases_only_in_the_place_of_the_amplitudes_are_refused(
    primary, order
):
    raw = _caracal("KGB", order=order, calmode=["ap"] * len(primary), primary=primary)
    modes = raw["crosscal"]["secondary"]["calmode"]
    modes[-1] = "p"  # of the gains that are applied; Gsec before F may have any
    with pytest.raises(caracal_config.CaracalError, match="calmode ap"):
        caracal_config.convert(raw)
    modes[-1] = "ap"
    assert caracal_config.convert(raw)
    modes[-1] = "p"
    raw["crosscal"]["primary"]["calmode"] = ["p"] * len(primary)
    assert caracal_config.convert(raw)


def test_what_is_refused_is_wrong_and_what_is_not_is_right(
    a1_small, tmp_path, monkeypatch
):
    """The antennas' amplitudes stay on the gain calibrator in the refused chain. With
    phases only in the primary's G, B holds them, whatever Gsec is solved for."""
    raw = _caracal("B", order="GF", calmode=AMPLITUDES)
    raw["crosscal"]["secondary"]["calmode"] = ["ap", "p"]
    with monkeypatch.context() as patch:
        patch.setattr(caracal_config, "_amplitudes_lost", lambda *_: None)
        config = caracal_config.convert(raw).config
    assert _calibrated(config, a1_small, tmp_path / "refused")[1] > 0.05
    raw["crosscal"]["primary"]["calmode"] = PHASES
    config = caracal_config.convert(raw).config
    assert _calibrated(config, a1_small, tmp_path / "accepted")[1] < 0.02


def test_several_primary_fields_say_everything_that_is_wrong():
    def warning(*args, **kwargs):
        raw = _caracal(*args, **kwargs)
        raw["obsconf"]["fcal"].append("3C286-SIM")
        (text,) = [n for n in caracal_config.convert(raw).notes if "WARNING" in n]
        return text

    text = warning("B")
    assert "of the nearest primary field" in text and "without it" not in text
    assert "the primary's B is applied beside" in warning("K")
    assert "behind the primary's G, not applied" in warning("KGB")
    assert "never applied" in warning("KB", order="G", primary="KB", calmode=AMPLITUDES)
    assert "G is not applied" in warning("KB", order="A")


def test_the_advice_on_the_flux_scale_can_be_followed():
    """F needs the primary's G."""
    notes = _convert("KB", order="G", calmode=["ap"] * 2, primary="KB")[3]
    assert any("order and G in crosscal.primary.order" in n for n in notes)
    config, _, _, notes = _convert("KB", order="F", calmode=["ap"] * 2, primary="KB")
    assert any("Put G in it" in n for n in notes)
    with pytest.raises(core_config.ConfigError, match="the primary has no"):
        core_config.validate(config, config["run"]["stages"])
    config = _convert("KB", order="GF", primary="KGB")[0]
    core_config.validate(config, config["run"]["stages"])


def test_a_k_that_nobody_solves_is_not_called_the_primarys():
    notes = _convert("B", order="KG", calmode=["ap"], primary="B")[3]
    assert any("the primary has no K either" in n for n in notes)
    assert not any("pre-applies the primary's K" in n for n in notes)
