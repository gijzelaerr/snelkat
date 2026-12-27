"""The arithmetic of research/results/major-single-596/ms596.py (issue #596)."""

import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1] / "research/results/major-single-596"


@pytest.fixture(scope="module")
def ms596():
    before = list(sys.path)
    sys.path.insert(0, str(HERE))
    try:
        import ms596

        yield ms596
    finally:
        sys.path[:] = before


def test_only_the_mode_option_is_taken_out(ms596):
    args = ["-padding", "1.3", *ms596.MODE, "-fast-subminor"]
    assert ms596.without_mode(args) == ["-padding", "1.3", "-fast-subminor"]
    for bad in (
        ["-padding", "1.3"],
        [*args, *ms596.MODE],
        ["-major-iteration-mode", "dual"],
    ):
        with pytest.raises(SystemExit):
            ms596.without_mode(bad)


def test_the_planted_images_use_the_runs_own_command(ms596):
    argv = ["-name", "x", "-mgain", "0.9", "-data-column", "DATA", "-apply-diagonal-gains",
            "g.qc", *ms596.MODE, "run.ms"]  # fmt: skip
    want = ["-name", "p", "-mgain", "0.9", "-data-column", "CORRECTED_DATA"]
    dual = ms596.imaging_args(argv, "p", "new.ms", "CORRECTED_DATA", False)
    single = ms596.imaging_args(argv, "p", "new.ms", "CORRECTED_DATA", True)
    assert dual == [*want, "new.ms"]
    assert single == [*want, *ms596.MODE, "new.ms"]


def test_a_third_pair_only_when_two_disagree(ms596):
    assert ms596.third_needed([1.0])
    assert ms596.third_needed([1.0, 1.03])
    assert not ms596.third_needed([1.0, 1.01])


def test_the_frozen_reading(ms596):
    yes, no = {"recovers": True}, {"recovers": False}
    apart, same = {"discriminates": True}, {"discriminates": False}
    clean = [[], [], []]
    assert ms596.reading(yes, no, apart, clean).startswith("recommend `single`")
    assert "without a recommendation" in ms596.reading(yes, yes, apart, clean)
    assert ms596.reading(yes, yes, same, clean).startswith("keep `dual`")
    assert "does not recover" in ms596.reading(no, no, apart, clean)
    assert "misses a bound" in ms596.reading(yes, no, apart, [[], ["q2"], []])
