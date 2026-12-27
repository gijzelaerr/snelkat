# SPDX-License-Identifier: MIT
"""Synthetic checks only, without the imager."""

import hashlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import plan
import pytest
import snapshots
from astropy.io import fits

PEAKS = [100.0, 50.0, 30.0, 20.0, 10.0]


def row(over=0, stop="Threshold"):
    return {"major_cycles_over_lost_share": over, "stop": stop}


def judge(off, on, off_errors, on_errors, identical=False, sigma=0.1):
    return snapshots.judge_pair(off, on, off_errors, on_errors, identical, PEAKS, sigma)


def test_a_pair_without_a_lost_cycle_must_be_identical():
    far = [0.5] * 5  # the option cannot be blamed for what off does too
    assert judge(row(), row(), far, far, identical=True) == []
    assert judge(row(), row(), [0] * 5, [0] * 5) == [
        "off within its limit, but on differs"
    ]


def test_flux_rule_and_nowhere_worse():
    good = [0.03, -0.03, 0, 0, 0]
    bad = [0.0, 0.0, 0.031, 0.0, 0.0]
    assert judge(row(1), row(), [0.5] * 5, good) == []
    assert judge(row(1), row(), [0.5] * 5, bad) == ["flux"]
    # 0.031 x 30 is within three residual rms of 0.4.
    assert judge(row(1), row(), [0.5] * 5, bad, sigma=0.4) == []
    # Within 3 %, but worse than off by more than 1 %.
    assert judge(row(1), row(), [0.01] * 5, good) == ["worse than off"]
    assert judge(row(1), row(), [0.021] * 5, good) == []
    assert "flux" in judge(row(1), row(), [0.5] * 5, [None, 0, 0, 0, 0])
    assert judge(row(1), row(), [None, 0, 0, 0, 0], good) == []
    diverged = judge(row(1), row(stop="Diverged"), [0.5] * 5, good)
    assert diverged == ["on diverged"]


def test_errors_use_the_islands_of_the_reference():
    reference = np.zeros((9, 9))
    reference[1, 1:3] = [5, 10]
    reference[6, 6] = 20
    islands = snapshots.brightest(reference, 0.4)
    assert islands[0] == [(6, 6)] and sorted(islands[1]) == [(1, 1), (1, 2)]
    image = np.full((9, 9), 9.0)  # bright outside the islands does not count
    image[1, 1:3] = [11, 3]
    image[6, 6] = 10
    assert snapshots.errors(image, reference, islands) == pytest.approx([-0.5, 0.1])
    image[6, 6] = np.nan
    assert snapshots.errors(image, reference, islands)[0] is None


@pytest.mark.parametrize(
    "uhf,l,enough", [(8, 4, True), (4, 8, True), (12, 3, False), (4, 7, False)]
)
def test_what_can_be_tested(uhf, l, enough):
    kept = [("uhf", c) for c in range(uhf)] + [("l", c) for c in range(l)]
    assert snapshots.testable(kept) == (enough, {"uhf": uhf, "l": l})


def test_verdict():
    def pair(over, failed=(), wall=(10, 11)):
        return {
            "pair": "l/t1-c1/fast",
            "off_over": over,
            "failed": list(failed),
            "failed_old_rule": ["flux"],
            "wall_s": wall,
        }

    answer = snapshots.verdict([pair(1), pair(2), pair(1), pair(0)])
    assert (answer["B"], answer["C"]) == ("pass", "pass")
    assert answer["failed_old_rule"] == {"l/t1-c1/fast": ["flux"]}
    assert snapshots.verdict([pair(1), pair(1)])["B"] == "not tested"
    answer = snapshots.verdict([pair(1, ["flux"]), pair(1), pair(1, wall=(10, 14))])
    assert (answer["B"], answer["C"]) == ("fail", "fail")


@pytest.fixture
def imager(tmp_path, monkeypatch):
    """A run root with cuts, and `timed` replaced by one that writes images."""
    commands = {}
    for band in plan.INPUT:
        (tmp_path / band / "cuts").mkdir(parents=True)
    monkeypatch.setattr(plan, "check_cuts", lambda directory: None)
    sky = np.zeros((40, 40))
    sky[::8, ::8] = np.arange(25).reshape(5, 5) + 10.0

    def write(out, image):
        for kind in snapshots.KINDS:
            # A copy: astropy swaps bytes in place, and four lanes share the sky.
            fits.writeto(out / f"image-{kind}.fits", image.copy())

    def timed(root, out, cmd, band, arm, dry, cut):
        commands[band, cut, arm] = list(map(str, cmd))
        over = 0
        image = sky
        if arm == "reference" or (arm == "reference-2" and cut == "t1-c1"):
            over = int(cut.startswith("t1"))
        if arm == "fast" and cut == "t3-c1":
            over, image = 2, sky * 0.7
        write(out, image)
        result = {
            **row(over),
            "band": band,
            "cut": cut,
            "arm": arm,
            "rc": 0,
            "wall_s": 1.0,
            "residual_mad_sigma": 0.25,
            "worst_lost_share": 0.2,
            "cycles_taken_back": 0,
        }
        with plan.RECEIPTS, (root / "runs.jsonl").open("a") as stream:
            print(json.dumps(result), file=stream)

    monkeypatch.setattr(plan, "timed", timed)
    old = tmp_path / "uhf/b/t3-c1/default"
    old.mkdir(parents=True)
    write(old, sky * 1.1)
    first = {**row(1), "band": "uhf", "cut": "t3-c1", "arm": "default", "rc": 0}
    first["worst_lost_share"] = 0.4
    rows = [first, {**first, "arm": "reference"}, {**first, "arm": "selfcal"}]
    (tmp_path / "runs.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    return SimpleNamespace(root=tmp_path, commands=commands)


def test_the_whole_run(imager):
    snapshots.run(imager.root)
    commands = imager.commands
    answer = plan.read(imager.root / "b5/b5.json")
    assert answer["kept"] == {"uhf": 12, "l": 12} and not answer["dropped"]
    # Shallower references only where the one before was over its limit.
    arms = [arm for _, _, arm in commands]
    assert [arms.count(arm) for arm in snapshots.GAINS] == [24, 8, 2]
    assert answer["references"]["l/t1-c1"]["mgain"] == "0.075"
    assert answer["references"]["l/t3-c1"]["mgain"] == "0.3"
    # The noise image is Stokes Q and not cleaned, and its floor is in every other.
    quiet = commands["l", "t1-c1", "noise"]
    assert quiet[quiet.index("-niter") + 1] == "0" and "Q" in quiet
    for (_, _, arm), cmd in commands.items():
        assert cmd[cmd.index("-j") + 1] == "4"
        if arm != "noise":
            assert cmd[cmd.index("-threshold") + 1] == "0.75"
            assert cmd[cmd.index("-auto-threshold") + 1] == "3"
        assert ("-repeat-lost-cycles" in cmd) == arm.endswith("-on")
    # off and on differ in the option alone, and take turns to be first.
    order = list(commands)
    first_on = 0
    for arm, flags in snapshots.OFF.items():
        for cut in plan.CUTS:
            off, on = (commands["l", cut, a] for a in (arm, arm + "-on"))
            at = off.index("-name") + 1
            assert Path(off[at]) == imager.root / "b5/l" / cut / arm / "image"
            assert Path(on[at]) == imager.root / "b5/l" / cut / (arm + "-on") / "image"
            rest = [c for c in on if c != "-repeat-lost-cycles"]
            assert rest[:at] + rest[at + 1 :] == off[:at] + off[at + 1 :]
            assert " ".join(flags) in " ".join(off)
            first_on += order.index(("l", cut, arm + "-on")) < order.index(
                ("l", cut, arm)
            )
    assert first_on == 24
    # The fast arm of t3-c1 is cured in both bands; nothing else had a lost cycle.
    assert answer["off_images_over_limit"] == 2 and answer["B"] == "not tested"
    assert not answer["failed"] and answer["C"] == "pass"
    assert answer["rule"] == "post hoc" and not answer["failed_old_rule"]
    # The first run's reference is left out; an image without a new one is listed.
    (old,) = answer["first_run"]
    assert old["errors"] == pytest.approx([0.1] * 5) and not old["flux_ok"]
    with pytest.raises(FileExistsError):
        snapshots.run(imager.root)


def test_no_pair_is_run_with_too_few_cuts(imager, monkeypatch):
    monkeypatch.setattr(plan, "drop_reasons", lambda ref, stats: ["dropped"])
    snapshots.run(imager.root)
    answer = plan.read(imager.root / "b5/b5.json")
    assert answer["B"] == "not tested" and len(answer["dropped"]) == 24
    (old,) = answer["first_run"]
    assert old["no_reference"] == ["dropped"] and old["over"] == 1
    assert not [arm for _, _, arm in imager.commands if arm in snapshots.OFF]


def test_identity_is_of_the_bytes():
    a = np.zeros((1, 1, 2, 2), ">f4")
    b = a.copy()
    assert snapshots.same_bytes(a, b)
    b[0, 0, 0, 0] = -0.0
    assert np.array_equal(a, b) and not snapshots.same_bytes(a, b)
    assert not snapshots.same_bytes(a, a[0])
    assert not snapshots.same_bytes(a, a.astype(">f8"))


def test_only_the_pinned_wheel_runs(tmp_path, monkeypatch):
    package = tmp_path / "venv-RL/lib/python3.12/site-packages/snel"
    package.mkdir(parents=True)
    (package / "_core.abi3.so").write_bytes(b"wheel")

    def receipts(commit=snapshots.BUILD, so=b"wheel"):
        receipt = {"commit": commit, "so_sha256": hashlib.sha256(so).hexdigest()}
        (tmp_path / "venv-RL/BUILD").write_text(json.dumps(receipt))
        (tmp_path / "commits.json").write_text(json.dumps({"build": commit}))

    receipts()
    with pytest.raises(ValueError, match="run this"):
        snapshots.check_build(tmp_path)
    monkeypatch.setattr(sys, "prefix", str(tmp_path / "venv-RL"))
    snapshots.check_build(tmp_path)
    receipts(commit="0" * 40)  # both receipts agree, and are wrong
    with pytest.raises(ValueError, match="not a build of"):
        snapshots.check_build(tmp_path)
    receipts(so=b"another")
    with pytest.raises(ValueError, match="not the one of BUILD"):
        snapshots.check_build(tmp_path)


def test_quota_without_a_unit_is_kib():
    used = plan.quota_used("Filesystem blocks quota\n/dev/root 9728688128 0 0")
    assert used == 9278
