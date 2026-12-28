# SPDX-License-Identifier: MIT
"""GeMClean's rename to SnelClean (2026-12-28): the old command, settings and
files still work, with a notice, and no stage hash changed (`snel.legacy`)."""

import json
import subprocess
import sys
from pathlib import Path

import pytest
from snel import (
    _core,
    core_config,
    core_pipeline,
    legacy,
    line_image,
    line_stage,
    snelclean,
    stability,
    watch,
)
from snel import gemclean as alias
from test_w2_commands import make_ms

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import rename_to_snelclean as rename

NOTICE = "gemclean is now snelclean; the old name stops working in 0.10.0\n"
MINIMAL = "schema: snel-config\nversion: 1\n"


def _run(module, *args):
    command = [sys.executable, "-m", module, *args]
    return subprocess.run(command, capture_output=True, text=True, check=False)


@pytest.mark.parametrize("args", [["-version"], ["-h"], ["-no-such-option", "x.ms"]])
def test_the_old_command_differs_by_one_line_on_stderr(args):
    new, old = _run("snel.snelclean", *args), _run("snel.gemclean", *args)
    assert old.returncode == new.returncode
    assert old.stdout == new.stdout
    assert old.stderr == NOTICE + new.stderr
    # The pipeline must not take the notice for a warning about the CLEAN loop.
    assert not NOTICE.startswith(legacy.IMAGER_WARNINGS)


def test_the_old_command_keeps_its_default_file_names(tmp_path, monkeypatch, capfd):
    """Without -name, `gemclean -predict` read gemclean-model.fits; it must not
    take a model that snelclean wrote."""
    pytest.importorskip("astropy")
    monkeypatch.chdir(tmp_path)
    ms = make_ms(tmp_path / "x.ms")
    image = ["-size", "64", "64", "-scale", "20asec", "-data-column", "DATA"]
    image += ["-no-update-model-required", str(ms)]

    def run(module, *args):
        done = _run(module, *args)
        assert done.returncode == 0, done.stderr
        return done

    run("snel.snelclean", "-niter", "0", *image)
    assert (tmp_path / "snelclean-model.fits").is_file()
    predict = _run("snel.gemclean", "-predict", str(ms))
    assert predict.returncode == 2 and "gemclean-model" in predict.stderr
    run("snel.gemclean", "-niter", "20", *image)
    assert (tmp_path / "gemclean-model.fits").is_file()
    run("snel.gemclean", "-predict", str(ms))
    assert (tmp_path / "gemclean-predict-report.json").is_file()
    assert not (tmp_path / "snelclean-predict-report.json").exists()

    given = []
    monkeypatch.setattr(snelclean, "main", given.append)
    alias.main(["-name", "a", "x.ms"])
    alias.main([])
    alias.main(["-predict", "-temp-dir", "-name", "x.ms"])  # a folder of that name
    alias.main(["-predict", "my -name copy.ms"])
    assert given == [
        ["-name", "a", "x.ms"],
        [],
        ["-name", "gemclean", "-predict", "-temp-dir", "-name", "x.ms"],
        ["-name", "gemclean", "-predict", "my -name copy.ms"],
    ]


def test_an_old_name_of_the_variable_does_not_perturb_the_baseline(
    tmp_path, monkeypatch
):
    pytest.importorskip("astropy")
    ms = make_ms(tmp_path / "x.ms")
    for old in legacy.old_variables(stability.ENV):
        monkeypatch.setenv(old, "7,0.1")
    args = ["-size", "64", "64", "-scale", "20asec", "-data-column", "DATA", str(ms)]
    with pytest.warns(FutureWarning, match="gemclean_args is now snelclean_args"):
        stability.run(1, tmp_path / "s", 0.0, gemclean_args=args)
    assert "perturbed" not in (tmp_path / "s" / "run-0.log").read_text()
    assert "seed 1 " in (tmp_path / "s" / "run-1.log").read_text()


def test_the_old_python_names():
    for module, old, new in (
        (core_pipeline, "find_gemclean", "find_snelclean"),
        (core_pipeline, "gemclean_arguments", "snelclean_arguments"),
        (core_pipeline, "Gemclean", "Snelclean"),
        (line_stage, "gemclean_args", "snelclean_args"),
    ):
        with pytest.warns(FutureWarning, match=f"{old} is now {new}"):
            assert getattr(module, old) is getattr(module, new)
    for name in ("no_such_name", "gemclean_no_such_name"):
        with pytest.raises(AttributeError, match=name):
            getattr(core_pipeline, name)
    assert _core.GemcleanPredictor is _core.SnelcleanPredictor
    with pytest.warns(FutureWarning, match="gemclean_args"):
        assert line_image.mf_weighting(gemclean_args=["-mf-weighting"])
    with pytest.raises(TypeError, match="give only one"):
        line_image.mf_weighting(["x"], gemclean_args=[], snelclean_args=[])


def _config(image):
    raw = core_config.loads(MINIMAL + f"image: {image}\n")
    config, _ = core_config.resolve(raw)
    return config


def test_the_old_configuration_keys_are_read_with_a_warning():
    new = _config("{imager: snelclean, snelclean: /x/bin}")
    with pytest.warns(FutureWarning, match=r"image\.gemclean, image\.imager: gemclean"):
        old = _config("{imager: gemclean, gemclean: /x/bin}")
    assert old == new and new["image"]["snelclean"] == "/x/bin"
    raw = core_config.loads(MINIMAL + "image: {gemclean: a, snelclean: b}\n")
    errors = dict(core_config.resolve(raw)[1])
    assert "give only one" in errors["image.gemclean"]


# The hashes 0.7.0's names give (main at 864b3b1a, before the rename).
HASHES = {
    "image": "4597f9ff4cd9001d16ad3cc987cf663b45b5e0724d349df408cc07d204581ffd",
    "selfcal": "c995faeedc3fbdd3abd02d74f800eb64fe6cc2bf52c2d2e05645270af9cfbc12",
}


@pytest.mark.parametrize("stage", HASHES)
def test_the_stage_hashes_are_those_of_before(stage):
    config = _config("{size: 512, scale: 2asec}")
    assert core_config.stage_hash(config, stage) == HASHES[stage]
    part = core_config.stage_part(config, stage)
    assert part["image"]["snelclean"] == "auto"  # recorded under the present name
    old = legacy.hashed(part)
    assert old["image"]["gemclean"] == "auto" and "snelclean" not in old["image"]
    assert old["image"]["imager"] == "gemclean"
    assert legacy.modern(old) == part


def test_a_summary_and_a_report_of_before():
    old = {"gemclean": "/b", "gemclean_sha256": "ab", "tool": "gemclean"}
    new = {"snelclean": "/b", "snelclean_sha256": "ab", "tool": "snelclean"}
    assert legacy.modern(old) == new
    assert legacy.modern({"tool": "wsclean"}) == {"tool": "wsclean"}


def test_a_log_of_before(tmp_path):
    log = tmp_path / "gemclean.log"
    cycle = "cycle 3: peak 1.0e-3, threshold 1.0e-4, 12 components so far, 1.0 s"
    lost = "lost 36 % of the predicted misfit decrease"
    log.write_text(f"gemclean {cycle}\nwarning: gemclean {lost}\nwarning: other\n")
    assert legacy.imager_log(tmp_path) == log
    assert watch.last_cycle_line(log) == f"gemclean {cycle}"
    said = []
    found = core_pipeline._snelclean_warnings(log, "image", said.append)
    assert found == [f"image: gemclean {lost}"] and len(said) == 1
    (tmp_path / "snelclean.log").write_text("")
    assert legacy.imager_log(tmp_path).name == "snelclean.log"
    assert f"warning: snelclean {lost}".startswith(legacy.IMAGER_WARNINGS)
    assert line_image.legacy is legacy


def test_the_environment_of_before():
    env = {
        "SNEL_GEMCLEAN_SIMD": "avx2",
        "RANG_GEMCLEAN_SIMD": "scalar",
        "RANG_GEMCLEAN_TRACE": "1",
        "SNEL_GEMCLEAN_PERTURB": "1,2",
        "SNEL_CLEAN_PERTURB": "3,4",
    }
    with pytest.warns(FutureWarning) as said:
        taken = legacy.environment(env)
    assert taken == ["RANG_GEMCLEAN_TRACE", "SNEL_GEMCLEAN_SIMD"]
    assert env["SNEL_CLEAN_SIMD"] == "avx2"
    assert env["SNEL_CLEAN_TRACE"] == "1"
    assert env["SNEL_CLEAN_PERTURB"] == "3,4"
    texts = sorted(str(w.message) for w in said)
    assert "RANG_GEMCLEAN_TRACE: rang is now snelkat" in texts[0]
    assert "SNEL_GEMCLEAN_SIMD: gemclean is now snelclean" in texts[1]
    assert legacy.environment(env) == []
    names = ("SNEL_GEMCLEAN_SIMD", "RANG_GEMCLEAN_SIMD")
    assert legacy.old_variables("SNEL_CLEAN_SIMD") == names
    assert legacy.old_variables("SNEL_TRACE") == ("RANG_TRACE",)
    assert legacy.old_variables("PATH") == ()


def test_the_script_renames_names_and_holds_records():
    def new(text, path="python/snel/x.py"):
        return rename.rewrite(path, text, rename.Counter())

    assert new("GeMClean `gemclean` Gemclean GEMCLEAN_X SNEL_GEMCLEAN_SIMD") == (
        "SnelClean `snelclean` Snelclean SNELCLEAN_X SNEL_CLEAN_SIMD"
    )
    for held in (
        "(research/gemclean-memory2.md)",
        "examples/gemclean_bench_compare.py",
        "outputs/20261102-gemclean/bench",
        "RANG_GEMCLEAN_TRACE",
        "snelclean, called gemclean before",
    ):
        assert new(held) == held
    log = "gemclean\n## 0.7.0 (2026-12-21)\ngemclean\n"
    assert new(log, "CHANGELOG.md") == log.replace("gemclean", "snelclean", 1)
    assert rename.new_name("core/src/gemclean/cli.rs") == "core/src/snelclean/cli.rs"
    for kept in (rename.ALIAS, "research/gemclean.md", "examples/stop28_runs.py"):
        assert rename.new_name(kept) == kept


def test_nothing_is_left_to_rename():
    """Code that a merge brings under the old name shows here: run
    tools/rename_to_snelclean.py again."""
    if not (ROOT / ".git").exists():
        pytest.skip("not a checkout")
    left = []
    for path in rename.tracked():
        file = ROOT / path
        if not rename._in_scope(path) or not file.is_file() or path == rename.ALIAS:
            continue
        try:
            text = file.read_bytes().decode("utf-8")
        except UnicodeDecodeError:
            continue
        if rename.new_name(path) != path or (
            rename.OLD.search(text)
            and rename.rewrite(path, text, rename.Counter()) != text
        ):
            left.append(path)
    assert left == []


def test_the_state_of_a_run_of_before_resumes():
    config = _config("{size: 512, scale: 2asec}")
    entry = json.loads(
        json.dumps(legacy.hashed(core_config.stage_part(config, "image")))
    )
    digest = core_config.stage_hash(config, "image")
    assert core_config.stage_hash_matches(config, "image", digest, "0.7.0")
    assert (
        core_config.edits(legacy.modern(entry), core_config.stage_part(config, "image"))
        == []
    )
