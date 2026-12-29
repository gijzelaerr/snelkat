# SPDX-License-Identifier: MIT
"""GeMClean's rename to SnelClean (2026-12-28): the old command, settings and
files still work, with a notice, and no stage hash changed (`snel.legacy`)."""

import importlib.util
import json
import subprocess
import sys
import types
from pathlib import Path

import pytest
from snel import (
    _core,
    core_config,
    core_pipeline,
    legacy,
    line_image,
    line_stage,
    mcp_tools,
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


def test_the_old_names_of_the_mcp_tools_in_python(tmp_path, monkeypatch):
    with pytest.warns(FutureWarning, match="GEMCLEAN_OPTIONS is now SNELCLEAN_OPT"):
        assert mcp_tools.GEMCLEAN_OPTIONS is mcp_tools.SNELCLEAN_OPTIONS
    tools = mcp_tools.Tools(roots=[str(tmp_path)], allow_write=False)
    calls = []
    for new in ("snelclean", "snelclean_options"):
        monkeypatch.setattr(tools, new, lambda *a, **k: calls.append((a, k)))
    with pytest.warns(FutureWarning, match="gemclean is now snelclean"):
        tools.gemclean("x.ms", "img", confirm="t")
    with pytest.warns(FutureWarning, match="gemclean_options is now snelclean_opt"):
        tools.gemclean_options()
    assert calls == [(("x.ms", "img"), {"confirm": "t"}), ((), {})]


def _example(name, monkeypatch):
    """A fresh import of examples/<name>.py, which reads its settings then."""
    monkeypatch.syspath_prepend(str(ROOT / "examples"))
    spec = importlib.util.spec_from_file_location(
        f"rename_{name}", ROOT / "examples" / f"{name}.py"
    )
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)
    spec.loader.exec_module(module)
    return module


class _Stop(Exception):
    pass


def _stop(*args, **kwargs):
    raise _Stop(args)


@pytest.mark.parametrize("given", [["--gemclean", "/x/bin"], ["--gemclean=/x/bin"]])
def test_the_checkers_take_the_old_option(given, tmp_path, monkeypatch):
    """They once ran the default binary, or refused the option."""
    with pytest.warns(FutureWarning, match="--gemclean is now --snelclean"):
        new = legacy.imager_options(["run", *given])
    assert new == ["run", *(a.replace("gemclean", "snelclean") for a in given)]
    assert legacy.imager_options(["-name", "gemclean"]) == ["-name", "gemclean"]
    w4 = _example("check_w4_unsupported", monkeypatch)
    monkeypatch.setattr(w4, "base_config", _stop)
    with pytest.warns(FutureWarning), pytest.raises(_Stop) as at:
        w4.main([str(tmp_path / "w4"), *given])
    assert at.value.args[0][1] == Path("/x/bin")


@pytest.mark.parametrize(
    "given",
    [["--gemclean", "/x/bin"], ["--gemclean=/x/bin"], ["--snelclean=/x/bin"]],
)
@pytest.mark.filterwarnings("ignore:--gemclean is now:FutureWarning")
def test_check_w2b_takes_the_option_in_every_form(given, tmp_path, monkeypatch):
    w2b = _example("check_w2b", monkeypatch)
    seen = []
    monkeypatch.setattr(w2b, "Path", lambda p: seen.append(str(p)) or Path(p))
    monkeypatch.setattr(w2b.shutil, "copy", _stop)
    with pytest.raises(_Stop):
        w2b.main(["check_w2b.py", str(tmp_path / "w2b"), *given])
    assert "/x/bin" in seen


W2B = ("--gemclean", "--snelclean", "--freqint", "--strategy")


@pytest.mark.parametrize("equals", [False, True], ids=["space", "equals"])
@pytest.mark.parametrize("kind", [str, Path])
@pytest.mark.parametrize("name", W2B)
@pytest.mark.filterwarnings("ignore:--gemclean is now:FutureWarning")
def test_check_w2b_reads_its_arguments_as_before(name, kind, equals, monkeypatch):
    """`--option=VALUE` is new, for a string where an option can stand. All else
    is read as before the rename, by the first `args.index(name) + 1`."""
    w2b = _example("check_w2b", monkeypatch)

    def before(args, *names):
        found = [args.index(n) for n in names if n in args]
        return args[min(found) + 1] if found else None

    given = [kind(f"{name}=8")] if equals else [kind(name), "8"]
    places = {"option": ["run", *given], "positional": [*given, "9"]}
    for other in W2B:
        places[f"value of {other}"] = ["run", other, *given, "9"]
        places[f"after {other}"] = ["run", other, "7", *given]
    for place, args in places.items():
        for names in (W2B[:2], W2B[2:3], W2B[3:]):
            want = before(args, *names)
            stands = place == "option" or place.startswith("after")
            if equals and kind is str and stands and name in names and want is None:
                want = "8"
            assert w2b.option(args, *names) == want, (place, args, names)


def test_check_w2b_takes_a_path_as_it_is(tmp_path, monkeypatch):
    w2b = _example("check_w2b", monkeypatch)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(w2b.shutil, "copy", _stop)
    for run in (Path("run"), Path("--strategy=v1"), "--strategy=v2"):
        with pytest.raises(_Stop) as at:
            w2b.main(["check_w2b.py", run, "--strategy=s=1.yaml"])
        folder = tmp_path / run
        assert at.value.args[0] == (Path("s=1.yaml"), folder / "strategy.yaml")


def test_the_g6_summary_reads_no_old_times_for_new_ones_it_cannot_read(
    tmp_path, monkeypatch
):
    module = _g6_summary()
    monkeypatch.setattr(sys, "argv", ["summary.py", str(tmp_path), "a"])
    text = "Maximum resident set size (kbytes): 1000\n"
    (tmp_path / "time-gemclean-a.txt").write_text(text)
    (tmp_path / "time-snelclean-a.txt").mkdir()
    with pytest.raises(OSError):
        module.main()


@pytest.mark.parametrize(
    "name, function, args",
    [
        ("check_selfcal_arms", "image_text", ()),
        ("check_selfcal_arms", "config_text", None),
        ("check_w2b", "config_text", {"stages": ["image"]}),
        ("check_w4_unsupported", "base_config", ("strategy.yaml",)),
    ],
)
def test_the_checkers_take_the_old_keyword(name, function, args, monkeypatch):
    module = _example(name, monkeypatch)
    call = getattr(module, function)
    if args is None:
        args = next(iter(module.SCHEDULES))
    args, more = ((), args) if isinstance(args, dict) else (args, {})
    with pytest.warns(FutureWarning, match="gemclean is now snelclean"):
        old = call(*args, gemclean="/x/bin", **more)
    assert old == call(*args, snelclean="/x/bin", **more)
    assert "/x/bin" in str(old)
    with pytest.warns(FutureWarning, match="GEMCLEAN is now SNELCLEAN"):
        assert module.GEMCLEAN == module.SNELCLEAN


def _g6_summary():
    spec = importlib.util.spec_from_file_location(
        "rename_g6_summary", ROOT / "tools" / "oracles" / "g6" / "summary.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_g6_summary_reads_the_times_of_before(tmp_path, monkeypatch):
    """It gave null for a run of before the rename."""
    module = _g6_summary()
    monkeypatch.setattr(sys, "argv", ["summary.py", str(tmp_path), "a"])
    line = "Maximum resident set size (kbytes): {}\n"
    for name, kbytes in (("gemclean", 1_000_000), ("snelclean", 2_000_000)):
        (tmp_path / f"time-{name}-a.txt").write_text(line.format(kbytes))
        module.main()
        got = json.loads((tmp_path / "a-summary.json").read_text())
        assert got["peak_gb_snelclean"] == kbytes * 1024 / 1e9


def test_the_old_variable_function():
    assert legacy.old_variable("SNEL_DATA") == "RANG_DATA"
    assert legacy.old_variable("SNEL_CLEAN_SIMD") == "RANG_GEMCLEAN_SIMD"
    assert legacy.old_variable("PATH") == "PATH"


def test_the_old_variable_of_the_selfcal_arms(monkeypatch):
    monkeypatch.delenv("SNEL_ARMS_SNELCLEAN", raising=False)
    monkeypatch.setenv("SNEL_ARMS_GEMCLEAN", "/x/bin")
    with pytest.warns(FutureWarning, match="SNEL_ARMS_GEMCLEAN is now SNEL_ARMS_SN"):
        assert _example("check_selfcal_arms", monkeypatch).SNELCLEAN == "/x/bin"
    monkeypatch.setenv("SNEL_ARMS_SNELCLEAN", "/y/bin")
    assert _example("check_selfcal_arms", monkeypatch).SNELCLEAN == "/y/bin"


@pytest.mark.parametrize("name", ["check_selfcal_arms", "check_c5b"])
@pytest.mark.parametrize("imager", ["gemclean", "snelclean"])
def test_the_scorers_read_a_summary_of_either_name(name, imager, tmp_path, monkeypatch):
    module = _example(name, monkeypatch)
    arm, loop = ("u", "pa") if name == "check_c5b" else next(iter(module.SCHEDULES))
    d, _, run_dir = module.paths(tmp_path, "case", arm, loop)
    (run_dir / "selfcal").mkdir(parents=True)
    step = {"wall_seconds": 1.0}
    rounds = [dict.fromkeys(("image", "model", "solve", "apply"), step)]
    summary = {
        imager: "/b",
        f"{imager}_sha256": "ab",
        "fields": [{"rounds": rounds, "final_image": step}],
    }
    (run_dir / "selfcal" / "summary.json").write_text(json.dumps(summary))
    (d / "stage-timing.json").write_text('{"wall_s_with_lock_wait": 1.0}')
    if hasattr(module, "HELD_OUT") and isinstance(module.HELD_OUT, dict):
        monkeypatch.setitem(module.HELD_OUT, loop, ())
    monkeypatch.setattr(module.c5, "columns", _stop)  # the first read of the MS
    with pytest.raises(_Stop):
        module.score(tmp_path, "case", arm, loop)


def test_the_notebook_clears_the_variable_under_every_name():
    notebook = json.loads((ROOT / "notebooks/09-cpu-and-gpu.ipynb").read_text("utf-8"))
    lines = [x for c in notebook["cells"] for x in c["source"]]
    (line,) = [x.strip() for x in lines if x.strip().startswith("env = {")]
    names = ("SNEL_CLEAN_SIMD", *legacy.old_variables("SNEL_CLEAN_SIMD"))
    fake = types.SimpleNamespace(environ={**dict.fromkeys(names, "scalar"), "A": "b"})
    scope = {"os": fake}
    exec(line, scope)  # noqa: S102 (the notebook's own line)
    assert scope["env"] == {"A": "b"}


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
