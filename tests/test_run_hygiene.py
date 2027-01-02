# SPDX-License-Identifier: MIT
"""`snel config check`, `run` and `execute` hygiene (v0.7.0 first wave):
missing or malformed strategy, LSM and mask files refused without an MS
(#323); explicit reference antennas checked against ANTENNA (#322); the
contents of referenced files compared when a run resumes (#274); a stage
made by code a later release changed marked stale (#272)."""

import json
import re
import shutil
from pathlib import Path

import pytest
from snel import core_config, strategies
from snel import core_pipeline as pipe

ROOT = Path(__file__).resolve().parents[1]
STRATEGY = ROOT / "examples" / "ms-to-image" / "strategy.yaml"
GOOD = STRATEGY.read_text(encoding="utf-8")


def _config(tmp_path, text):
    path = tmp_path / "c.yaml"
    path.write_text("version: 1\n" + text, encoding="utf-8")
    return path


# -- #323: strategy, LSM and mask files -----------------------------------------


def test_config_check_refuses_a_missing_strategy_without_an_ms(tmp_path):
    path = _config(tmp_path, "run: {stages: [flag]}\nflag: {strategy: nothere.yaml}\n")
    with pytest.raises(pipe.Refused) as err:
        pipe.check_config(path)
    assert "flag.strategy: no file" in str(err.value)
    assert str(tmp_path / "nothere.yaml") in str(err.value)
    (tmp_path / "nothere.yaml").write_text(GOOD, encoding="utf-8")
    pipe.check_config(path)


def test_config_check_refuses_an_unknown_task_and_unused_kwargs(tmp_path):
    (tmp_path / "s.yaml").write_text(
        "strategies:\n"
        "  - name: one\n    task: sum_threshold\n    kwargs:\n      bogus: 3\n"
        "  - name: two\n    task: no_such_task\n",
        encoding="utf-8",
    )
    path = _config(tmp_path, "run: {stages: [flag]}\nflag: {strategy: s.yaml}\n")
    with pytest.raises(pipe.Refused) as err:
        pipe.check_config(path)
    text = str(err.value)
    assert "step 1 (one, sum_threshold): unused kwargs" in text and "bogus" in text
    assert "step 2 (two): unknown task 'no_such_task'" in text


def test_strategy_problems_accepts_the_shipped_strategies():
    for path in (ROOT / "examples").rglob("*strategy*.yaml"):
        assert pipe.strategy_problems(path.read_text(encoding="utf-8")) == [], path


def test_an_a_term_strategy_is_checked_when_calibrate_runs(tmp_path):
    path = _config(
        tmp_path,
        "run: {stages: [calibrate]}\n"
        f"flag: {{strategy: {STRATEGY.as_posix()}}}\n"
        "calibrate:\n  primary:\n    terms:\n"
        "      - {type: G}\n      - {type: A, strategy: gone.yaml}\n",
    )
    config = core_config.validate(core_config.load(path), ["calibrate"])
    missing = pipe._missing_model_files(config, path, ["calibrate"])
    assert len(missing) == 1
    assert missing[0].startswith("calibrate.primary.terms[1].strategy: no file")
    assert pipe._missing_model_files(config, path, ["image"]) == []


def test_config_check_refuses_a_missing_mask_without_an_ms(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    path = _config(
        tmp_path,
        "run: {stages: [image]}\nimage: {size: [64, 64], scale: 1asec, "
        "fits_mask: m.fits}\n",
    )
    with pytest.raises(pipe.Refused) as err:
        pipe.check_config(path)
    assert "image.fits_mask: no file" in str(err.value)
    (tmp_path / "m.fits").write_bytes(b"")
    pipe.check_config(path)


# -- #322: reference antennas -----------------------------------------------------

ANTENNAS = [f"m{i:03d}" for i in range(64)]


def _refant_config(**calibrate):
    raw = {"version": 1, "calibrate": calibrate}
    config, errors = core_config.resolve(raw)
    assert errors == [], errors
    return config


def test_an_unknown_refant_name_is_refused():
    config = _refant_config(refant="m999")
    (text,) = pipe.refant_problems(config, ANTENNAS, ["calibrate"])
    assert text.startswith("calibrate.refant: no antenna named 'm999'")
    assert "64 antennas" in text
    assert pipe.refant_problems(config, ANTENNAS, ["image"]) == []


def test_known_names_indices_and_auto_pass():
    for refant in ("m000", ["m010", "m020"], 3, "auto", None):
        config = _refant_config(refant=refant)
        assert pipe.refant_problems(config, ANTENNAS, ["calibrate"]) == [], refant


def test_an_index_out_of_range_and_a_term_refant_are_refused():
    config = _refant_config(
        refant=64,
        primary={"terms": [{"type": "G", "refant": ["m001", "x9"]}]},
    )
    out = pipe.refant_problems(config, ANTENNAS, ["calibrate"])
    assert out[0].startswith("calibrate.refant: no antenna 64")
    assert out[1].startswith("calibrate.primary.terms[0].refant: no antenna named 'x9'")


def test_selfcal_checks_its_own_refant_else_calibrates():
    config = _refant_config(refant="m999")
    (text,) = pipe.refant_problems(config, ANTENNAS, ["selfcal"])
    assert text.startswith("calibrate.refant:")
    config["selfcal"]["refant"] = ["nope"]
    (text,) = pipe.refant_problems(config, ANTENNAS, ["selfcal"])
    assert text.startswith("selfcal.refant: no antenna named 'nope'")


def test_preflight_refuses_an_unknown_refant(monkeypatch):
    config = _refant_config(refant="m999")
    monkeypatch.setattr(pipe, "check_data", lambda *a: [])
    monkeypatch.setattr(pipe, "resolve_fields", lambda *a, **k: [0])
    monkeypatch.setattr(pipe, "_selection_problems", lambda *a: [])
    monkeypatch.setattr(pipe, "_setjy_problems", lambda *a: [])
    monkeypatch.setattr(pipe, "_polcal_problems", lambda *a: [])
    monkeypatch.setattr(pipe, "memory_problems", lambda *a: [])
    monkeypatch.setattr(pipe.cal_refant, "problems", lambda *a: [])
    info = {"ms": Path("sim.ms"), "antennas": ANTENNAS, "columns": ["DATA"]}
    with pytest.raises(pipe.Refused, match="no antenna named 'm999'"):
        pipe.preflight(config, info, ["calibrate"])


# -- #274 and #272: resuming a run -------------------------------------------------

CODE = {"snelkat": "0.6.0", "git": "v0.6.0-1-gabc", "extension_sha256": "e" * 64}


@pytest.fixture
def harness(tmp_path, monkeypatch):
    """execute with MS inspection, preflight and stage work replaced."""
    ms = tmp_path / "x.ms"
    ms.mkdir()
    ran = []
    info = {"ms": ms, "telescope": "MeerKAT", "antennas": ANTENNAS}
    monkeypatch.setattr(pipe, "inspect_ms", lambda ms: info)
    monkeypatch.setattr(pipe, "preflight", lambda *a: None)

    def stage(name):
        def run(ctx):
            ran.append(name)
            return {"stage": name}

        return run

    monkeypatch.setattr(
        pipe, "STAGE_FUNCTIONS", {s: stage(s) for s in core_config.STAGES}
    )
    (tmp_path / "s.yaml").write_text(GOOD, encoding="utf-8")
    path = _config(
        tmp_path,
        "run: {stages: [flag, image]}\nflag: {strategy: s.yaml}\n"
        "image: {size: [64, 64], scale: 1asec}\n",
    )
    config = core_config.validate(core_config.load(path), ["flag", "image"])

    def go(stages=("flag", "image"), **kw):
        del ran[:]
        lines = []
        pipe.execute(
            config,
            path,
            ms,
            list(stages),
            run_dir=tmp_path / "run",
            log=lines.append,
            **kw,
        )
        return list(ran), lines

    go.path, go.tmp, go.state = path, tmp_path, tmp_path / "run" / "state.json"
    go.config, go.info = config, info
    go.code = dict(CODE)
    monkeypatch.setattr(pipe, "code_identity", lambda: dict(go.code))
    return go


def test_the_state_records_inputs_and_code(harness):
    assert harness()[0] == ["flag", "image"]
    state = json.loads(harness.state.read_text(encoding="utf-8"))
    flag = state["stages"]["flag"]
    assert flag["code"] == CODE
    assert set(flag["inputs"]) == {"flag.strategy"}
    assert flag["inputs"]["flag.strategy"]["sha256"] == pipe._sha256_file(
        harness.tmp / "s.yaml"
    )
    assert state["stages"]["image"]["inputs"] == {}
    assert harness()[0] == []


def test_refused_stage_names_its_edited_keys_only(harness):
    harness(["selfcal"])
    config = harness.config
    config["image"]["niter"] += 1
    config["selfcal"]["terms"][0]["max_iterations"] += 1
    config["apply"]["column"] = "ANOTHER"
    config["data"]["chunk_rows"] = 42  # resource, outside the hash
    harness(["line"])  # replaces config.resolved.json, not selfcal's settings
    with pytest.raises(pipe.Refused) as exc:
        harness(["selfcal"])
    line = str(exc.value)
    assert "image.niter: 1000000 -> 1000001" in line
    assert "selfcal.terms[0].max_iterations: 50 -> 51" in line
    assert "apply.column: CORRECTED_DATA -> ANOTHER" in line
    assert "chunk_rows" not in line
    assert "--force selfcal" in line


def test_reordered_terms_show_the_old_and_new_order_once(harness):
    harness(["selfcal"])
    harness.config["selfcal"]["terms"].reverse()
    with pytest.raises(pipe.Refused) as exc:
        harness(["selfcal"])
    line = str(exc.value)
    assert "selfcal.terms: [Sp, Sa] -> [Sa, Sp]" in line
    assert line.count("selfcal.terms") == 1


def test_run_warns_once_for_unusual_robustness_in_shared_image_settings(harness):
    harness.config["image"]["robust"] = -9
    ran, lines = harness(["image", "selfcal"])
    assert ran == ["image", "selfcal"]
    (warning,) = [line for line in lines if "image.robust" in line]
    assert "warning" in warning and "-9" in warning and "-2 to 2" in warning


def test_refused_stage_does_not_name_unchanged_defaults(harness):
    harness(["flag"])
    harness.config["flag"]["line_safe"]["growfreq"] = 70
    with pytest.raises(pipe.Refused) as exc:
        harness(["flag"])
    line = str(exc.value)
    assert "flag.line_safe.growfreq" in line
    assert "protect" not in line and "galactic_hi" not in line
    assert "restores the flags" in line


@pytest.mark.parametrize(
    "stage, group, key, value, change",
    [
        ("calibrate", "model", "extrapolate", True, "false -> true"),
        ("line", "doppler", "one_pass", True, "false -> true"),
        ("line", "mask", "boxcar_f64", True, "false -> true"),
        ("line", "imcontsub", "blank_noise", 1.2, "0.0 -> 1.2"),
    ],
)
def test_refusal_shows_a_nested_default_omitted_from_the_hash(
    harness, stage, group, key, value, change
):
    harness([stage])
    harness.config[stage][group][key] = value
    with pytest.raises(pipe.Refused) as exc:
        harness([stage])
    assert f"{stage}.{group}.{key}: {change}" in str(exc.value)


@pytest.mark.parametrize(
    "stage, section, group, mode",
    [
        ("calibrate", "flag", "residual", "calibrators"),
        ("image", "image", "learned", "settings"),
    ],
)
def test_enabling_a_group_only_names_the_switch_when_off_was_not_recorded(
    harness, stage, section, group, mode
):
    harness([stage])
    harness.config[section][group]["mode"] = mode
    with pytest.raises(pipe.Refused) as exc:
        harness([stage])
    line = str(exc.value)
    assert f"{section}.{group}.mode: off -> {mode}" in line
    assert line.count(f"{section}.{group}.") == 1


@pytest.mark.parametrize("value", [-0.0, -0.5])
def test_refusal_uses_the_same_number_representation_as_the_hash(harness, value):
    harness(["image"])
    harness.config["image"]["robust"] = value
    with pytest.raises(pipe.Refused) as exc:
        harness(["image"])
    assert f"image.robust: 0.0 -> {value}" in str(exc.value)


def test_refused_stage_without_recorded_settings_cannot_name_the_key(harness):
    harness(["image"])
    state = json.loads(harness.state.read_text(encoding="utf-8"))
    del state["stages"]["image"]["config"]
    harness.state.write_text(json.dumps(state), encoding="utf-8")
    harness.config["image"]["niter"] += 1
    with pytest.raises(pipe.Refused) as exc:
        harness(["image"])
    line = str(exc.value)
    assert "cannot name" in line and "did not record" in line
    assert "image.niter" not in line and "--force image" in line


def test_an_edited_strategy_refuses_until_forced(harness):
    harness()
    (harness.tmp / "s.yaml").write_text(GOOD + "\n# edited\n", encoding="utf-8")
    with pytest.raises(pipe.Refused) as err:
        harness()
    assert "flag finished with other contents of flag.strategy" in str(err.value)
    assert "--force flag" in str(err.value)
    assert harness(force=("flag",))[0] == ["flag", "image"]  # image went stale
    assert harness()[0] == []


def test_a_stage_from_before_274_adopts_its_inputs(harness):
    harness()
    state = json.loads(harness.state.read_text(encoding="utf-8"))
    del state["stages"]["flag"]["inputs"]
    harness.state.write_text(json.dumps(state), encoding="utf-8")
    assert harness()[0] == []
    state = json.loads(harness.state.read_text(encoding="utf-8"))
    assert "inputs_adopted" in state["stages"]["flag"]
    (harness.tmp / "s.yaml").write_text(GOOD + "\n# edited\n", encoding="utf-8")
    with pytest.raises(pipe.Refused, match="other contents of flag.strategy"):
        harness()


def test_a_stage_from_before_274_compares_the_summary_strategy_digest(harness):
    import hashlib

    harness()
    state = json.loads(harness.state.read_text(encoding="utf-8"))
    del state["stages"]["flag"]["inputs"]
    old = hashlib.sha256(b"another strategy").hexdigest()
    state["stages"]["flag"]["summary"]["strategy_sha256"] = old
    harness.state.write_text(json.dumps(state), encoding="utf-8")
    with pytest.raises(pipe.Refused, match="other contents of flag.strategy"):
        harness()


# -- #705: a stage on its own starts from what an older configuration made --------

CHAIN = ["flag", "calibrate", "apply", "image", "selfcal"]


@pytest.fixture
def chain(harness, tmp_path):
    """`harness` on an MS with four fields and a sky model for calibrate."""
    lsm = tmp_path / "sky.lsm"
    lsm.write_bytes(b"sky")
    harness.info["fields"] = ["flux", "gain", "pol", "target"]
    harness.config["calibrate"]["model"].update(source="lsm", lsm=str(lsm))
    harness.config["fields"].update(
        fcal=["flux"], gcal=["gain"], xcal=["pol"], target=["target"]
    )
    harness.lsm = lsm
    return harness


def _warned(lines):
    """The #705 warnings, as [(the stages that run, {earlier stage: edits})]."""
    out = []
    for line in lines:
        if "earlier stages may be out of date" in line:
            users, text = line.split(": earlier stages may be out of date: ")
            rows = [
                part.split(", made before an edit of ")
                for part in text.split(". If the edit")[0].split("; ")
            ]
            assert f"run `snel {rows[0][0]} ... --force`" in text
            out.append((users.removeprefix("snel: warning: "), dict(rows)))
    return out


def _forget(harness, *keys):
    """The state as a release before #705 (or older) wrote it."""
    state = json.loads(harness.state.read_text(encoding="utf-8"))
    for entry in state["stages"].values():
        for key in keys:
            entry.pop(key, None)
    harness.state.write_text(json.dumps(state), encoding="utf-8")


@pytest.mark.parametrize("force", [(), ("apply",)])
@pytest.mark.parametrize("section, change, named", [
    ("calibrate", {"minsnr": 7.0}, "calibrate.minsnr"),
    ("calibrate", {"average_time": True}, "calibrate.average_time"),
    ("calibrate", {"refant": "auto-quality"}, "calibrate.refant"),
    ("fields", {"fcal": ["pol"]}, "fields.fcal"),
    ("fields", {"gcal": ["pol"]}, "fields.gcal"),
    ("fields", {"xcal": ["gain"]}, "fields.xcal"),
    ("fields", {"bpcal": ["gain"]}, "fields.bpcal"),
])  # fmt: skip
def test_apply_alone_refuses_tables_of_other_settings(
    chain, force, section, change, named
):
    chain(["calibrate"])
    if force:
        assert chain(["apply"])[0] == ["apply"]
    before = chain.state.read_bytes()
    chain.config[section].update(change)
    with pytest.raises(pipe.Refused, match="old solutions. Run `snel calibrate") as err:
        chain(["apply"], force=force)
    assert named in str(err.value).split(", so apply")[0]
    assert chain.state.read_bytes() == before
    assert chain(["calibrate"], force=("calibrate",))[0] == ["calibrate"]
    assert chain(["apply"])[0] == ["apply"]


def test_apply_alone_refuses_an_edit_behind_another_role(chain):
    chain.config["fields"]["fcal"] = ["gcal"]
    chain(["calibrate"])
    chain.config["fields"]["gcal"] = ["pol"]
    with pytest.raises(pipe.Refused, match="fields.fcal, .*fields.gcal"):
        chain(["apply"])


@pytest.mark.parametrize("key", ["frame", "feed_angle_rotation"])
def test_apply_alone_refuses_a_polcal_edit_without_polcal_terms(chain, key):
    chain(["calibrate"])
    assert chain.config["calibrate"]["polcal"]["terms"] == []
    chain.config["calibrate"]["polcal"][key] = "other"
    with pytest.raises(pipe.Refused, match=f"calibrate.polcal.{key}"):
        chain(["apply"])


def test_an_edited_setting_of_another_section_is_named(chain):
    """Issue #707: calibrate reads flag.static_masks for an A term."""
    chain.config["calibrate"]["primary"]["terms"] = [{"type": "A", "strategy": None}]
    chain(["calibrate"])
    chain.config["flag"]["static_masks"] = "none"
    ran, lines = chain(["apply"])
    assert ran == ["apply"]
    assert _warned(lines) == [("apply", {"calibrate": "flag.static_masks"})]


def test_an_edit_that_an_earlier_version_did_not_record_is_named(chain):
    """Issue #707, from the configuration of the last run."""
    chain.config["calibrate"]["primary"]["terms"] = [{"type": "A", "strategy": None}]
    chain(["calibrate"])
    _forget(chain, "config", "calibrators", "other_settings")
    chain.config["flag"]["static_masks"] = "none"
    ran, lines = chain(["apply"])
    assert ran == ["apply"]
    assert _warned(lines) == [("apply", {"calibrate": "flag.static_masks"})]


def _inherited(chain):
    chain.config["calibrate"]["primary"]["terms"] = [{"type": "A", "strategy": None}]
    chain(["calibrate"])


def test_apply_alone_sees_another_file_in_an_inherited_strategy(chain):
    """An A term without a strategy takes flag.strategy (Codex on #707)."""
    _inherited(chain)
    (chain.tmp / "same.yaml").write_text(GOOD, encoding="utf-8")
    chain.config["flag"]["strategy"] = "same.yaml"
    ran, lines = chain(["apply"])
    assert ran == ["apply"] and _warned(lines) == []
    (chain.tmp / "new.yaml").write_text(GOOD + "\n# new\n", encoding="utf-8")
    chain.config["flag"]["strategy"] = "new.yaml"
    where = r"contents of calibrate.primary.terms\[0\].strategy .*new.yaml"
    with pytest.raises(pipe.Refused, match=where):
        chain(["apply"], force=("apply",))
    _forget(chain, "config", "calibrators")  # an earlier version: only a warning
    ran, lines = chain(["apply"], force=("apply",))
    assert ran == ["apply"] and "new.yaml" in _warned(lines)[0][1]["calibrate"]


def test_an_inherited_strategy_is_not_fetched(chain, monkeypatch, tmp_path):
    _inherited(chain)
    monkeypatch.setenv("SNEL_STRATEGY_CACHE", str(tmp_path / "empty"))
    name = next(n for n in strategies.NAMES if n.startswith("caracal:"))
    chain.config["flag"]["strategy"] = name
    edited, certain = pipe._edits_since(
        json.loads(chain.state.read_text(encoding="utf-8"))["stages"]["calibrate"],
        chain.config, chain.path, "calibrate", chain.info, CODE["snelkat"],
    )  # fmt: skip
    assert edited == ["flag.strategy"] and certain == []


def test_a_refusal_names_the_setting_inside_the_section(chain):
    chain(["calibrate"])
    terms = chain.config["calibrate"]["primary"]["terms"]
    terms.append({"type": "G"})
    chain.config["calibrate"]["model"]["lsm"] = None
    with pytest.raises(pipe.Refused) as err:
        chain(["apply"])
    assert f"calibrate.primary.terms[{len(terms) - 1}].type" in str(err.value)
    assert "calibrate.model.lsm" in str(err.value)


def test_apply_alone_refuses_an_edited_sky_model_but_not_a_missing_one(chain):
    chain(["calibrate"])
    chain.lsm.write_bytes(b"another sky")
    with pytest.raises(pipe.Refused, match="the contents of calibrate.model.lsm"):
        chain(["apply"])
    chain.lsm.unlink()
    assert chain(["apply"])[0] == ["apply"]


@pytest.mark.parametrize("section, change", [
    ("apply", {"parang": None}),
    ("fields", {"fcal": [0]}),  # the same field by its number
    ("fields", {"bpcal": ["fcal"]}),  # what an empty bpcal means
    ("run", {"stages": ["apply"]}),
])  # fmt: skip
def test_apply_alone_takes_what_calibrate_does_not_depend_on(chain, section, change):
    chain(["calibrate"])
    if change == {"parang": None}:
        change = {"parang": not chain.config["apply"]["parang"]}
    chain.config[section].update(change)
    ran, lines = chain(["apply"])
    assert ran == ["apply"] and _warned(lines) == []


@pytest.mark.parametrize("section, change, named", [
    ("fields", {"target": ["gain"]}, "fields.target"),
    ("data", {"scans": [3]}, "data.scans"),
    ("data", {"weights": "uniform"}, "data.weights"),
])  # fmt: skip
def test_apply_alone_warns_of_an_edit_that_may_not_matter(
    chain, section, change, named
):
    chain(["calibrate"])
    chain.config[section].update(change)
    ran, lines = chain(["apply"])
    assert ran == ["apply"] and _warned(lines) == [("apply", {"calibrate": named})]


def test_a_term_named_as_a_role_is_no_reason_to_refuse(chain):
    chain.config["calibrate"]["primary"]["terms"] = [{"type": "G", "name": "target"}]
    chain(["calibrate"])
    chain.config["fields"]["target"] = ["gain"]
    assert chain(["apply"])[0] == ["apply"]


@pytest.mark.parametrize("why", ["not recorded", "another release", "damaged"])
def test_apply_alone_only_warns_without_certain_evidence(chain, why):
    """An older run has no settings, or defaults of its release; an old
    config.resolved.json is not evidence, as any later command rewrites it."""
    chain(["calibrate"])
    if why == "not recorded":
        _forget(chain, "config", "calibrators")
    elif why == "damaged":
        _forget(chain, "calibrators")
    else:
        chain.code = dict(CODE, git="v0.6.1", snelkat="0.6.1")
    chain.config["calibrate"]["minsnr"] = 7.0
    ran, lines = chain(["apply"])
    assert ran == ["apply"]
    ((users, rows),) = _warned(lines)
    named = {"another release": "calibrate.minsnr"}.get(
        why, "a setting of sections fields, data, calibrate"
    )
    assert (users, rows) == ("apply", {"calibrate": named})


@pytest.mark.parametrize("running", ["0.6.0", "0.8.0"])
def test_an_older_run_with_an_edited_sky_model_only_warns(chain, running):
    chain(["calibrate"])
    _forget(chain, "config", "calibrators")
    chain.code = dict(CODE, snelkat=running)
    chain.lsm.write_bytes(b"another sky")
    ran, lines = chain(["apply"], keep_stale_code=True)
    assert ran == ["apply"]
    assert _warned(lines) == [
        ("apply", {"calibrate": f"the contents of calibrate.model.lsm ({chain.lsm})"})
    ]


def test_a_role_that_names_itself_only_warns(chain):
    chain.config["fields"]["gcal"] = ["gcal"]
    assert chain(["calibrate", "image"])[0] == ["calibrate", "image"]
    chain.config["fields"]["gcal"] = ["gain"]
    ran, lines = chain(["apply"])
    assert ran == ["apply"]
    assert _warned(lines) == [("apply", {"calibrate": "fields.gcal"})]


def test_the_sky_model_is_compared_where_the_configuration_names_it(chain):
    """The same relative path beside another configuration file."""
    chain.config["calibrate"]["model"]["lsm"] = "sky.lsm"
    chain(["calibrate"])
    other = chain.tmp / "b"
    other.mkdir()
    (other / "sky.lsm").write_bytes(b"sky")
    info, release = chain.info, CODE["snelkat"]
    entry = json.loads(chain.state.read_text(encoding="utf-8"))["stages"]["calibrate"]

    def edits():
        return pipe._edits_since(
            entry, chain.config, other / "c.yaml", "calibrate", info, release
        )

    chain.lsm.write_bytes(b"edited later, not used here")
    assert edits() == ([], [])
    (other / "sky.lsm").write_bytes(b"another sky")
    named = [f"the contents of calibrate.model.lsm ({other / 'sky.lsm'})"]
    assert edits() == (named, named)


def test_auto_quality_warns_when_a_name_becomes_its_fields(chain):
    chain.info["fields"] = ["flux", "gain", "gain", "target"]
    chain.config["fields"]["xcal"] = []
    chain.config["calibrate"]["refant"] = "auto-quality"
    chain(["calibrate"])
    chain.config["fields"]["gcal"] = [1, 2]
    ran, lines = chain(["apply"])
    assert ran == ["apply"]
    assert _warned(lines) == [("apply", {"calibrate": "fields.gcal"})]


def test_a_checkout_without_a_version_is_not_taken_for_0_6_0(chain):
    chain.code = dict(CODE, snelkat=None)
    chain(["calibrate"])
    chain.config["calibrate"]["xf_calwt"] = not chain.config["calibrate"]["xf_calwt"]
    with pytest.raises(pipe.Refused, match="calibrate.xf_calwt"):
        chain(["apply"])


def test_a_default_that_a_release_changed_does_not_warn(chain):
    """A 0.6.0 stage recorded no version; xf_calwt's old default (#458)."""
    chain(["calibrate"])
    part = core_config._hashed_part(chain.config, "calibrate")
    part["calibrate"]["xf_calwt"] = True
    _forget(chain, "config", "calibrators", "code")
    state = json.loads(chain.state.read_text(encoding="utf-8"))
    state["stages"]["calibrate"]["config_sha256"] = core_config._digest(part)
    chain.state.write_text(json.dumps(state), encoding="utf-8")
    ran, lines = chain(["apply"])
    assert ran == ["apply"] and _warned(lines) == []


def test_calibrate_and_apply_together_are_as_before(chain):
    chain(["calibrate"])
    chain.config["calibrate"]["minsnr"] = 7.0
    with pytest.raises(pipe.Refused) as err:
        chain(["calibrate", "apply"])
    assert str(err.value).startswith("calibrate finished with a different conf")
    assert "apply:" not in str(err.value)
    ran, lines = chain(["calibrate", "apply"], force=("calibrate",))
    assert ran == ["calibrate", "apply"] and _warned(lines) == []


@pytest.mark.parametrize("run, section, change, expect", [
    ("image", "flag", {"column": "OTHER"}, {"flag": "flag.column"}),
    ("image", "calibrate", {"minsnr": 7.0},
     {"calibrate": "calibrate.minsnr", "apply": "calibrate.minsnr"}),
    ("image", "data", {"scans": [3]},
     dict.fromkeys(["flag", "calibrate", "apply"], "data.scans")),
    ("image", "fields", {"xcal": ["gain"]},
     dict.fromkeys(["flag", "calibrate", "apply"], "fields.xcal")),
    ("line", "selfcal", {"rounds": 5}, {"selfcal": "selfcal.rounds"}),
    # line can subtract the model that image wrote, whatever image.write_model is
    ("line", "image", {"niter": 7}, {"image": "image.niter", "selfcal": "image.niter"}),
    ("selfcal", "image", {"niter": 7}, None),
    ("image", "image", {"niter": 7}, None),
    ("image", "data", {"memory_limit_gb": 3.0}, None),
])  # fmt: skip
def test_a_later_stage_warns_of_edits_before_it(chain, run, section, change, expect):
    assert chain(CHAIN)[0] == CHAIN
    chain.config[section].update(change)
    ran, lines = chain([run], force=(run,))
    assert ran == [run]
    assert _warned(lines) == ([(run, expect)] if expect else [])


def test_a_later_stage_warns_of_calibrate_without_apply(chain):
    """calibrate itself writes flags and models."""
    chain(["flag", "calibrate"])
    chain.config["calibrate"]["minsnr"] = 7.0
    _, lines = chain(["image"])
    assert _warned(lines) == [("image", {"calibrate": "calibrate.minsnr"})]


def test_one_warning_for_several_stages_and_none_when_nothing_runs(chain):
    chain(CHAIN)
    chain.config["flag"]["column"] = "OTHER"
    _, lines = chain(["image", "selfcal"], force=("image", "selfcal"))
    assert _warned(lines) == [("image, selfcal", {"flag": "flag.column"})]
    assert _warned(chain(["image"])[1]) == []


def test_an_edited_input_file_warns_and_nothing_is_looked_up(chain, monkeypatch):
    """The strategy is compared where it was found: a named one is not
    fetched again, which can fail offline."""
    chain(CHAIN)
    path = chain.tmp / "s.yaml"
    path.write_text(GOOD + "\n# edited\n", encoding="utf-8")

    def lookup(value, config_path):
        raise OSError("offline")

    monkeypatch.setattr(pipe, "strategy_file", lookup)
    ran, lines = chain(["image"], force=("image",))
    assert ran == ["image"]
    assert _warned(lines) == [
        ("image", {"flag": f"the contents of flag.strategy ({path})"})
    ]


def test_edits_names_what_differs():
    edits = core_config.edits
    old = {"a": {"b": 1, "c": [{"d": 1}, {"d": 2}]}, "e": [1, 2], "f": None}
    assert edits(old, old) == []
    new = {"a": {"b": 2, "c": [{"d": 1}, {"d": 3}]}, "e": [1], "f": {"g": 1}}
    assert edits(old, new) == ["a.b", "a.c[1].d", "e", "f.g"]
    assert edits({"a": None}, {"a": {}}) == ["a"]
    assert edits({"a": 1}, {"a": {"b": 1}}) == ["a"]
    assert edits({"a": [{"b": 1}]}, {"a": []}) == ["a[0].b"]


# -- #276: an MS changed between stages ------------------------------------------


def test_an_ms_changed_after_a_stage_warns_or_refuses(harness):
    ms = harness.tmp / "x.ms"
    (ms / "table.dat").write_bytes(b"t")
    (ms / "table.f0").write_bytes(b"0" * 8)
    harness(stages=("flag",))
    state = json.loads(harness.state.read_text(encoding="utf-8"))
    fp = state["stages"]["flag"]["ms_fingerprint"]["files"]
    assert set(fp) == {"table.dat", "table.f0"}
    # casacore's lock file is rewritten by every open: not part of it
    (ms / "table.lock").write_bytes(b"lock")
    ran, lines = harness(stages=("flag", "image"))
    assert ran == ["image"] and not any("changed after" in t for t in lines)
    # a write outside snel: another size of a storage manager's file
    (ms / "table.f0").write_bytes(b"0" * 16)
    with pytest.raises(pipe.Refused, match="changed after image finished"):
        harness(stages=("image",), force=("image",), strict_inputs=True)
    ran, lines = harness(stages=("image",), force=("image",))
    assert ran == ["image"]
    assert any(
        "warning: x.ms changed after image finished" in t and "table.f0" in t
        for t in lines
    )
    # nothing runs, so nothing is compared
    (ms / "table.f0").write_bytes(b"1" * 32)
    assert harness(strict_inputs=True)[0] == []


def test_other_code_warns_and_keeps_the_stage(harness):
    harness()
    harness.code = dict(CODE, git="v0.6.0-9-gdef")
    ran, lines = harness()
    assert ran == []
    assert any(
        "warning: flag was made by snelkat 0.6.0, git v0.6.0-1-gabc" in t for t in lines
    )


def test_a_release_that_changed_the_stage_marks_it_stale(harness):
    harness.code = dict(CODE, snelkat="0.5.0")
    harness()
    harness.code = dict(CODE)
    ran, lines = harness()
    assert ran == ["image"]  # 0.6.0 changed image, not flag
    assert any("image: stale: snelkat 0.6.0 changed its outputs" in t for t in lines)
    harness.code = dict(CODE, snelkat="0.5.0")
    harness()
    harness.code = dict(CODE)
    ran, _ = harness(keep_stale_code=True)
    assert ran == []


def test_a_stage_without_a_recorded_version_is_0_6_0_or_older(harness):
    """Releases up to 0.6.0 recorded no code: the rows of later releases
    apply, those up to 0.6.0 do not (the version is not known)."""
    harness()
    state = json.loads(harness.state.read_text(encoding="utf-8"))
    for entry in state["stages"].values():
        del entry["code"]
    text = json.dumps(state)
    harness.state.write_text(text, encoding="utf-8")
    ran, lines = harness()  # 0.6.0 itself
    assert ran == [] and any("rang-core 0.6.0 or earlier" in t for t in lines)
    harness.state.write_text(text, encoding="utf-8")
    harness.code = dict(CODE, snelkat="0.7.0")
    assert harness(keep_stale_code=True)[0] == []
    harness.state.write_text(text, encoding="utf-8")
    ran, lines = harness()
    assert ran == ["image"]
    assert any("image: stale: snelkat 0.7.0 changed its outputs" in t for t in lines)


RUN_060 = ROOT / "tests" / "data" / "run-060"
OLD_HASHES = [
    (
        "0.5.0",
        "image",
        "empty",
        "b3bc65e71d8beedc1e987f9329e6f4736a632b3f3591def5ddd6caea07f96b0f",
    ),
    (
        "0.5.0",
        "selfcal",
        "empty",
        "1dbf989074530090239c03792eff6ca40dcea60a590c8bb745b3e2d15166c3f9",
    ),
    (
        "0.6.0",
        "calibrate",
        "on",
        "e06e08c5c173f9b238ad9792c37eefbe26d34dbef575ab99b79954f56a448b94",
    ),
    (
        "0.6.0",
        "calibrate",
        "off",
        "47d3294e299e9ae81aba006478755f4379143e0a70bf40a6bacde2a2de7b4874",
    ),
    (
        "0.6.0",
        "apply",
        "on",
        "757624ae8c08ef7b2455a5b627a7c91ea267c81ebb9ab041193c6a3ea62ea3c0",
    ),
]
CHANGED_070 = ["calibrate", "apply", "image", "selfcal"]


def _resume_060(tmp_path, monkeypatch, made_by=None, running="0.7.0", edit=None):
    """`run` in `running` on the state of a run that rang-core 0.6.0 finished
    (written by the PyPI wheel), the stages' work replaced; `made_by` records
    another version as the one that made its stages; `edit` changes the text of
    the configuration it resumes with."""
    ms = tmp_path / "x.ms"
    ms.mkdir()
    run = tmp_path / "x.ms.rang-run"
    run.mkdir()
    state = json.loads((RUN_060 / "state.json").read_text(encoding="utf-8"))
    assert all("code" not in e for e in state["stages"].values())
    state["ms"] = str(ms.resolve())
    if made_by:
        config = core_config.validate(
            core_config.load(RUN_060 / "config.yaml"), list(state["stages"])
        )
        for stage, entry in state["stages"].items():
            entry["code"] = dict(CODE, snelkat=made_by)
            entry["config_sha256"] = core_config.stage_hash(config, stage)
    (run / "state.json").write_text(json.dumps(state), encoding="utf-8")
    path = tmp_path / "config.yaml"
    text = (RUN_060 / "config.yaml").read_text(encoding="utf-8")
    path.write_text(edit(text) if edit else text, encoding="utf-8")
    (tmp_path / "strategy.yaml").write_text(GOOD, encoding="utf-8")
    stages = list(state["stages"])
    config = core_config.validate(core_config.load(path), stages)
    info = {"ms": ms, "telescope": "MeerKAT", "antennas": ANTENNAS}
    monkeypatch.setattr(pipe, "inspect_ms", lambda ms: info)
    for name in ("preflight", "stage_version"):
        monkeypatch.setattr(pipe, name, lambda *a: None)
    for name in ("scope_warnings", "image_warnings", "strategy_width_warnings"):
        monkeypatch.setattr(pipe, name, lambda *a: [])
    monkeypatch.setattr(pipe, "_missing_model_files", lambda *a: [])
    monkeypatch.setattr(pipe, "_malloc_limit", lambda *a: 2**33)
    monkeypatch.setattr(pipe, "code_identity", lambda: dict(CODE, snelkat=running))
    ran, lines = [], []
    monkeypatch.setattr(
        pipe,
        "STAGE_FUNCTIONS",
        {s: lambda ctx, s=s: ran.append(s) or {"stage": s} for s in stages},
    )
    pipe.execute(config, path, ms, stages, log=lines.append)
    return ran, lines


def test_a_finished_0_6_0_run_reruns_the_stages_0_7_0_changed(tmp_path, monkeypatch):
    ran, lines = _resume_060(tmp_path, monkeypatch)
    stale = [t.split(": ")[1] for t in lines if ": stale: snelkat 0.7.0 " in t]
    assert stale == CHANGED_070  # each by the table, before anything runs
    assert ran == CHANGED_070
    assert any("flag: done" in t and "skipped" in t for t in lines)


def test_a_finished_0_7_0_calibrate_reruns_in_0_8_0(tmp_path, monkeypatch):
    """Issue #615: the polarisation models' Stokes I changed, so calibrate is
    stale and the stages after it follow; flag is kept. This run's apply
    has a `nearest` gainfield (#671)."""
    ran, lines = _resume_060(tmp_path, monkeypatch, "0.7.0", "0.8.0")
    stale = [t.split(": ")[1] for t in lines if ": stale: snelkat 0.8.0 " in t]
    assert stale == ["calibrate", "apply"]
    assert ran == ["calibrate", "apply", "image", "selfcal"]
    assert any("flag: done" in t and "skipped" in t for t in lines)


def test_a_finished_0_8_0_run_reruns_flag_in_0_9_0(tmp_path, monkeypatch):
    """Issue #715: old flags, and what was made from them, are not used again."""
    ran, lines = _resume_060(tmp_path, monkeypatch, "0.8.0", "0.9.0")
    stale = [t.split(": ")[1] for t in lines if ": stale: snelkat 0.9.0 " in t]
    assert stale[0] == "flag"
    assert ran == ["flag", "calibrate", "apply", "image", "selfcal"]


@pytest.mark.parametrize(
    "stage, on, off",
    [
        (
            "apply",
            {"apply": {"target_flag": {"strategy": "s.yaml"}}},
            {"apply": {"target_flag": {"strategy": None}}},
        ),
        (
            "calibrate",
            {"flag": {"residual": {"mode": "mad"}}},
            {"flag": {"residual": {"mode": "off"}}},
        ),
    ],
)
def test_0_9_0_changed_some_configurations(stage, on, off):
    """A run without a flag stage of its own (#715)."""
    changed = core_config.behaviour_changes_if
    assert changed("0.8.0", "0.9.0", stage, on) == ["0.9.0"]
    assert changed("0.8.0", "0.9.0", stage, off) == []


def test_an_old_stage_left_out_is_refused(harness):
    """Issue #715: calibrate and apply of a finished 0.8.0 run asked for alone
    in 0.9.0 start from the flags of 0.8.0."""
    every, later = ["flag", "calibrate", "apply"], ["calibrate", "apply"]
    harness.code = dict(CODE, snelkat="0.8.0")
    harness(every)
    before = harness.state.read_bytes()
    harness.code = dict(CODE, snelkat="0.9.0")
    with pytest.raises(
        pipe.Refused, match="flag was made by snelkat 0.8.0.*`snel flag"
    ):
        harness(later)
    assert harness.state.read_bytes() == before
    assert harness(later, keep_stale_code=True)[0] == []
    state = json.loads(before)
    del state["stages"]["flag"]["code"]  # made before 0.7.0 recorded it
    harness.state.write_text(json.dumps(state), encoding="utf-8")
    with pytest.raises(pipe.Refused, match="flag was made by snelkat 0.6.0"):
        harness(later)
    harness.state.write_bytes(before)
    assert harness(["flag"])[0] == ["flag"]
    assert harness(later)[0] == later


def _old_run(harness, stages, old="0.8.0", new="0.9.0"):
    harness.code = dict(CODE, snelkat=old)
    harness(stages)
    harness.code = dict(CODE, snelkat=new)


def test_what_a_rerun_makes_stale_is_refused_too(harness):
    """flag is asked for and runs again, so calibrate and apply, which are
    left out, are out of date for image: in one command and in two."""
    _old_run(harness, ["flag", "calibrate", "apply", "image"])
    order = "`snel flag ...`, `snel calibrate ...`, `snel apply ...` in this order"
    with pytest.raises(pipe.Refused, match=re.escape(order)):
        harness(["flag", "image"])
    harness(["flag"])
    with pytest.raises(pipe.Refused, match="First run `snel calibrate .*apply"):
        harness(["image"])
    harness(["calibrate"])
    with pytest.raises(pipe.Refused, match="First run `snel apply ...`, or"):
        harness(["image"])
    harness(["apply"])
    assert harness(["image"])[0] == ["image"]


@pytest.mark.parametrize("stage", ["apply", "calibrate"])
def test_a_change_is_judged_by_the_settings_that_made_the_stage(harness, stage):
    """No flag stage here, so only these settings make the run an old one."""

    def turn(on):
        if stage == "apply":
            value = {"strategy": str(harness.tmp / "s.yaml") if on else None}
            harness.config["apply"]["target_flag"].update(value)
        else:
            harness.config["flag"]["residual"]["mode"] = "mad" if on else "off"

    for was, now in ((True, False), (False, True)):
        turn(was)
        _old_run(harness, ["calibrate", "apply", "image"])
        turn(now)
        if was:
            with pytest.raises(pipe.Refused, match=f"changed the outputs of {stage}"):
                harness(["image"])
        else:  # an edit: a warning, as before
            assert harness(["image"])[0] == []
        shutil.rmtree(harness.state.parent)


def test_a_stale_stage_left_out_is_a_warning(harness):
    """Without a new release: what the user ran again is their own doing."""
    harness(["flag", "calibrate", "apply", "image"])
    harness(["flag"], force=["flag"])
    ran, lines = harness(["image"])
    assert ran == ["image"]
    assert sum("is out of date since flag" in t for t in lines) == 2


@pytest.mark.parametrize("made_by", [None, "0.7.0"])
@pytest.mark.parametrize(
    "stage, old, new",
    [
        ("apply", "calwt: false", "calwt: true"),
        ("calibrate", "refant: ", "refant: m001 # "),
        ("image", "auto_threshold: ", "auto_threshold: 9 # "),
        ("selfcal", "rounds: 2", "rounds: 3"),
    ],
)
def test_an_edited_run_is_refused_also_where_a_release_changed_it(
    tmp_path, monkeypatch, made_by, stage, old, new
):
    """Every kind of stale mark comes after the check for edits."""

    def edit(text):
        head, mark, tail = text.partition(f"\n{stage}:\n")
        assert mark and old in tail, (stage, old)
        return head + mark + tail.replace(old, new, 1)

    with pytest.raises(pipe.Refused, match=f"{stage} finished with a different conf"):
        _resume_060(tmp_path, monkeypatch, made_by, "0.8.0", edit)


def test_a_default_that_a_release_changed_is_no_edit():
    """The hashes that 0.6.0 and 0.5.0 wrote for a configuration still match
    it, but no other one's do."""
    state = json.loads((RUN_060 / "state.json").read_text(encoding="utf-8"))
    raw = core_config.load(RUN_060 / "config.yaml")
    config = core_config.validate(raw, list(state["stages"]))
    matches = core_config.stage_hash_matches
    for stage, entry in state["stages"].items():
        assert matches(config, stage, entry["config_sha256"], "0.6.0"), stage
    old = state["stages"]["selfcal"]["config_sha256"]
    assert not matches(config, "selfcal", old, "0.7.0")  # there `auto` existed
    for section, change in (
        ("selfcal", {"cleanmask_dilate": 3}),
        ("selfcal", {"solver_flags": {**config["selfcal"]["solver_flags"], "sigma": 7}}),
        ("image", {"niter": 7}),
    ):  # fmt: skip
        edited = {**config, section: {**config[section], **change}}
        assert not matches(edited, "selfcal", old, "0.6.0"), change
    # An empty configuration's hashes, written by the 0.5.0 and 0.6.0 code;
    # `on` with calibrate.xf_calwt: true, off by default then.
    empty, errors = core_config.resolve({"version": 1})
    assert not errors
    on = core_config.resolve({"version": 1, "calibrate": {"xf_calwt": True}})[0]
    off = core_config.resolve({"version": 1, "calibrate": {"xf_calwt": False}})[0]
    for release, stage, configuration, digest in OLD_HASHES:
        given = {"empty": empty, "on": on, "off": off}[configuration]
        assert matches(given, stage, digest, release), (release, stage, configuration)
        assert not matches(given, stage, digest, "0.7.0")


def test_0_6_0_stage_hashes_hold_except_for_changed_defaults():
    """A new key at its default must leave the hash, or a finished 0.6.0
    stage is refused instead of kept. selfcal differs: the all-Sd default
    changed (issue #436), and the table reruns it. calibrate, and apply, which
    hashes it, differ too: this run averages in time, where the bandpass default
    changed (issue #94). `stage_hash_matches` takes each as no edit (above)."""
    state = json.loads((RUN_060 / "state.json").read_text(encoding="utf-8"))
    config = core_config.validate(
        core_config.load(RUN_060 / "config.yaml"), list(state["stages"])
    )
    differ = [
        s
        for s, e in state["stages"].items()
        if e["config_sha256"] != core_config.stage_hash(config, s)
    ]
    assert sorted(differ) == ["apply", "calibrate", "selfcal"]


def test_behaviour_changes_table():
    assert core_config.behaviour_changes("0.5.0", "0.6.0", "image") == ["0.6.0"]
    assert core_config.behaviour_changes("0.6.0", "0.5.0", "image") == ["0.6.0"]
    assert core_config.behaviour_changes("0.4.0", "0.6.0", "calibrate") == ["0.5.0"]
    assert core_config.behaviour_changes("0.5.0", "0.6.0", "flag") == []
    for stage in core_config.STAGES:
        changed = core_config.behaviour_changes("0.6.0", "0.7.0", stage)
        assert changed == (["0.7.0"] if stage in CHANGED_070 else [])
        changed = core_config.behaviour_changes("0.7.0", "0.8.0", stage)
        assert changed == (["0.8.0"] if stage == "calibrate" else [])  # #615
    assert core_config.behaviour_changes(None, "0.6.0", "image") == []
    assert core_config.behaviour_changes("0.6.0", "0.6.0", "image") == []


@pytest.mark.parametrize(
    "stage, on",
    [
        ("apply", {"targets": [{"gainfield": ["", " nearest "]}]}),
        ("line", {"cube": {"enable": True}, "imcontsub": {"enable": True}}),
    ],
)
def test_behaviour_changes_of_some_configurations(stage, on):
    """#671 and #646 changed apply only with a `nearest` gainfield and line
    only with imcontsub on a cube."""

    def changed(section, made_by="0.7.0"):
        return core_config.behaviour_changes_if(
            made_by, "0.8.0", stage, {stage: section}
        )

    assert changed(on) == ["0.8.0"] and changed(on, "0.8.0") == []
    if stage == "apply":
        assert changed({"targets": [{"gainfield": ["0"]}]}) == []
    for part in on if stage == "line" else ():
        assert changed({**on, part: {"enable": False}}) == []


@pytest.mark.parametrize(
    "stage, image, selfcal, rerun",
    [
        ("image", {"abs_auto_mask": 0.405}, {}, True),
        ("image", {"auto_mask": 5}, {}, True),
        ("image", {"auto_mask": 5, "auto_threshold": 3}, {}, False),
        # No threshold at all is an absolute one of 0 Jy.
        ("image", {"auto_mask": 5, "threshold": None}, {}, True),
        ("image", {"abs_auto_mask": 0.3, "threshold": None}, {}, True),
        ("image", {"threshold": None}, {}, False),
        ("selfcal", {"auto_mask": 5, "threshold": None}, {}, True),
        ("image", {}, {}, False),
        ("image", {"extra_args": ["-abs-auto-mask", "0.3"]}, {}, True),
        (
            "image",
            {"extra_args": ["-auto-mask", "5", "-auto-threshold", "0"]},
            {},
            False,
        ),
        (
            "image",
            {
                "threshold": None,
                "extra_args": ["-auto-mask", "5", "-abs-threshold", "0.002"],
            },
            {},
            True,
        ),
        ("selfcal", {"auto_mask": 5}, {}, True),
        ("selfcal", {"auto_mask": 5}, {"clean_cutoff": [1]}, False),
        ("selfcal", {"abs_auto_mask": 0.3}, {"cleanmask_method": ["none"]}, False),
        (
            "selfcal",
            {"threshold": None, "extra_args": ["-threshold", "0.002"]},
            {"cleanmask_method": ["none", "wsclean", "none"], "cleanmask_thr": [5]},
            True,
        ),
        # Only the final selfcal image uses an automatic mask.
        (
            "selfcal",
            {},
            {
                "cleanmask_method": ["none", "none", "breizorro"],
                "cleanmask_shallow": [5],
            },
            True,
        ),
        # The cube uses its own mandatory auto_threshold.
        ("line", {"abs_auto_mask": 0.3}, {}, False),
    ],
)
def test_mask_threshold_resume_uses_each_stages_settings(
    harness, stage, image, selfcal, rerun
):
    raw = core_config.load(harness.path)
    # Isolate #675 from the change to the Högbom default.
    raw["image"].update(mgain=0.8, threshold=0.002, auto_threshold=None)
    raw["image"].update(image)
    raw["image"]["extra_args"] = [*image.get("extra_args", []), "-no-fast-subminor"]
    raw["selfcal"] = selfcal
    raw["line"] = {"cube": {"extra_args": ["-threshold", "0.002", "-no-fast-subminor"]}}
    harness.config.update(core_config.validate(raw, [stage]))
    harness.code = dict(CODE, snelkat="0.7.0")
    assert harness([stage])[0] == [stage]
    harness.code = dict(CODE, snelkat="0.8.0")
    assert harness([stage], keep_stale_code=True)[0] == []
    assert harness([stage])[0] == ([stage] if rerun else [])
    assert harness([stage])[0] == []


FAST = ["-fast-subminor"]
NO_FAST = ["-no-fast-subminor"]


@pytest.mark.parametrize(
    "stage, image, cube, rerun",
    [
        ("image", FAST, [], True),
        ("selfcal", FAST, [], True),
        ("line", [], FAST, True),
        ("image", [], [], True),
        ("selfcal", [], [], True),
        ("line", [], [], True),
        ("image", NO_FAST, FAST, False),
        ("line", FAST, NO_FAST, False),
        ("image", [*FAST, "-no-fast-subminor"], [], False),
        ("image", ["-no-fast-subminor", *FAST], [], True),
        ("image", ["-no-multiscale-fast-subminor"], [], True),
        ("image", ["-multiscale"], [], False),
        ("image", ["-stale-rule", "2"], [], False),
        ("image", ["-stop-rule", "certified"], [], False),
        ("image", ["-niter", "0"], [], False),
        ("image", ["-nmiter", "0", "-nmiter", "10"], [], True),
        ("image", ["-mgain-misfit", "0.5"], [], False),
        ("image", ["-mgain-misfit", "0.5", "-minor-to-threshold"], [], True),
        ("flag", FAST, FAST, False),
    ],
)
def test_fast_subminor_images_of_0_7_0_are_made_again(
    harness, stage, image, cube, rerun
):
    """#674 changed explicit fast runs. #541 changes eligible implicit ones."""
    raw = core_config.load(harness.path)
    raw["image"].update(mgain=0.8, extra_args=image)
    raw["line"] = {"cube": {"extra_args": cube}}
    harness.config.update(core_config.validate(raw, [stage]))
    harness.code = dict(CODE, snelkat="0.7.0")
    assert harness([stage])[0] == [stage]
    harness.code = dict(CODE, snelkat="0.8.0")
    assert harness([stage], keep_stale_code=True)[0] == []
    assert harness([stage])[0] == ([stage] if rerun else [])
    assert harness([stage])[0] == []


@pytest.mark.parametrize(
    "image, rerun",
    [
        ({}, False),
        ({"extra_args": ["-minor-to-threshold"]}, True),
        ({"extra_args": ["-mgain", "0.8"]}, True),
        ({"mgain": 0.8, "niter": 0}, False),
        ({"mgain": 0.8, "multiscale": True}, False),
        ({"mgain": 0.8, "fast_subminor": False}, False),
        ({"mgain": 0.8, "fast_subminor": False, "extra_args": FAST}, True),
    ],
)
def test_fast_subminor_resume_follows_the_effective_rule(image, rerun):
    config, errors = core_config.resolve({"version": 1, "image": image})
    assert not errors
    for stage in ("image", "selfcal"):
        changed = core_config.behaviour_changes_if("0.7.0", "0.8.0", stage, config)
        assert changed == (["0.8.0"] if rerun else [])


@pytest.mark.parametrize(
    "image, rerun",
    [
        ({"channels_out": 4}, True),
        ({"extra_args": ["-channels-out", "4"]}, True),
        ({"channels_out": 4, "multiscale_scales": [0, 8]}, True),
        ({"extra_args": ["-doppler-grid", "1.4e9", "1e5", "4"]}, True),
        ({"extra_args": ["-channels-out", "01"]}, False),
        ({"channels_out": 4, "extra_args": ["-niter", "00"]}, False),
        ({"channels_out": 1}, False),
        ({"channels_out": 4, "join_channels": True}, False),
        ({"channels_out": 4, "extra_args": ["-join-channels"]}, False),
        ({"channels_out": 4, "niter": 0}, False),
        ({"channels_out": 4, "multiscale": False}, False),
        (
            {"channels_out": 4, "multiscale": False, "extra_args": ["-multiscale"]},
            True,
        ),
    ],
)
def test_separate_multiscale_channels_of_0_7_0_are_made_again(image, rerun):
    """Each channel takes its scales from its own beam since 0.8.0."""
    config, errors = core_config.resolve(
        {"version": 1, "image": {"multiscale": True, **image}}
    )
    assert not errors
    for stage in ("image", "selfcal"):
        changed = core_config.behaviour_changes_if("0.7.0", "0.8.0", stage, config)
        assert changed == (["0.8.0"] if rerun else [])


@pytest.mark.parametrize(
    "cube, rerun",
    [
        ({}, True),
        ({"batch": 1}, False),
        ({"nchans": 1}, False),
        ({"niter": 0}, False),
        ({"enable": False}, False),
        ({"multiscale": False, "extra_args": ["-no-fast-subminor"]}, False),
    ],
)
def test_multiscale_line_cubes_of_0_7_0_are_made_again(cube, rerun):
    raw = {"version": 1, "line": {"cube": {"multiscale": True, **cube}}}
    config = core_config.validate(raw, ["line"])
    changed = core_config.behaviour_changes_if("0.7.0", "0.8.0", "line", config)
    assert changed == (["0.8.0"] if rerun else [])


@pytest.mark.parametrize(
    "cube, args, rerun",
    [
        ({}, ["-mf-weighting"], True),
        # Also in one batch: an empty channel or a mask split it.
        ({"nchans": 8, "batch": 8}, ["-mf-weighting"], True),
        ({"nchans": 1}, ["-mf-weighting"], False),
        ({"enable": False}, ["-mf-weighting"], False),
        ({}, ["-mf-weighting", "-no-mf-weighting"], False),
        ({}, [], False),
    ],
)
def test_mf_weighted_line_cubes_of_0_7_0_are_made_again(cube, args, rerun):
    """Each batch had its own weight grid (#709)."""
    cube = {**cube, "extra_args": ["-no-fast-subminor", *args]}
    config, errors = core_config.resolve({"version": 1, "line": {"cube": cube}})
    assert not errors
    changed = core_config.behaviour_changes_if("0.7.0", "0.8.0", "line", config)
    assert changed == (["0.8.0"] if rerun else [])


def test_line_resume_combines_the_cube_and_imcontsub_rules():
    config = core_config.validate({"version": 1}, ["line"])
    line = config["line"]

    def changed():
        return core_config.behaviour_changes_if("0.7.0", "0.8.0", "line", config)

    cube = line["cube"]
    cube["extra_args"] = ["-abs-threshold", "0.002", "-no-fast-subminor"]
    assert changed() == []
    # Exercise both predicates if the cube ever allows no auto-threshold.
    cube["auto_threshold"] = None
    assert changed() == ["0.8.0"]
    line["imcontsub"]["enable"] = True
    assert changed() == ["0.8.0"]
    cube["enable"] = False
    assert changed() == []


@pytest.mark.parametrize("edit", ["configuration", "input"])
def test_mask_threshold_upgrade_still_requires_force_for_edits(harness, edit):
    mask = harness.tmp / "m.fits"
    mask.write_bytes(b"mask")
    img = harness.config["image"]
    img.update(
        mgain=0.8,
        threshold=0.002,
        auto_threshold=None,
        auto_mask=5,
        fits_mask=mask.name,
    )
    harness.code = dict(CODE, snelkat="0.7.0")
    harness(["image"])
    before = harness.state.read_bytes()
    harness.code = dict(CODE, snelkat="0.8.0")
    if edit == "configuration":
        img["threshold"] = 0.001
        reason = "different configuration"
    else:
        mask.write_bytes(b"edited")
        reason = "other contents of image.fits_mask"
    with pytest.raises(pipe.Refused, match=reason + ".*--force image"):
        harness(["image"])
    assert harness.state.read_bytes() == before
    assert harness(["image"], force=["image"])[0] == ["image"]


@pytest.mark.parametrize("edit", [None, "configuration", "input"])
def test_a_changed_stage_is_refused_before_a_release_makes_it_stale(
    harness, monkeypatch, edit
):
    """An upgrade must not rerun a stage whose settings or files changed too:
    that takes --force, as without the upgrade."""
    monkeypatch.setitem(
        core_config.BEHAVIOUR_CHANGES_IF, "0.8.0", {"flag": lambda config: True}
    )
    harness.code = dict(CODE, snelkat="0.7.0")
    harness()
    harness.code = dict(CODE, snelkat="0.8.0")
    if edit == "input":
        (harness.tmp / "s.yaml").write_text(GOOD + "\n# edited\n", encoding="utf-8")
    elif edit == "configuration":
        state = json.loads(harness.state.read_text(encoding="utf-8"))
        state["stages"]["flag"]["config_sha256"] = "0" * 64
        harness.state.write_text(json.dumps(state), encoding="utf-8")
    if edit:
        with pytest.raises(pipe.Refused, match="flag finished with (a diff|other)"):
            harness()
        return
    assert harness(keep_stale_code=True)[0] == []
    ran, lines = harness()
    assert ran == ["flag", "image"]
    assert any("flag: stale: snelkat 0.8.0 changed its outputs" in t for t in lines)


def test_an_edited_fast_subminor_stage_still_needs_force(harness):
    harness.config["image"].update(mgain=0.8, extra_args=FAST)
    harness.code = dict(CODE, snelkat="0.7.0")
    harness(["image"])
    harness.code = dict(CODE, snelkat="0.8.0")
    harness.config["image"]["mgain"] = 0.7
    with pytest.raises(pipe.Refused, match="different configuration.*--force image"):
        harness(["image"])
    assert harness(["image"], force=["image"])[0] == ["image"]


@pytest.mark.parametrize("version", ["0.7.0", "0.8.0"])
@pytest.mark.parametrize(
    "first, then, edited",
    [
        (None, False, True),  # divided, then the opt-out
        (False, None, True),
        (True, False, True),
        (None, True, False),  # the same solve, written out
        (None, None, False),
        (False, False, False),
    ],
)
def test_an_averaged_bandpass_opt_out_is_an_edit(harness, version, first, then, edited):
    """Issue #94: within one version, resuming with the other average is refused."""
    cal = harness.config["calibrate"]
    cal.update(average_time=True, bandpass_model_divided=first)
    harness.code = dict(CODE, snelkat=version)
    assert harness(["calibrate"])[0] == ["calibrate"]
    cal["bandpass_model_divided"] = then
    if edited:
        with pytest.raises(pipe.Refused, match="different configuration.*--force cal"):
            harness(["calibrate"])
        assert harness(["calibrate"], force=["calibrate"])[0] == ["calibrate"]
    assert harness(["calibrate"])[0] == []


@pytest.mark.parametrize("key, edited", [(None, False), (False, False), (True, True)])
def test_an_averaged_bandpass_from_before_the_default(harness, key, edited):
    """Issue #94: a 0.7.0 stage left `false`, its default, out of the hash. It is no
    edit to keep the default or to write `false` out; both run again in 0.8.0."""
    cal = harness.config["calibrate"]
    cal.update(average_time=True, bandpass_model_divided=None)
    part = core_config._hashed_part(harness.config, "calibrate")
    assert part["calibrate"].pop("bandpass_model_divided") is True
    harness.code = dict(CODE, snelkat="0.7.0")
    harness(["calibrate"])
    state = json.loads(harness.state.read_text(encoding="utf-8"))
    state["stages"]["calibrate"]["config_sha256"] = core_config._digest(part)
    harness.state.write_text(json.dumps(state), encoding="utf-8")
    harness.code = dict(CODE, snelkat="0.8.0")
    cal["bandpass_model_divided"] = key
    if edited:
        with pytest.raises(pipe.Refused, match="different configuration"):
            harness(["calibrate"])
        return
    ran, lines = harness(["calibrate"])
    assert ran == ["calibrate"] and any(": stale: snelkat 0.8.0" in t for t in lines)


def test_the_stage_hash_does_not_include_file_contents(harness):
    """Configurations keep their stage hashes: the contents are compared
    separately (state `inputs`), not hashed into `config_sha256`."""
    config = core_config.validate(core_config.load(harness.path), ["flag"])
    before = core_config.stage_hash(config, "flag")
    (harness.tmp / "s.yaml").write_text(GOOD + "\n# edited\n", encoding="utf-8")
    assert core_config.stage_hash(config, "flag") == before


def test_stage_inputs_name_the_masks_and_the_sky_model(tmp_path):
    for name in ("m.fits", "sky.lsm"):
        (tmp_path / name).write_bytes(name.encode())
    path = _config(
        tmp_path,
        "image: {size: [64, 64], scale: 1asec, fits_mask: m.fits}\n"
        "calibrate: {model: {source: lsm, lsm: sky.lsm}}\n",
    )
    config, errors = core_config.resolve(core_config.load(path))
    assert errors == []
    assert set(pipe.stage_inputs(config, path, "image")) == {"image.fits_mask"}
    assert set(pipe.stage_inputs(config, path, "selfcal")) == {"image.fits_mask"}
    assert set(pipe.stage_inputs(config, path, "calibrate")) == {"calibrate.model.lsm"}
    assert pipe.stage_inputs(config, path, "apply") == {}


def test_snel_profile_off_writes_nothing(harness, monkeypatch):
    # Issue #443: unset, the run directory and state.json are as before.
    monkeypatch.delenv("SNEL_PROFILE", raising=False)
    harness()
    state = json.loads(harness.state.read_text(encoding="utf-8"))
    assert not (harness.tmp / "run" / "profile").exists()
    assert all("profile" not in e for e in state["stages"].values())


def test_snel_profile_writes_a_file_per_stage(harness, monkeypatch):
    monkeypatch.setenv("SNEL_PROFILE", "1")
    assert harness()[0] == ["flag", "image"]
    state = json.loads(harness.state.read_text(encoding="utf-8"))
    for stage in ("flag", "image"):
        assert state["stages"][stage]["profile"] == f"profile/{stage}.json"
        record = json.loads(
            (harness.tmp / "run" / "profile" / f"{stage}.json").read_text(
                encoding="utf-8"
            )
        )
        assert record["stage"] == stage and record["outcome"] == "done"
        assert record["wall_seconds"] >= 0
        assert set(record["cpu"]) == {"self", "children"}
        assert record["memory"]["peak_rss_bytes"] > 0


def test_snel_profile_spy_without_py_spy_says_so(harness, monkeypatch):
    monkeypatch.setenv("SNEL_PROFILE", "spy")
    monkeypatch.setattr("shutil.which", lambda name: None)
    harness(stages=("flag",))
    record = json.loads(
        (harness.tmp / "run" / "profile" / "flag.json").read_text(encoding="utf-8")
    )
    assert record["spy"]["speedscope"] is None
    assert "not on the PATH" in record["spy"]["note"]


def test_snel_profile_refuses_an_unknown_value(harness, monkeypatch):
    monkeypatch.setenv("SNEL_PROFILE", "yes")
    with pytest.raises(pipe.Refused, match="SNEL_PROFILE"):
        harness()


def test_the_pipeline_imports_without_resource():
    # X1 (python/snel/rusage.py): Windows has no `resource` module; nothing
    # the commands import may need it at load (issue #443's first hand-back).
    import subprocess
    import sys

    code = (
        "import sys; sys.modules['resource'] = None; "
        "import snel.core_pipeline, snel.core_stage_profile"
    )
    subprocess.run([sys.executable, "-c", code], check=True)


def test_snel_profile_on_windows_has_no_posix_fields(harness, monkeypatch):
    from snel import core_stage_profile, rusage

    monkeypatch.setenv("SNEL_PROFILE", "1")
    monkeypatch.setitem(__import__("sys").modules, "resource", None)
    monkeypatch.setattr(core_stage_profile.sys, "platform", "win32")
    monkeypatch.setattr(rusage, "peak_rss_bytes", lambda: 123)
    harness(stages=("flag",))
    record = json.loads(
        (harness.tmp / "run" / "profile" / "flag.json").read_text(encoding="utf-8")
    )
    assert record["memory"]["peak_rss_bytes"] == 123
    assert record["memory"]["major_faults"] is None
    assert record["cpu"]["self"]["user_seconds"] >= 0
