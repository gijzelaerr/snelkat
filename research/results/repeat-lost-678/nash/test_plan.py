# SPDX-License-Identifier: MIT
"""Synthetic checks only, without executing the build, selfcal or imager."""

import json
import shlex
import sys
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import plan
import pytest
from astropy.io import fits


def scan(number, start, stop, step=4.0):
    times = np.arange(start + step / 2, stop, step)
    return times, np.full(times.size, number)


def choose(*scans, track="edges"):
    times, numbers = map(np.concatenate, zip(*scans))
    order = np.random.default_rng(1).permutation(np.repeat(np.arange(times.size), 2))
    times, numbers = times[order], numbers[order]
    return times, plan.choose_times(times, numbers, np.full(times.size, 4.0), track)


def test_one_scan_is_cut_inside_at_each_mark():
    # The case of R0s. 1,800 s: marks at 300, 900 and 1,500 s, on an edge.
    times, choices = choose(scan(4, 0, 1800))
    assert [info["start_s"] for _, info in choices.values()] == [300, 900, 1500]
    assert [info["integrations"] for _, info in choices.values()] == [1, 30, 1]
    assert [info["rows"] for _, info in choices.values()] == [2, 60, 2]
    assert set(times[choices[3][0]]) == set(np.arange(902, 1022, 4.0))


def test_three_scans_of_r3_and_a_mark_in_a_gap():
    # Scans 19, 23 and 33, seconds after 08:58:27 (archive listing).
    r3 = scan(19, 0, 1496), scan(23, 1659, 3155), scan(33, 4554, 6050)
    _, choices = choose(*r3)
    assert [info["scan"] for _, info in choices.values()] == [19, 23, 33]
    for t, (_, info) in choices.items():
        assert 0 <= info["start_s"] - t * 6050 / 6 < 4
    # 1/6 of 1,200 s is in the gap: the next scan, from its first integration.
    _, choices = choose(scan(1, 0, 100), scan(2, 400, 1200))
    assert [info["start_s"] for _, info in choices.values()] == [400, 600, 1000]


@pytest.mark.parametrize("track", ["centres", "edges"])
def test_two_minutes_must_fit_in_the_scan(track):
    with pytest.raises(ValueError, match="within two minutes"):
        choose(scan(1, 0, 660), scan(2, 700, 1200), track=track)


def test_row_flags_and_correlations():
    flags = np.zeros((2, 4, 4), bool)
    flags[0] = np.eye(4, dtype=bool)
    flags[0, 2] = True
    row = np.array([False, True])
    assert plan.flagged_rows(flags, row, "any").all()
    assert plan.flagged_rows(flags, row, "all").tolist() == [
        [False, False, True, False],
        [True] * 4,
    ]
    assert plan.flagged_rows(flags, row, "stokes-i").tolist() == [
        [True, False, True, True],
        [True] * 4,
    ]


def test_nearest_strict_half_and_ties():
    freq = np.arange(16.0)
    bad = np.zeros(16, int)
    bad[[1, 2, 6]] = 5
    bad[3] = 4

    def pick(grid, tie):
        return plan.choose_channels(freq, np.ones(16), bad, 10, grid, tie)

    lower = pick("index", "lower")
    assert [c["channel"] for c in lower.values()] == [3, 5, 10, 14]
    assert lower[3]["tied"] == [5, 7]
    assert pick("index", "upper")[3]["channel"] == 7
    assert pick("band", "lower")[7]["channel"] == 13
    bad[:] = 5
    with pytest.raises(ValueError, match="under 50%"):
        pick("index", "upper")


@pytest.mark.parametrize("scope,expected_channel", [("track", 2), ("cut", 1)])
def test_cut_manifest_scopes(tmp_path, monkeypatch, scope, expected_channel):
    from snel import core_ms

    ms = tmp_path / "run.ms"
    ms.mkdir()
    plan.save(tmp_path / "copy.json", plan.identity(ms))
    flags = np.zeros((7, 16, 4), bool)
    flags[1, 2] = True
    columns = {
        "TIME": np.array([0, 100, 300, 304, 420, 500, 600.0]),
        "INTERVAL": np.full(7, 4.0),
        "SCAN_NUMBER": np.array([0, 1, 2, 2, 2, 3, 3]),
        "FIELD_ID": np.zeros(7, int),
        "DATA_DESC_ID": np.zeros(7, int),
        "FLAG": flags,
        "FLAG_ROW": np.zeros(7, bool),
    }
    spw = {"CHAN_FREQ": np.arange(16.0)[None, :], "CHAN_WIDTH": np.ones((1, 16))}
    table = SimpleNamespace(
        nrows=7,
        getcol=columns.__getitem__,
        getcol_rows=lambda key, rows: columns[key][rows],
    )
    spectral = SimpleNamespace(nrows=1, getcol=spw.__getitem__)
    monkeypatch.setattr(
        core_ms,
        "open_table",
        lambda path: nullcontext(table if path == ms else spectral),
    )
    written = {}

    def record(table, dest, rows, channel):
        written[dest.stem] = (rows.tolist(), channel)

    monkeypatch.setattr(plan, "write_cut", record)
    plan.make_cuts(
        tmp_path,
        SimpleNamespace(
            track="centres", scope=scope, flag="any", grid="index", tie="lower"
        ),
    )
    cuts = plan.read(tmp_path / "cuts.json")["cuts"]
    assert len(cuts) == len(written) == 12
    assert written["t1-c1"] == ([1], expected_channel)
    assert written["t3-c5"] == ([2, 3], 10)
    assert written["t5-c7"] == ([5], 14)
    for name, (rows, channel) in written.items():
        assert cuts[name]["channel"] == channel
        assert cuts[name]["rows"] == len(rows)


@pytest.mark.parametrize("band", ["uhf", "l"])
def test_normal_receipt_gives_three_normal_images(band, tmp_path):
    from snel import core_config

    path = tmp_path / "selfcal.yaml"
    plan.save(path, plan.normal_config(band))
    cfg = core_config.validate_file(path, ["selfcal"])
    for k in [1, 2, 3]:
        img = core_config.selfcal_image_settings(cfg, k)
        args = img["extra_args"]
        assert img["nmiter"] is img["auto_mask_nmiter"] is img["fast_subminor"] is None
        assert args.count("-no-fast-subminor") == args.count("-auto-mask-nmiter") == 1
        assert args[args.index("-auto-mask-nmiter") + 1] == "2"
        assert img["auto_mask"] == (10.0 if k == 1 else 6.0)
        assert not set(args) & {"-nmiter", "-fast-subminor", "-repeat-lost-cycles"}


@pytest.mark.parametrize(
    "band,side,pixel", [("uhf", "1800", "4asec"), ("l", "2400", "3asec")]
)
def test_dry_run_commands(tmp_path, capsys, band, side, pixel):
    plan.selfcal(tmp_path, band, SimpleNamespace(dry_run=True))
    plan.b_ref(tmp_path, band, SimpleNamespace(dry_run=True))
    plan.b_off(tmp_path, band, SimpleNamespace(dry_run=True))
    output = capsys.readouterr().out
    assert not list(tmp_path.iterdir())
    assert ".ms" not in output and "-repeat-lost-cycles" not in output
    commands = [
        args
        for line in output.splitlines()
        if line.startswith("/usr/bin/time ")
        and (args := shlex.split(line.replace("\\", "/")))[4].endswith("/gemclean")
    ]
    assert len(commands) == 72
    arms = ["reference"] * 12 + ["reference-2"] * 12 + plan.OFF * 12
    cuts = plan.CUTS * 2 + [cut for cut in plan.CUTS for _ in plan.OFF]
    flags = {
        "reference": ["-no-fast-subminor", "-mgain", "0.3", "-nmiter", "200"],
        "reference-2": ["-no-fast-subminor", "-mgain", "0.15", "-nmiter", "200"],
        "default": ["-no-fast-subminor"],
        "fast": ["-fast-subminor", "-mgain", "0.95"],
        "mask": ["-mgain", "0.9", "-auto-mask", "5", "-no-fast-subminor"],
        "masked-fast": ["-mgain", "0.9", "-auto-mask", "5"],
    }
    for cmd, arm, cut in zip(commands, arms, cuts, strict=True):
        assert cmd[0:3] == ["/usr/bin/time", "-v", "-o"]
        assert cmd[cmd.index("-size") + 1 : cmd.index("-scale") + 2] == [
            side,
            side,
            "-scale",
            pixel,
        ]
        assert cmd[cmd.index("-data-column") + 1] == "CORRECTED_DATA"
        assert cmd[cmd.index("-j") + 1] == "4"
        assert "-no-update-model-required" in cmd
        assert cmd[-1] == f"<{band}-{cut}>"
        assert cmd[cmd.index("-niter") + 2 : -1] == flags[arm]


def report(limit, *shares):
    cycles = [
        {"lost_share": s, "over_lost_share": s is not None and s > limit}
        for s in shares
    ]
    return {
        "cycles": cycles,
        "major_cycles": len(cycles),
        "lost_share_limit": limit,
        "residual_mad_sigma": 1.0,
        "major_cycles_over_lost_share": sum(c["over_lost_share"] for c in cycles),
        "stop": "Threshold",
    }


def test_infinite_and_absent_share_are_different():
    data = report(0.1, None, 0.1)
    assert plan.metrics(data)["worst_lost_share"] == 0.1
    data["cycles"][0]["over_lost_share"] = True
    data["major_cycles_over_lost_share"] = 1
    assert plan.metrics(data)["worst_lost_share"] == "infinite"
    assert plan.metrics(data)["major_cycles_over_lost_share"] == 1


def test_selfcal_summary_reads_every_image_and_final_budget(tmp_path):
    stage = tmp_path / "selfcal/selfcal"
    stage.mkdir(parents=True)
    images = []
    for phase in ("round-1", "round-2", "final"):
        where = stage / "field" / phase
        where.mkdir(parents=True)
        cmd = ["gemclean", "-name", str(where / "image"), *plan.NORMAL]
        if phase == "final":
            cmd += ["-nmiter", "8"]
        images.append({"argv": cmd, "wall_seconds": 5})
        plan.save(where / "image-report.json", {"run": report(0.1, 0.03)})
    field = {"rounds": [{"image": im} for im in images[:2]], "final_image": images[2]}
    summary = stage / "summary.json"
    plan.save(summary, {"fields": [field]})
    results = plan.selfcal_images(tmp_path)
    assert [row["nmiter"] for row in results] == [20, 20, 8]
    assert all(row["cycles"] == 1 for row in results)
    images[1]["argv"][-1] = "12"
    summary.write_text(json.dumps({"fields": [field]}))
    with pytest.raises(ValueError, match="unexpected selfcal route"):
        plan.selfcal_images(tmp_path)


def test_timed_image_receipt(tmp_path, monkeypatch):
    def simulated(command, **kwargs):
        assert command[:3] == ["/usr/bin/time", "-v", "-o"]
        Path(command[3]).write_text("""User time (seconds): 1.2
System time (seconds): 0.3
Elapsed (wall clock) time (h:mm:ss or m:ss): 0:00.83
Maximum resident set size (kbytes): 4000
""")
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(plan.subprocess, "run", simulated)
    path = tmp_path / "image-report.json"
    plan.save(path, {"run": report(0.06, None, 0.07), "settings": {"nmiter": 20}})
    plan.timed(
        tmp_path, tmp_path, ["gemclean", "<cut>"], "l", "masked-fast", False, "t1-c1"
    )
    row = plan.read(tmp_path / "runs.jsonl")
    assert row["report"] == str(path)
    assert row["wall_s"] == 0.83 and row["cpu_s"] == 1.5 and row["peak_rss_kib"] == 4000
    assert row["stop"] == "Threshold" and row["cycles"] == 2
    assert row["lost_share_limit"] == 0.06 and row["worst_lost_share"] == 0.07
    assert row["major_cycles_over_lost_share"] == 1 and row["cycles_taken_back"] == 0


def fixture(uhf=4, l=8, hits=3):
    rows, refs = {}, {}
    for band, n in [("uhf", uhf), ("l", l)]:
        for i, cut in enumerate(plan.CUTS):
            refs[f"{band}/{cut}"] = {"islands": 5 if i < n else 4}
            for arm in ["reference", *plan.OFF]:
                limit = 0.06 if arm == "masked-fast" else 0.1
                # One surviving cut has up to three over-limit images. On a
                # dropped cut all four images exceed their limit, twice.
                bad = (
                    band == "l"
                    and i == 0
                    and arm in ["masked-fast", "fast", "mask"][:hits]
                ) or i >= n
                share = (
                    (0.07 if arm == "masked-fast" else 0.11)
                    if bad and arm != "reference"
                    else limit
                )
                rows[band, cut, arm] = {
                    "rc": 0,
                    "band": band,
                    "cut": cut,
                    "arm": arm,
                    **plan.metrics(report(limit, share, share)),
                }
    return rows, refs


@pytest.mark.parametrize(
    "uhf,l,hits,status",
    [
        (4, 8, 3, "tested"),
        (8, 4, 3, "tested"),
        (4, 7, 3, "not tested"),
        (3, 12, 3, "not tested"),
        (12, 3, 3, "not tested"),
        (12, 12, 2, "not tested"),
    ],
)
def test_count_boundaries(uhf, l, hits, status):
    answer = plan.decide(*fixture(uhf, l, hits))
    assert answer["status"] == status
    assert answer["off_over_limit"] == hits
    assert answer["remaining"] == uhf + l
    assert len(answer["dropped"]) == 24 - uhf - l


def test_drop_both_reasons_and_missing_evidence():
    rows, refs = fixture(12, 12)
    for name in ("t1-c1", "t1-c3"):
        rows["l", name, "reference"].update(plan.metrics(report(0.1, 0.10001)))
        rows["l", name, "reference-2"] = dict(rows["l", name, "reference"])
    refs["l/t1-c3"]["islands"] = 4
    answer = plan.decide(rows, refs)
    assert answer["status"] == "not tested" and answer["off_over_limit"] == 0
    assert len(answer["dropped"]["l/t1-c3"]) == 2
    assert len(answer["dropped"]["l/t1-c1"]) == 1
    rows, refs = fixture(12, 12)
    del rows["uhf", "t1-c1", "default"]
    answer = plan.decide(rows, refs)
    assert answer["status"] == "not tested"
    assert answer["invalid"] == ["uhf/t1-c1/default"]


def test_a_second_reference_replaces_one_over_its_limit(tmp_path, monkeypatch):
    rows, refs = fixture(12, 12)
    first = rows["l", "t1-c1", "reference"]
    first.update(plan.metrics(report(0.1, 0.2)))
    answer = plan.decide(rows, refs)
    assert answer["invalid"] == ["l/t1-c1/reference"]
    second = {**first, "arm": "reference-2", **plan.metrics(report(0.1, 0.09))}
    rows["l", "t1-c1", "reference-2"] = second
    assert plan.reference_row(rows, "l", "t1-c1") is second
    assert plan.reference_row(rows, "l", "t1-c3")["arm"] == "reference"
    answer = plan.decide(rows, refs)
    assert answer["status"] == "tested" and not answer["dropped"]
    groups = answer["by_reference"]
    assert groups["reference-2"]["mgain"] == "0.15"
    assert groups["reference-2"]["cuts"] == ["l/t1-c1"]
    assert len(groups["reference-2"]["images_over_limit"]) == 3
    assert len(groups["reference"]["cuts"]) == 23
    calls = []
    monkeypatch.setattr(plan, "b_images", lambda *args: calls.append(args[2:4]))
    monkeypatch.setattr(plan, "load_rows", lambda root: rows)
    plan.b_ref(tmp_path, "l", SimpleNamespace(dry_run=False))
    assert calls == [(["reference"], plan.CUTS), (["reference-2"], ["t1-c1"])]


def test_off_arms_of_a_dropped_cut_are_not_needed():
    rows, refs = fixture(4, 8)
    for band, n in [("uhf", 4), ("l", 8)]:
        for cut in plan.CUTS[n:]:
            for arm in plan.OFF:
                del rows[band, cut, arm]
    answer = plan.decide(rows, refs)
    assert answer["status"] == "tested" and not answer["invalid"]
    assert set(answer["skipped"]) == set(answer["dropped"])


@pytest.mark.parametrize("band,uhf,l", [("uhf", 3, 0), ("l", 4, 7)])
def test_a_stop_records_skipped_images_and_not_missing_ones(band, uhf, l):
    rows, refs = fixture(uhf, l)
    for b, cut, arm in list(rows):
        if (
            b == band
            and arm in plan.OFF
            or band == "uhf"
            and b == "l"
            or b == "uhf"
            and arm in plan.OFF
            and plan.CUTS.index(cut) >= uhf
        ):
            del rows[b, cut, arm]
    if band == "uhf":
        refs = {name: ref for name, ref in refs.items() if name.startswith("uhf")}
    stopped = {"after_references_of": band}
    answer = plan.decide(rows, refs, stopped)
    assert answer["status"] == "not tested" and not answer["invalid"]
    assert answer["skipped"][f"{band}/t1-c1"].endswith("after the references")
    assert ("l/t1-c1" in answer["skipped"]) and len(answer["skipped"]) == 24 - (
        0 if band == "uhf" else uhf
    )
    # Without the marker the same images are missing, and a stop never hides one lost.
    assert plan.decide(rows, refs)["invalid"]
    del refs[f"{band}/t1-c1"]
    assert plan.decide(rows, refs, stopped)["invalid"] == [f"{band}/t1-c1/reference"]


def test_a_stopped_run_is_never_tested():
    rows, refs = fixture(12, 12)
    assert plan.decide(rows, refs)["status"] == "tested"
    stopped = {"after_references_of": "l"}
    assert plan.decide(rows, refs, stopped)["status"] == "not tested"


@pytest.mark.parametrize(
    "result,left",
    [
        ({"status": "tested", "invalid": [], "errors": {}}, ["uhf", "l"]),
        (
            {"status": "not tested", "invalid": ["l/t1-c1/fast"], "errors": {}},
            ["uhf", "l"],
        ),
        ({"status": "not tested", "invalid": [], "errors": {}}, []),
    ],
)
def test_clean_up_after_the_count(tmp_path, monkeypatch, result, left):
    plan.save(tmp_path / "count.json", result)
    for band in plan.INPUT:
        (tmp_path / band / "run.ms").mkdir(parents=True)
    monkeypatch.setattr(plan, "delete_large", lambda d: (d / "run.ms").rmdir())
    plan.clean_up(tmp_path)
    assert [b for b in plan.INPUT if (tmp_path / b / "run.ms").exists()] == left


@pytest.mark.parametrize(
    "band,uhf,l,runs",
    [
        ("uhf", 3, 0, None),
        ("uhf", 4, 0, 4),
        ("l", 4, 7, None),
        ("l", 12, 3, None),
        ("l", 8, 4, 4),
    ],
)
def test_off_arms_stop_when_b_cannot_be_tested(
    tmp_path, monkeypatch, band, uhf, l, runs
):
    rows, refs = fixture(uhf, l)
    seen = [b for b in plan.INPUT if b == "uhf" or band == "l"]
    rows = {k: v for k, v in rows.items() if k[0] in seen and k[2] == "reference"}
    calls = []
    monkeypatch.setattr(plan, "load_images", lambda *_: (rows, refs, {}))
    monkeypatch.setattr(plan, "b_images", lambda *args: calls.append(args))
    plan.b_off(tmp_path, band, SimpleNamespace(dry_run=False))
    assert (tmp_path / "stopped.json").exists() == (runs is None)
    if runs is None:
        assert not calls
    else:
        assert calls == [(tmp_path, band, plan.OFF, plan.CUTS[:runs], False)]


def test_images_side_by_side_and_a_failure(tmp_path, monkeypatch):
    monkeypatch.setattr(plan, "check_cuts", lambda directory: None)
    done = []

    def timed(root, out, cmd, band, arm, dry, cut):
        assert out.is_dir()
        done.append((cut, arm))
        plan.require(cut != "t1-c5", "failed")

    monkeypatch.setattr(plan, "timed", timed)
    plan.b_images(tmp_path, "l", plan.OFF, ["t1-c1", "t3-c3"], False)
    assert sorted(done) == sorted((c, a) for c in ("t1-c1", "t3-c3") for a in plan.OFF)
    with pytest.raises(ValueError, match="failed"):
        plan.b_images(tmp_path, "uhf", plan.OFF, ["t1-c5"], False)


def test_held_out_channels_are_the_recorded_ones(tmp_path, monkeypatch):
    from snel import core_ms

    spw = SimpleNamespace(getcol=lambda name: np.array([1024]))
    monkeypatch.setattr(core_ms, "open_table", lambda path: nullcontext(spw))
    calls = []
    held_out = lambda n: np.isin(np.arange(n) % 8, (3, 4, 5, 6))
    fake = SimpleNamespace(
        held_out=held_out, flag_channels=lambda ms, mask: calls.append((ms, mask))
    )
    monkeypatch.setitem(sys.modules, "prep", fake)
    assert plan.flag_held_out(tmp_path) == {"channels": 1024, "held_out": 512}
    ((ms, mask),) = calls
    assert ms == tmp_path and mask[3:7].all() and not mask[[0, 1, 2, 7, 8]].any()


@pytest.mark.parametrize(
    "used,stopped,kept",
    [(9240, False, True), (9241, False, False), (9000, True, False)],
)
def test_uhf_stays_for_step_4_only_with_room(
    tmp_path, monkeypatch, used, stopped, kept
):
    if stopped:
        plan.save(tmp_path / "stopped.json", {})
    monkeypatch.setattr(
        plan.subprocess, "run", lambda *a, **k: SimpleNamespace(stdout=f"/d {used}G")
    )
    monkeypatch.setattr(plan, "check_cuts", lambda directory: None)
    deleted = []
    monkeypatch.setattr(plan, "delete_large", deleted.append)
    plan.make_room(tmp_path, "uhf")
    assert deleted == ([] if kept else [tmp_path / "uhf"])


def test_count_from_synthetic_fits(tmp_path):
    rows, _ = fixture(12, 12)
    residual = np.ones((1, 1, 8, 8))
    restored = np.zeros_like(residual)
    restored[0, 0, ::2, 0] = 11  # four
    restored[0, 0, 1, 1] = 12  # diagonal only
    restored[0, 0, 0, 6:8] = 10  # exactly 10 sigma
    assert (
        plan.reference_stats(restored.squeeze(), residual.squeeze(), None, "8")[
            "islands"
        ]
        == 3
    )
    with (tmp_path / "runs.jsonl").open("w") as out:
        for (band, cut, arm), row in rows.items():
            print(json.dumps(row), file=out)
            if arm == "reference":
                path = tmp_path / band / "b" / cut / arm
                path.mkdir(parents=True)
                fits.writeto(path / "image-image.fits", restored)
                fits.writeto(path / "image-residual.fits", residual)
    plan.count(tmp_path, SimpleNamespace(rms="rms", connectivity="4"))
    result = plan.read(tmp_path / "count.json")
    assert result["status"] == "tested" and result["remaining"] == 24
    assert result["references"]["uhf/t1-c1"] == {
        "arm": "reference",
        "islands": 5,
        "residual_rms": 1,
    }


def test_mad_is_the_one_of_the_report(tmp_path):
    rows, _ = fixture(12, 12)
    key = ("uhf", "t1-c1", "reference")
    rows[key]["residual_mad_sigma"] = 0.5
    (tmp_path / "runs.jsonl").write_text(json.dumps(rows[key]) + "\n")
    path = tmp_path / "uhf/b/t1-c1/reference"
    path.mkdir(parents=True)
    restored = np.zeros((8, 8))
    restored[::2, 0] = 6  # above 10 x 0.5, under 10 x the plane's own rms
    fits.writeto(path / "image-image.fits", restored)
    fits.writeto(path / "image-residual.fits", np.ones((8, 8)))
    for rms, sigma, islands in [("mad", 0.5, 4), ("rms", 1.0, 0)]:
        options = SimpleNamespace(rms=rms, connectivity="8")
        _, refs, errors = plan.load_images(tmp_path, options)
        assert not errors and refs["uhf/t1-c1"] == {
            "arm": "reference",
            "islands": islands,
            "residual_rms": sigma,
        }


def test_time_and_quota(tmp_path):
    timing = tmp_path / "time.txt"
    timing.write_text("""    User time (seconds): 90.03
    System time (seconds): 1.01
    Elapsed (wall clock) time (h:mm:ss or m:ss): 1:02:03.45
    Maximum resident set size (kbytes): 123456
""")
    stats = plan.time_stats(timing)
    assert stats["cpu_s"] == pytest.approx(91.04)
    assert stats["wall_s"] == pytest.approx(3723.45)
    assert stats["peak_rss_kib"] == 123456
    plan.check_quota("Filesystem space quota limit\n/dev/root 9200G 9600G 9700G", 300)
    with pytest.raises(ValueError, match="9201 G . up to 300 G is over 9500 G"):
        plan.check_quota("/dev/root 9201G", 300)
    for text in ("", "/dev/sda 9501G*", "net:/data 10T", "/dev/root unknown"):
        with pytest.raises(ValueError):
            plan.check_quota(text, 0)


def test_delete_requires_saved_cuts_and_own_directory(tmp_path, monkeypatch):
    removed = []
    monkeypatch.setattr(plan.shutil, "rmtree", removed.append)
    large = tmp_path / "run.ms"
    large.mkdir()
    cuts = {}
    for name in plan.CUTS:
        path = tmp_path / "cuts" / f"{name}.ms"
        (path / "SPECTRAL_WINDOW").mkdir(parents=True)
        (path / "table.dat").touch()
        cuts[name] = {"ms": str(path)}
    plan.save(tmp_path / "cuts.json", {"cuts": cuts})
    with pytest.raises(ValueError, match="missing"):
        plan.delete_large(tmp_path)
    for info in cuts.values():
        (Path(info["ms"]) / "SPECTRAL_WINDOW/table.dat").touch()
    copy = tmp_path / "copy.json"
    plan.save(copy, plan.identity(tmp_path))
    with pytest.raises(ValueError, match="wrong staged"):
        plan.delete_large(tmp_path)
    assert not removed
    copy.write_text(json.dumps(plan.identity(large)))
    plan.delete_large(tmp_path)
    assert removed == [large]
