"""Issue #707: every setting that a stage reads is recorded with the finished
stage, so that an edit of it is seen on resume.

`reads` follows the configuration from each stage's function through the
functions it is passed to, and lists the sections and keys they take from it.
A read outside the stage's own sections has to be in
`core_config.other_settings` or in `NO_EFFECT` below, with the reason. A
setting of the stage's own sections has to change its hash."""

import ast
import copy
import json
import os
import time
from collections import defaultdict
from pathlib import Path

import pytest
import snel
from snel import core_config
from snel import core_pipeline as pipe
from test_run_hygiene import harness  # noqa: F401 - a fixture

# Reads of another stage's section that need no record: {(stage or "*", key):
# (the function that may read it or "*", why)}. A key covers the keys below it.
NO_EFFECT = {
    ("*", "flag.residual.mode"): (
        "core_chunks.auto_processes",
        "sets the number of processes, which results do not depend on",
    ),
    ("calibrate", "flag.residual"): ("*", "in calibrate's hash (_hashed_part)"),
    ("calibrate", "flag.strategy"): (
        "*",
        (
            "its file is among the inputs of an A term without a strategy "
            "(stage_inputs), compared by contents"
        ),
    ),
}

# What `other_settings` can give per stage; the tests below check each.
OTHER = {
    "calibrate": {
        "flag.static_masks",
        "apply.targets",
        "apply.parang",
        "apply.parang_flags",
    },
    "selfcal": {
        "apply.column",
        "calibrate.refant",
        "calibrate.refant_maxdist",
        "calibrate.refant_minbase",
    },
}

# -- what the stages read ----------------------------------------------------------

PACKAGE = Path(snel.__file__).parent
STAGE_ENTRIES = {
    "flag": ("stage_flag", "stage_flag_store"),
    "calibrate": ("stage_calibrate", "stage_calibrate_store"),
    "apply": ("stage_apply", "stage_apply_store"),
    "image": ("stage_image",),
    "selfcal": ("stage_selfcal",),
    "line": ("_stage_line",),
}


class Module:
    """The functions and the package's own names of one module."""

    def __init__(self, tree):
        self.functions = {}
        for node in tree.body:
            if isinstance(node, ast.FunctionDef):
                self.functions[node.name] = node
            elif isinstance(node, ast.ClassDef):
                for item in node.body:
                    if isinstance(item, ast.FunctionDef):
                        self.functions[f"{node.name}.{item.name}"] = item
        self.names = {
            alias.asname or alias.name: (node.module, alias.name)
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom) and node.level == 1
            for alias in node.names
        }


@pytest.fixture(scope="module")
def modules():
    return {
        p.stem: Module(ast.parse(p.read_text(encoding="utf-8")))
        for p in PACKAGE.glob("*.py")
    }


def _find(modules, module, node):
    """(module, function) that the expression `node` names, or None."""
    here = modules[module]
    if isinstance(node, ast.Name):
        if node.id in here.functions:
            return module, node.id
        if f"{node.id}.__init__" in here.functions:
            return module, f"{node.id}.__init__"
        where, name = here.names.get(node.id, (None, None))
        if where in modules:
            for target in (name, f"{name}.__init__"):
                if target in modules[where].functions:
                    return where, target
    elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
        where, name = here.names.get(node.value.id, (0, None))
        if where is None and name in modules:
            for target in (node.attr, f"{node.attr}.__init__"):
                if target in modules[name].functions:
                    return name, target
    return None


def _literal(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return "?"  # a key known only when it runs


COPIES = ("dict", "copy", "deepcopy", "resolve_config")


def _called(node):
    """The last name of the function or method that `node` calls."""
    return getattr(node.func, "attr", getattr(node.func, "id", None))


class Reads(ast.NodeVisitor):
    """The configuration keys one function reads (`found`, as tuples) and the
    calls that pass the configuration, or a part of it, on (`calls`)."""

    def __init__(self, function, known):
        self.paths = defaultdict(set, {k: set(v) for k, v in known.items()})
        self.found, self.calls = set(), []
        self.parents = {
            child: node
            for node in ast.walk(function)
            for child in ast.iter_child_nodes(node)
        }
        for _ in range(4):  # names given names given parts
            for node in ast.walk(function):
                self.assign(node)
        for node in ast.walk(function):
            if not self.goes_on(node):
                self.found |= {path for path in self.parts(node) if path}
            if isinstance(node, ast.Call):
                self.calls.append(node)

    def parts(self, node):
        """The parts of the configuration that `node` can be, each as its keys;
        () is the whole. A name given twice can be either."""
        if isinstance(node, ast.Name):
            return self.paths.get(node.id, set())
        if isinstance(node, ast.Attribute) and node.attr == "config":
            return {()}
        same = self.same(node)
        if same:
            return set().union(*(self.parts(n) for n in same))
        if isinstance(node, ast.Subscript):
            base, key = node.value, _literal(node.slice)
        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "get"
            and node.args
        ):
            base, key = node.func.value, _literal(node.args[0])
        else:
            return set()
        above = self.parts(base)
        if not above and key == "config":  # ctx["config"]
            return {()}
        return {(*path, key) for path in above if len(path) < 8}

    def same(self, node):
        """The expressions whose parts `node` has: a choice or a copy."""
        if isinstance(node, ast.BoolOp):  # config.get("flag") or {}
            return node.values
        if isinstance(node, ast.IfExp):
            return [node.body, node.orelse]
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
            return [node.left, node.right]
        if isinstance(node, ast.Dict):  # {**config}
            return [v for k, v in zip(node.keys, node.values) if k is None]
        if isinstance(node, ast.NamedExpr):
            return [node.value]
        if isinstance(node, ast.Call):
            if _called(node) in COPIES and node.args:  # copy.copy(x), dict(x)
                return node.args[:1]
            if _called(node) == "copy" and isinstance(node.func, ast.Attribute):
                return [node.func.value]  # x.copy()
        return []

    def assign(self, node):
        pairs = []
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Tuple) and isinstance(node.value, ast.Tuple):
                    pairs += zip(target.elts, node.value.elts)
                elif isinstance(target, ast.Tuple):  # config, x = resolve_config(...)
                    pairs.append((target.elts[0], node.value))
                else:
                    pairs.append((target, node.value))
        elif isinstance(node, ast.NamedExpr):
            pairs.append((node.target, node.value))
        for target, value in pairs:
            if isinstance(target, ast.Name) and (parts := self.parts(value)):
                self.paths[target.id] |= parts

    def goes_on(self, node):
        """Whether a longer path, or a name followed by itself, holds `node`."""
        parent = self.parents.get(node)
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            return True
        if isinstance(parent, ast.Attribute):  # x.get("key")
            parent = self.parents.get(parent)
            if isinstance(parent, ast.Call) and self.same(parent):  # x.copy()
                return self.goes_on(parent)
            return isinstance(parent, ast.Call) and bool(self.parts(parent))
        if isinstance(parent, ast.Subscript) and parent.value is node:
            return True
        if any(n is node for n in self.same(parent)):
            return self.goes_on(parent)
        return isinstance(parent, ast.Assign) and any(
            isinstance(t, ast.Name) for t in parent.targets
        )


def reads(modules, stage):
    """{(section, key, ...): {functions}} that `stage` reads."""
    # (module, function) -> {parameter: the parts it is given}
    known = defaultdict(lambda: defaultdict(set))
    out, seen = defaultdict(set), {}
    todo = [("core_pipeline", name) for name in STAGE_ENTRIES[stage]]
    while todo:
        place = todo.pop()
        if seen.get(place) == known[place]:
            continue
        seen[place] = copy.deepcopy(known[place])
        module, name = place
        function = modules[module].functions[name]
        found = Reads(function, known[place])
        if module != "core_config" or known[place]:
            for path in found.found:
                out[path].add(f"{module}.{name}")
        for node in ast.walk(function):  # also one passed on by name
            if isinstance(node, (ast.Name, ast.Attribute)):
                target = _find(modules, module, node)
                if target and target != place:
                    todo.append(target)
        for call in found.calls:
            target = _find(modules, module, call.func)
            if target is None:
                continue
            args = modules[target[0]].functions[target[1]].args
            names = [a.arg for a in args.posonlyargs + args.args]
            if target[1].endswith(".__init__"):
                names = names[1:]
            passed = list(zip(names, call.args)) + [
                (k.arg, k.value) for k in call.keywords if k.arg
            ]
            for parameter, value in passed:
                if parts := found.parts(value) - known[target][parameter]:
                    known[target][parameter] |= parts
                    todo.append(target)
    return out


def test_every_setting_a_stage_reads_is_recorded_with_it(modules):
    missing = []
    for stage in core_config.STAGES:
        found = reads(modules, stage)
        own = core_config.STAGE_SECTIONS[stage]
        assert any(path[0] == stage for path in found), stage  # it was followed
        listed = [(key, "*") for key in OTHER.get(stage, set())] + [
            (key, who)
            for (where, key), (who, _) in NO_EFFECT.items()
            if where in ("*", stage)
        ]
        for path, functions in sorted(found.items()):
            name = ".".join(path)
            if path[0] in own:
                continue
            functions = {
                function
                for function in functions
                if not any(
                    who in ("*", function)
                    and (name == key or name.startswith(key + "."))
                    for key, who in listed
                )
            }
            if functions:
                missing.append(
                    f"{stage} reads {name} in {', '.join(sorted(functions))}"
                )
    assert not missing, (
        "add these to core_config.other_settings, or to NO_EFFECT here with the "
        "reason:\n" + "\n".join(missing)
    )


@pytest.mark.parametrize(
    "module, function, line, name",
    [
        ("core_pipeline", "stage_image", 'ctx["config"]["flag"]["column"]', "flag.column"),
        ("core_pipeline", "selfcal_refant", 'config["apply"]["parang"]', "apply.parang"),
        ("core_chunks", "budget", 'config.get("run").get("stages")', "run.stages"),
        ("core_pipeline", "stage_apply", 'cfg = config["image"]; cfg["size"]', "image.size"),
        ("line_stage", "stage_line", 'ctx["config"]["selfcal"]["terms"]', "selfcal.terms"),
        ("cal_refant", "_choose", 'cal["polcal"]["frame"]', "calibrate.polcal.frame"),
        ("core_pipeline", "stage_image", 'c = ctx["config"].copy(); c["flag"]["column"]', "flag.column"),
        ("core_pipeline", "stage_image", 'dict(ctx["config"])["flag"]["column"]', "flag.column"),
        ("core_pipeline", "stage_image", 'c = {**ctx.get("config"), "run": 1}; c["flag"]["column"]', "flag.column"),
        ("core_pipeline", "stage_image", '(ctx["config"] | {})["flag"]["column"]', "flag.column"),
        ("core_pipeline", "stage_image", 'c = {} if info else ctx["config"]; c["flag"]["column"]', "flag.column"),
        ("core_pipeline", "stage_image", 'c = copy.copy(ctx["config"]["flag"]); c.get("column")', "flag.column"),
        ("core_pipeline", "stage_image", 'ctx["config"]["flag"]["residual"]["mode"]', "flag.residual.mode"),
    ],
)  # fmt: skip
def test_a_new_read_of_another_section_is_found(modules, module, function, line, name):
    old = modules[module]
    changed = copy.copy(old)
    node = copy.deepcopy(old.functions[function])
    node.body = ast.parse(line).body + node.body
    changed.functions = {**old.functions, function: node}
    with pytest.raises(AssertionError, match=name.replace(".", r"\.")):
        test_every_setting_a_stage_reads_is_recorded_with_it(
            {**modules, module: changed}
        )


# -- the settings of the stage's own sections ----------------------------------------

# Settings that leave the hash of their own section: {(stage or "*", key): why}.
NOT_IN_HASH = {
    **{
        ("*", f"{section}.{key}"): "a resource: results do not depend on it"
        for section, keys in core_config.RESOURCE_KEYS.items()
        for key in keys
    },
    ("flag", "flag.residual"): "acts in calibrate, whose hash has it (#51)",
    **{
        ("*", f"{stage}.learned.{key}"): "read only with a learned mode, whose "
        "hash holds it (learned.hash_part)"
        for stage in core_config.STAGES
        for key in ("weights", "force")
    },
}


def _leaves(schema, path):
    for key, value in schema.items():
        if isinstance(value, dict):
            yield from _leaves(value, (*path, key))
        else:
            yield (*path, key)


def _set(config, path, value):
    out = copy.deepcopy(config)
    part = out
    for key in path[:-1]:
        part = part[key]
    part[path[-1]] = value
    return out


def _resolved(raw=None):
    config, errors = core_config.resolve(
        {"schema": core_config.SCHEMA_NAME, "version": core_config.VERSION}
        | (raw or {})
    )
    assert not errors
    return config


@pytest.mark.parametrize("stage", core_config.STAGES)
def test_every_setting_of_its_own_sections_changes_the_hash(stage):
    config = _resolved()
    before = core_config.stage_hash(config, stage)
    listed = {key for where, key in NOT_IN_HASH if where in ("*", stage)}
    kept = []
    for section in core_config.STAGE_SECTIONS[stage]:
        for path in _leaves(core_config.SCHEMA[section], (section,)):
            name = ".".join(path)
            if any(name == key or name.startswith(key + ".") for key in listed):
                continue
            value = [{"type": "other"}] if path[-1] == "terms" else "other"
            if core_config.stage_hash(_set(config, path, value), stage) == before:
                kept.append(name)
    assert not kept, f"{stage}: not in the hash, and no reason given: {kept}"


# -- resuming ------------------------------------------------------------------------

A_TERM = {"type": "A", "strategy": None}


def _configure(harness, stage):  # noqa: F811
    """`harness` with a configuration under which `stage` reads all of
    OTHER[stage]."""
    config = harness.config
    if stage == "calibrate":
        config["calibrate"]["primary"]["terms"] = [dict(A_TERM)]
        config["flag"]["residual"]["mode"] = "calibrators"
        config["apply"]["parang"] = True
    else:
        config["calibrate"]["refant"] = ["auto"]
    return config


EDITS = [
    ("calibrate", "flag.static_masks", "none"),
    ("calibrate", "apply.targets", [{"field": ["1"], "tables": ["G0"]}]),
    ("calibrate", "apply.parang", False),
    ("calibrate", "apply.parang_flags", "other"),
    ("selfcal", "apply.column", "CORRECTED_2"),
    ("selfcal", "calibrate.refant", ["m001"]),
    ("selfcal", "calibrate.refant_maxdist", 5.0),
    ("selfcal", "calibrate.refant_minbase", 5.0),
]


def test_the_edits_below_cover_every_other_setting(harness):  # noqa: F811
    for stage in core_config.STAGES:
        listed = {key for where, key, _ in EDITS if where == stage}
        assert listed == OTHER.get(stage, set())
        if listed:
            config = _configure(harness, stage)
            assert set(core_config.other_settings(config, stage)) == listed
        else:
            assert core_config.other_settings(harness.config, stage) == {}


def _entry(harness, stage):  # noqa: F811
    return json.loads(harness.state.read_text(encoding="utf-8"))["stages"][stage]


def _edit(config, key, value):
    section, name = key.split(".")
    config[section][name] = value


def _as_070(harness, stage):  # noqa: F811
    """The run directory as 0.7.0 left it."""
    state = json.loads(harness.state.read_text(encoding="utf-8"))
    for key in ("other_settings", "config", "calibrators"):
        del state["stages"][stage][key]
    harness.state.write_text(json.dumps(state), encoding="utf-8")


def _may_be_old(lines, stage, key):
    return any(
        f"{stage} may have been made with another value of {key}," in line
        and f"--force {stage}" in line
        for line in lines
    )


@pytest.mark.parametrize("stage, key, value", EDITS)
def test_an_edit_refuses_until_forced(harness, stage, key, value):  # noqa: F811
    config = _configure(harness, stage)
    assert harness([stage])[0] == [stage]
    assert harness([stage])[0] == []
    _edit(config, key, value)
    with pytest.raises(pipe.Refused) as err:
        harness([stage])
    assert f"{stage} finished with another value of {key}," in str(err.value)
    assert f"--force {stage}" in str(err.value)
    assert harness([stage], force=(stage,))[0] == [stage]
    assert harness([stage])[0] == []


def test_the_strategy_an_a_term_inherits_is_compared_by_contents(
    harness,  # noqa: F811
):
    config = _configure(harness, "calibrate")
    harness(["calibrate"])
    text = (harness.tmp / "s.yaml").read_text(encoding="utf-8")
    (harness.tmp / "same.yaml").write_text(text, encoding="utf-8")
    config["flag"]["strategy"] = "same.yaml"
    assert harness(["calibrate"])[0] == []
    (harness.tmp / "new.yaml").write_text(text + "\n# new\n", encoding="utf-8")
    config["flag"]["strategy"] = "new.yaml"
    with pytest.raises(pipe.Refused, match=r"contents of calibrate.primary.terms\[0\]"):
        harness(["calibrate"])


def test_a_setting_the_stage_does_not_read_is_no_edit(harness):  # noqa: F811
    config = harness.config
    config["selfcal"]["refant"] = ["m000"]
    harness(["calibrate", "selfcal"])
    config["flag"]["static_masks"] = "none"  # no A term
    config["apply"]["parang"] = True  # no residual flag pass
    config["apply"]["targets"] = [{"field": ["1"], "tables": ["G0"]}]
    assert harness(["calibrate"])[0] == []
    config["calibrate"]["refant_maxdist"] = 5.0  # selfcal.refant is a name
    config["calibrate"]["refant"] = ["m001"]
    assert harness(["selfcal"])[0] == []


@pytest.mark.parametrize("stage, key, value", EDITS)
def test_a_stage_of_070_is_kept_and_an_edit_is_a_warning(
    harness, stage, key, value  # noqa: F811
):  # fmt: skip
    """No file proves what 0.7.0 made the stage with, so nothing is refused;
    the warning stays until the stage runs again or the edit is undone."""
    config = _configure(harness, stage)
    harness([stage])
    _as_070(harness, stage)
    old = core_config.other_settings(config, stage)
    ran, lines = harness([stage])
    assert ran == [] and not any("may have been" in line for line in lines)
    assert _entry(harness, stage)["earlier_settings"].items() >= old.items()
    assert "other_settings" not in _entry(harness, stage)
    before = config[key.split(".")[0]][key.split(".")[1]]
    _edit(config, key, value)
    for _ in range(2):
        ran, lines = harness([stage])
        assert ran == [] and _may_be_old(lines, stage, key)
    _edit(config, key, before)
    ran, lines = harness([stage])
    assert ran == [] and not any("may have been" in line for line in lines)
    _edit(config, key, value)
    assert harness([stage], force=(stage,))[0] == [stage]
    assert "earlier_settings" not in _entry(harness, stage)
    ran, lines = harness([stage])
    assert ran == [] and not any("may have been" in line for line in lines)


@pytest.mark.parametrize("stage, key, value", EDITS)
def test_a_run_without_the_stage_keeps_the_settings_of_070(
    harness, stage, key, value  # noqa: F811
):  # fmt: skip
    """That run writes its configuration over the one they come from (Codex on
    #707: calibrate twice under 0.7.0, an edit, then apply alone)."""
    config = _configure(harness, stage)
    harness([stage])
    _as_070(harness, stage)
    before = config[key.split(".")[0]][key.split(".")[1]]
    _edit(config, key, value)
    other = "apply" if stage == "calibrate" else "line"
    assert harness([other])[0] == [other]
    ran, lines = harness([stage])
    assert ran == [] and _may_be_old(lines, stage, key)
    _edit(config, key, before)
    ran, lines = harness([stage])
    assert ran == [] and not any("may have been" in line for line in lines)


def test_settings_that_a_run_does_not_need_are_kept_too(harness):  # noqa: F811
    """The run that writes over them has no A term."""
    config = _configure(harness, "calibrate")
    config["flag"]["residual"]["mode"] = "off"
    harness(["calibrate"])
    _as_070(harness, "calibrate")
    config["calibrate"]["primary"]["terms"] = []
    config["flag"]["static_masks"] = "none"
    assert harness(["image"])[0] == ["image"]
    config["calibrate"]["primary"]["terms"] = [dict(A_TERM)]
    ran, lines = harness(["calibrate"])
    assert ran == [] and _may_be_old(lines, "calibrate", "flag.static_masks")


def _unread(config, stage):
    """`config` changed so that `stage` reads none of OTHER[stage] but
    `apply.column`; a function that changes it back."""
    before = copy.deepcopy((config["calibrate"], config["flag"], config["selfcal"]))
    if stage == "calibrate":
        config["calibrate"]["primary"]["terms"] = []
        config["flag"]["residual"]["mode"] = "off"
    else:
        config["selfcal"]["refant"] = ["m000"]

    def restore():
        config["calibrate"]["primary"] = before[0]["primary"]
        config["flag"]["residual"] = before[1]["residual"]
        config["selfcal"]["refant"] = before[2]["refant"]

    return restore


@pytest.mark.parametrize("stage, key, value", EDITS)
def test_a_run_whose_configuration_does_not_read_a_setting_keeps_it(
    harness, stage, key, value  # noqa: F811
):  # fmt: skip
    """0.7.0's last run left the stage out and its configuration does not read
    the setting, whose value is kept all the same (Codex on #707: an image run
    without the A term, or with selfcal.refant)."""
    config = _configure(harness, stage)
    other = "image" if stage == "calibrate" else "line"
    harness([stage])
    restore = _unread(config, stage)
    harness([other])
    _as_070(harness, stage)
    assert harness([other])[0] == []  # the first run after the upgrade
    restore()
    before = config[key.split(".")[0]][key.split(".")[1]]
    _edit(config, key, value)
    for _ in range(2):
        ran, lines = harness([stage])
        assert ran == [] and _may_be_old(lines, stage, key)
    _edit(config, key, before)
    ran, lines = harness([stage])
    assert ran == [] and not any("may have been" in line for line in lines)


def test_every_candidate_setting_is_listed():
    assert {k: set(v) for k, v in core_config.OTHER_SETTINGS.items()} == OTHER


@pytest.mark.parametrize("seconds", [-1000, 0, 1000])
def test_a_file_time_is_no_evidence(harness, seconds):  # noqa: F811
    """An image run of 0.7.0 with an edited configuration, in the same second
    or restored with an older time: the settings that made selfcal are not
    refused."""
    _configure(harness, "selfcal")
    harness(["selfcal"])
    _as_070(harness, "selfcal")
    path = harness.state.with_name("config.resolved.json")
    later = json.loads(path.read_text(encoding="utf-8"))
    later["calibrate"]["refant"] = ["m001"]
    path.write_text(json.dumps(later), encoding="utf-8")
    when = time.time() + seconds
    os.utime(path, (when, when))
    ran, lines = harness(["selfcal"])
    assert ran == [] and _may_be_old(lines, "selfcal", "calibrate.refant")


@pytest.mark.parametrize("text", [None, "{", "[]", "{}"])
def test_a_stage_of_070_without_its_configuration_is_kept(
    harness, text  # noqa: F811
):  # fmt: skip
    config = _configure(harness, "selfcal")
    harness(["selfcal"])
    _as_070(harness, "selfcal")
    path = harness.state.with_name("config.resolved.json")
    path.unlink()
    if text is not None:
        path.write_text(text, encoding="utf-8")
    config["calibrate"]["refant"] = ["m001"]
    assert harness(["selfcal"])[0] == []
    entry = _entry(harness, "selfcal")
    assert entry["earlier_settings"]["calibrate.refant"] == ["m001"]
