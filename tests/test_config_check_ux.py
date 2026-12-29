# SPDX-License-Identifier: MIT
"""`snel config check` usability (issues #324, #327, #329, #333): every
problem at once, one line for one bad term, data columns checked against the
MS, and the `--all` help. On W2's synthetic MS (`test_w2_commands.make_ms`,
DATA only); messages and checks only, nothing is written."""

import copy
from pathlib import Path

import pytest
from snel import core_config, core_ms_write
from snel import core_pipeline as pipe
from test_w4_unsupported import refused, run, twin, works, write

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "ms-to-image" / "config.yaml"

needs_writer = pytest.mark.skipif(
    not core_ms_write.has_creator(), reason="extension built without the table writer"
)


# -- #324: every problem at once ----------------------------------------------


@needs_writer
def test_three_independent_faults_are_reported_together(tmp_path, capsys):
    ms = twin(tmp_path, "x")
    config = write(
        tmp_path,
        flag={"strategy": "nothere.yaml"},
        calibrate={"refant": "m999"},
        image={"column": "NOPE_DATA"},
    )
    refused(
        capsys,
        "check",
        config,
        ms,
        "flag.strategy: no file",
        "calibrate.refant: no antenna named 'm999'",
        "image.column:",
        "NOPE_DATA",
    )


@needs_writer
def test_refusals_files_and_the_ms_are_reported_together(tmp_path, capsys):
    ms = twin(tmp_path, "x")
    config = write(
        tmp_path,
        data={"write_weights": True, "weights": "as_is"},
        flag={"strategy": "nothere.yaml"},
        image={"column": "NOPE_DATA"},
    )
    refused(
        capsys,
        "check",
        config,
        ms,
        "data.write_weights",
        "flag.strategy: no file",
        "image.column:",
    )
    with pytest.raises(core_config.ConfigError) as err:
        pipe.check_config(config, ms, ["flag", "image"])
    assert err.value.errors[0][0] == "data.write_weights"
    assert any("NOPE_DATA" in p for p in err.value.problems)


@needs_writer
def test_checks_that_need_resolved_fields_are_named_as_not_checked(tmp_path, capsys):
    ms = twin(tmp_path, "x")
    config = write(
        tmp_path,
        calibrate={"model": {"source": "setjy"}},
        image={"fields": ["NOPE"]},
    )
    code, err = run(capsys, "check", config, ms)
    assert code == 2
    assert "NOPE" in err
    assert "not checked: setjy model, complex-term transfer (apply)" in err
    assert "need the problems above fixed first" in err


def test_schema_errors_say_what_was_not_checked(tmp_path):
    path = tmp_path / "c.yaml"
    path.write_text("version: 1\nflag: {strategy: nothere.yaml, nope: 1}\n")
    with pytest.raises(core_config.ConfigError) as err:
        pipe.check_config(path)
    assert "flag.nope: unknown key" in str(err.value)
    assert "not checked: the refusals and the input files" in str(err.value)


# -- #325: a nearby spelling in the same section --------------------------------


@pytest.mark.parametrize(
    "section, path, correction",
    [
        ({"imgae": {}}, "imgae", "image"),
        ({"image": {"nitre": 10}}, "image.nitre", "niter"),
        ({"image": {"weight": "brigs"}}, "image.weight", "briggs"),
        ({"run": {"stages": ["flag", "aply"]}}, "run.stages[1]", "apply"),
        (
            {"selfcal": {"terms": [{"type": "Sd", "solnit": 1}]}},
            "selfcal.terms[0].solnit",
            "solint",
        ),
        (
            {"apply": {"targets": [{"field": "target", "tabels": []}]}},
            "apply.targets[0].tabels",
            "tables",
        ),
    ],
)
def test_typo_suggests_one_local_spelling(section, path, correction):
    _, errors = core_config.resolve({"version": 1, **section})
    line = dict(errors)[path]
    assert f"did you mean '{correction}'?" in line
    assert "known:" not in line and "one of" not in line and "takes" not in line


def test_typo_correction_is_on_the_first_line(tmp_path, capsys):
    from snel import core_cli

    path = tmp_path / "typo.yaml"
    path.write_text("version: 1\nimage: {auto_thresold: 3}\n")
    with pytest.raises(SystemExit) as exc:
        core_cli.dispatch(["config", "check", str(path)])
    assert exc.value.code == 2
    first = capsys.readouterr().err.splitlines()[0]
    assert "image.auto_thresold" in first and "did you mean 'auto_threshold'?" in first


# -- #327: one bad term, one line -----------------------------------------------


def test_a_bad_term_type_gives_one_error_not_ten():
    raw = core_config.load(EXAMPLE)
    raw["calibrate"]["primary"]["terms"][0]["type"] = "KK"
    _, errors = core_config.resolve(raw)
    assert errors == [
        (
            "calibrate.primary.terms[0].type",
            "unknown term type 'KK', did you mean 'K'?",
        )
    ]


def test_references_to_a_missing_name_collapse_into_one_line():
    raw = copy.deepcopy(core_config.load(EXAMPLE))
    for term in raw["calibrate"]["secondary"]["terms"]:
        term["preapply"] = ["Kx", "B"]
    _, errors = core_config.resolve(raw)
    assert errors == [
        (
            "calibrate.secondary.terms[0].preapply[0]",
            "no term named 'Kx' (also used in calibrate.secondary.terms[1].preapply[0])",
        )
    ]


def test_a_bad_term_keeps_refusing_a_reference_to_no_term():
    raw = core_config.load(EXAMPLE)
    raw["calibrate"]["primary"]["terms"][0]["type"] = "KK"
    raw["apply"]["targets"][0]["tables"][0] = "Kx"
    _, errors = core_config.resolve(raw)
    assert [p for p, _ in errors] == [
        "calibrate.primary.terms[0].type",
        "apply.targets[0].tables[0]",
    ]


# -- #331: numerical domains, including usable boundary values ------------------


@pytest.mark.parametrize(
    "path, bad, good",
    [
        ("fields.target", -1, 0),
        ("data.scans", [1, -1], [0, 1]),
        ("data.memory_limit_gb", float("inf"), "auto"),
        ("data.spool_wait_s", 0, 0.5),
        ("data.dask_memory_gb", float("inf"), 1),
        ("data.dask_wait_s", float("inf"), 1),
        ("flag.calibrator_model.width_mhz", -1, 0.5),
        ("flag.line_safe.growfreq", -1, 0),
        ("flag.line_safe.growfreq", 101, 100),
        ("flag.residual.sigma", 0, 1),
        ("flag.residual.global_sigma", 0, 1),
        ("flag.residual.persist", -1, 1),
        ("flag.residual.guard", 1.1, 1),
        ("flag.residual.tripwire", -0.1, 0),
        ("flag.residual.tripwire", 1.1, 1),
        ("calibrate.solver_flags.persist", -1, 1),
        ("calibrate.solver_flags.tripwire", 1.1, 1),
        ("calibrate.refant", ["m001", -1], [0, "m001"]),
        ("calibrate.refant_maxdist", -1, 0),
        ("calibrate.refant_minbase", -1, 0),
        ("calibrate.minsnr", -1, 0),
        ("calibrate.minblperant", -1, 0),
        ("calibrate.polcal.feed_angle_rotation", float("nan"), -90),
        ("apply.reweight.chanbin", 0, 1),
        ("apply.reweight.minsamp", 0, 1),
        ("apply.reweight.smooth", -1, 0),
        ("apply.reweight.timebin", "0s", "0.5s"),
        ("apply.reweight.timebin", "inf", "scan"),
        ("image.scale", "0asec", "1mas"),
        ("image.taper_gaussian", "-2asec", 0),
        ("image.niter", -1, 0),
        ("image.nmiter", -1, 0),
        ("image.auto_mask_nmiter", -1, 0),
        ("image.threads", -1, 0),
        ("image.robust", float("inf"), -9),
        ("image.robust", 10**400, 2),
        ("image.auto_threshold", -1, 0),
        ("image.threshold", -1, 0),
        ("image.gain", 0, 0.1),
        ("image.gain", 2, 1.5),
        ("image.mgain", 0, 0.1),
        ("image.mgain", 2, 1),
        ("image.wgridder_accuracy", 0, "1e-7"),
        ("image.channels_out", 0, 1),
        ("image.average_channels", 0, 1),
        ("image.auto_mask", -1, 5),
        ("image.abs_auto_mask", -1, 0),
        ("image.taper_tukey", -1, 0),
        ("image.taper_inner_tukey", -1, 0),
        ("image.minuv_l", -1, 0),
        ("image.maxuv_l", -1, 0),
        ("image.minuvw_m", -1, 0),
        ("image.maxuvw_m", -1, 0),
        ("image.multiscale_scales", [0, -1], [0, 1.5]),
        ("image.multiscale_max_scales", -1, 0),
        ("image.multiscale_scale_bias", 0, 1.5),
        ("image.multiscale_gain", 0, 0.1),
        ("image.multiscale_gain", 1.1, 1),
        ("selfcal.minuvw_m", -1, 0),
        ("selfcal.cleanmask_boxsize", 1, 2),
        ("selfcal.cleanmask_dilate", -1, 0),
        ("selfcal.clean_cutoff", [0, float("nan")], [0]),
        ("line.transfer_model.channels_out", 0, 1),
        ("line.transfer_model.spectral_pol", -1, 0),
        ("line.uvlin.fitorder", -1, 0),
        ("line.cube.firstchan", -1, 0),
        ("line.cube.nchans", -1, 0),
        ("line.cube.cell", 0, 0.1),
        ("line.cube.padding", 0.5, 1),
        ("line.cube.robust", float("nan"), -3),
        ("line.cube.taper", -1, 0),
        ("line.cube.niter", -1, 0),
        ("line.cube.gain", 2, 1.5),
        ("line.cube.mgain", 2, 1),
        ("line.cube.auto_mask", -1, 10),
        ("line.cube.auto_threshold", -1, 0),
        ("line.cube.multiscale_scales", [0, -1], [0, 3]),
        ("line.cube.multiscale_bias", 0, 1),
        ("line.cube.batch", 0, 1),
        ("line.cube.mask_iterations", 0, 1),
        ("line.cube.mask_converge", -1, 0.5),
        ("line.mask.kernels_xy", [-1], [0]),
        ("line.mask.kernels_xy", [], [0]),
        ("line.mask.kernels_z", [], [0]),
        ("line.mask.kernels_z", [-1], [1]),
        ("line.mask.kernels_z", [0, 2], [0, 3]),
        ("line.mask.threshold", 0, 1),
        ("line.mask.radius_xy", -1, 0),
        ("line.mask.radius_z", -1, 0),
        ("line.mask.min_xy", -1, 0),
        ("line.mask.min_z", -1, 0),
        ("line.imcontsub.order", -1, 0),
        ("line.imcontsub.segments", 0, 1),
        ("line.imcontsub.fit_tol", -1, 0),
        ("line.imcontsub.fit_tol", 101, 100),
        ("line.imcontsub.blank_noise", -1, 0),
        ("average.chanbin", 0, 1),
        ("average.timebin", -1, 0),
        ("average.timebin", float("inf"), 0),
    ],
)
def test_numeric_range(path, bad, good):
    def errors(value):
        for name in reversed(path.split(".")):
            value = {name: value}
        return core_config.resolve({"version": 1, **value})[1]

    assert errors(good) == []
    problems = errors(bad)
    assert len(problems) == 1
    key, message = problems[0]
    assert key.split("[")[0] == path and message


@pytest.mark.parametrize(
    "kind, key, bad, good",
    [
        ("G", "minsnr", -1, 0),
        ("G", "minblperant", -2, 0),
        ("B", "fillgaps", -1, 0),
        ("K", "solint", "0s", "0.5s"),
        ("complex", "max_iterations", -1, 1),
        ("complex", "stop_fraction", 5, 1),
        ("complex", "stop_criterion", -1, 0),
        ("Sp", "max_iterations", 0, 1),
        ("Sa", "stop_fraction", -0.1, 0.1),
        ("Sd", "stop_criterion", float("inf"), 1e-7),
        ("Sd", "gain_clip", [0, float("inf")], [0, 2]),
        ("Df", "clip", [-1, float("nan")], [-1, 1]),
        ("Xf", "preavg", -1, 0),
        ("Gpol", "smodel", [1, 0, float("inf"), 0], [1, -0.1, 0, 0]),
    ],
)
def test_term_numeric_range(kind, key, bad, good):
    def errors(value):
        block = {"terms": [{"type": kind, key: value}]}
        if kind in core_config.SELFCAL_RUN:
            section = {"selfcal": block}
        else:
            section = {"calibrate": {"primary": block}}
        return core_config.resolve({"version": 1, **section})[1]

    assert errors(good) == []
    (problem,) = errors(bad)
    assert f".terms[0].{key}" in problem[0]


@pytest.mark.parametrize(
    "section, key", [("data", "spool_wait_s"), ("calibrate", "refant_maxdist")]
)
def test_unlimited_wait_and_distance(section, key):
    def resolve(value):
        raw = core_config.loads(f"version: 1\n{section}: {{{key}: {value}}}\n")
        return core_config.resolve(raw)

    config, errors = resolve(".inf")
    assert not errors
    assert config[section][key] == float("inf")
    for bad in ("-.inf", ".nan"):
        assert f"{section}.{key}" in dict(resolve(bad)[1])


@pytest.mark.parametrize("kind", ["complex", "Sp", "Sa", "Sd"])
def test_zero_stop_fraction_would_stop_at_the_first_check(kind):
    block = {"terms": [{"type": kind, "stop_fraction": 0}]}
    section = "calibrate.primary" if kind == "complex" else "selfcal"
    raw = {"calibrate": {"primary": block}} if kind == "complex" else {"selfcal": block}
    _, errors = core_config.resolve({"version": 1, **raw})
    assert "(0, 1]" in dict(errors)[f"{section}.terms[0].stop_fraction"]


@pytest.mark.parametrize("source", ["defaults", "cli.md"])
def test_defaults_document_numeric_ranges(source, capsys):
    from snel import core_cli

    if source == "defaults":
        core_cli.dispatch(["config", "defaults"])
        text = capsys.readouterr().out
    else:
        text = (ROOT / "docs" / "cli.md").read_text(encoding="utf-8")
    for key, expected in [
        ("mgain", "in (0, 1]"),
        ("gain", "in (0, 2)"),
        ("niter", "at least 0"),
        ("scale", "positive"),
        ("auto_threshold", "below auto_mask"),
        ("maxuv_l", "at least minuv_l"),
        ("spectral_pol", "below channels_out"),
        ("reffreq_hz", "above 0"),
        ("solint", "positive"),
        ("kernels_z", "0 or a positive odd width"),
        ("stop_fraction", "in (0, 1]"),
        ("spool_wait_s", ".inf"),
        ("refant_maxdist", ".inf"),
        ("robust", "-2 to 2"),
    ]:
        lines = [
            line
            for line in text.splitlines()
            if line.lstrip("# ").startswith(key + ":")
        ]
        assert lines and all(expected in line for line in lines), lines


@pytest.mark.parametrize("value", [-9, -2, 2, 2.5])
def test_config_check_warns_but_keeps_unusual_briggs_robustness(
    tmp_path, capsys, value
):
    from snel import core_cli

    path = write(
        tmp_path,
        image={"robust": value},
        line={"cube": {"robust": value}},
        run={"stages": ["image", "selfcal", "line"]},
    )
    config = core_cli.dispatch(["config", "check", str(path)])
    assert config["image"]["robust"] == config["line"]["cube"]["robust"] == value
    warnings = [
        line for line in capsys.readouterr().err.splitlines() if ".robust" in line
    ]
    if -2 <= value <= 2:
        assert not warnings
    else:
        assert len(warnings) == 2
        for key in ("image.robust", "line.cube.robust"):
            assert any(
                key in line and str(value) in line and "-2 to 2" in line
                for line in warnings
            )


@pytest.mark.parametrize(
    "section, path",
    [
        ({"cube": {"auto_threshold": 10}}, "line.cube.auto_threshold"),
        (
            {"transfer_model": {"spectral_pol": 2, "channels_out": 2}},
            "line.transfer_model.spectral_pol",
        ),
    ],
)
def test_line_interdependent_ranges(section, path):
    with pytest.raises(core_config.ConfigError) as exc:
        core_config.validate({"version": 1, "line": section}, ["line"])
    assert path in dict(exc.value.errors)


@pytest.mark.parametrize(
    "low, high", [("minuv_l", "maxuv_l"), ("minuvw_m", "maxuvw_m")]
)
def test_baseline_limits_allow_zero_for_no_limit_but_not_an_empty_range(low, high):
    image = {"size": 64, "scale": "2asec", low: 10, high: 0}
    core_config.validate({"version": 1, "image": image}, ["image"])
    image[high] = 9
    with pytest.raises(core_config.ConfigError) as exc:
        core_config.validate({"version": 1, "image": image}, ["image"])
    assert low in dict(exc.value.errors)[f"image.{high}"]


@pytest.mark.parametrize("stage", ["calibrate", "selfcal"])
def test_invalid_global_threshold_names_the_right_key(stage):
    settings = {"solver_flags": {"mode": "quartical", "global_sigma": -1}}
    if stage == "selfcal":
        settings["terms"] = ["Sd"]
    with pytest.raises(core_config.ConfigError) as exc:
        image = {"size": 64, "scale": "2asec"}
        core_config.validate({"version": 1, "image": image, stage: settings}, [stage])
    assert [key for key, _ in exc.value.errors] == [
        f"{stage}.solver_flags.global_sigma"
    ]


@pytest.mark.parametrize(
    "key, bad",
    [("rounds", 0), ("sigma", 0), ("guard", 0), ("guard", 1.1), ("min_cells", -1)],
)
def test_solver_flag_range_gives_a_config_error(key, bad):
    flags = {"mode": "quartical", key: bad}
    with pytest.raises(core_config.ConfigError) as exc:
        core_config.validate(
            {"version": 1, "calibrate": {"solver_flags": flags}}, ["calibrate"]
        )
    assert f"calibrate.solver_flags.{key}" in dict(exc.value.errors)


# -- #329: the named column exists ------------------------------------------------


@needs_writer
@pytest.mark.parametrize(
    ("extra", "word"),
    [
        ({"image": {"column": "NOPE_DATA"}}, "image.column:"),
        ({"flag": {"column": "NOPE_DATA"}}, "flag.column:"),
        (
            {"calibrate": {"model": {"source": "column", "column": "NOPE_DATA"}}},
            "calibrate.model.column:",
        ),
    ],
)
def test_a_column_the_ms_lacks_is_refused_by_check(tmp_path, capsys, extra, word):
    ms = twin(tmp_path, "x")
    refused(capsys, "check", write(tmp_path, **extra), ms, word, "has no NOPE_DATA")


@needs_writer
def test_a_column_an_earlier_stage_writes_is_not_refused(tmp_path, capsys):
    ms = twin(tmp_path, "x")
    corrected = write(tmp_path, "c.yaml", image={"column": "CORRECTED_DATA"})
    works(capsys, "check", corrected, ms)  # apply writes it (check runs every stage)
    with pytest.raises(pipe.Refused, match="image.column: .* has no CORRECTED_DATA"):
        pipe.check_config(corrected, ms, ["image"])  # nothing writes it first
    model = write(
        tmp_path,
        "m.yaml",
        calibrate={"model": {"source": "setjy"}},
        image={"column": "MODEL_DATA"},
    )
    config = core_config.validate(core_config.load(model), ["calibrate", "image"])
    info = pipe.inspect_ms(ms)
    assert pipe.column_problems(config, info, ["calibrate", "image"]) == []
    assert pipe.column_problems(config, info, ["image"]) != []


def test_column_names_keep_their_schema_pattern():
    raw = {"version": 1, "image": {"column": "nope data"}}
    _, errors = core_config.resolve(raw)
    assert errors[0][0] == "image.column"


# -- #333: the --all help -----------------------------------------------------------


def test_config_check_all_help_says_what_it_does(capsys):
    from snel import core_cli

    with pytest.raises(SystemExit):
        core_cli.dispatch(["config", "check", "-h"])
    out = " ".join(capsys.readouterr().out.split())
    assert "check for every stage, not only run.stages" in out
    assert "list what every stage cannot run yet" not in out
