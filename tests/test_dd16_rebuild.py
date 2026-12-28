# SPDX-License-Identifier: MIT
"""tools/oracles/dd16/rebuild.py: every old root is moved, the inputs taken from
the repository are the recorded ones, and the check reads as frozen."""

import copy
import importlib.util
import json
from pathlib import Path
from types import ModuleType

import pytest

REPO = Path(__file__).resolve().parents[1]
RESULTS = REPO / "research" / "results"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


rebuild = _load("dd16_rebuild", REPO / "tools" / "oracles" / "dd16" / "rebuild.py")


def _old_paths(module, seen):
    if id(module) in seen:
        return
    seen.add(id(module))
    for name, value in vars(module).items():
        if isinstance(value, ModuleType) and "oracles" in str(
            getattr(value, "__file__", "")
        ):
            yield from _old_paths(value, seen)
        for item in value.values() if isinstance(value, dict) else [value]:
            if isinstance(item, Path) and item.as_posix().startswith(rebuild.OLD):
                yield f"{module.__name__}.{name}"


def test_no_old_root_is_left(tmp_path):
    dd16 = rebuild.load(tmp_path)
    assert not list(_old_paths(dd16, set()))
    assert dd16.REAL == tmp_path / "dd7-20261125" / "real"
    assert dd16.RQ6 == tmp_path / "dd11-20261126" / "loop" / "R-Q6"
    assert dd16.dd11.START["real"] == tmp_path / "dd7-20261125" / "models" / "RM.npy"
    assert dd16.dd14.CATSEL.exists()  # the repository's own files stay


def test_the_inputs_kept_in_the_repository():
    listed = json.loads((RESULTS / "gemclean-heldout.json").read_text())["pilot"]
    pairs = {(p, q) for p, q, _ in listed["extra_flag_baselines"]}
    held = json.loads((RESULTS / "dd16-real" / "heldout.json").read_text())["pairs"]
    assert len(pairs) == 145
    assert not pairs & {tuple(p) for p in held}  # H is drawn from the others


@pytest.fixture
def kept():
    text = (RESULTS / "dd16-real" / "score-M12.json").read_text()
    return json.loads(text)["arms"]


def test_the_check(kept):
    good = rebuild.compare(copy.deepcopy(kept["R"]), kept["R"])
    assert len(good) == 6 + 2 * 12 and all(row[-1] for row in good)

    def failing(change):
        new = copy.deepcopy(kept["R"])
        change(new)
        return [row[0] for row in rebuild.compare(new, kept["R"]) if not row[-1]]

    def rms(new):
        new["rms"][1] *= 1.002

    def faint(new):
        new["flux"]["per_aperture"]["d3"][1]["restored"] += 2e-4

    def lost(new):
        new["heldout"] = float("nan")

    assert failing(rms) == ["off-axis rms d2"]
    assert failing(faint) == ["restored d3 (1265, 565)"]
    assert failing(lost) == ["heldout"]
    # the other solver on the same model is told apart
    assert any(not row[-1] for row in rebuild.compare(kept["Rj"], kept["R"]))
