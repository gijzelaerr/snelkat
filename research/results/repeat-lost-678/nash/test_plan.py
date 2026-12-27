# SPDX-License-Identifier: MIT
"""Synthetic checks only, without executing the build, selfcal or imager."""

import json
import shlex
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import plan
import pytest
from astropy.io import fits


def test_times_strictly_after_unsorted_and_same_scan():
    # Marks 100, 300, 500. Starts on the marks do not qualify.
    times = np.array([600, 100, 0, 101, 101, 109, 300, 302, 421, 422, 500, 501, 307.0])
    scans = np.array([1, 2, 9, 6, 6, 6, 3, 5, 5, 5, 4, 1, 7])
    slices = plan.choose_times(times, scans, np.full_like(times, 4), "centres")
    assert [rows.tolist() for rows, _ in slices.values()] == [[3, 4], [7, 8], [11]]
    assert [info["scan"] for _, info in slices.values()] == [6, 5, 1]


@pytest.mark.parametrize("track", ["centres", "edges"])
@pytest.mark.parametrize(
    "times, scans, missing",
    [
        ([0, 8, 16], [4, 4, 4], "1/6, 3/6, 5/6"),
        ([0, 1660, 4554, 6049], [19, 23, 33, 33], "5/6"),
    ],
)
def test_no_fallback_for_missing_starts(times, scans, missing, track):
    with pytest.raises(ValueError, match=missing):
        plan.choose_times(
            np.array(times), np.array(scans), np.full(len(times), 4), track
        )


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
        "TIME": np.array([0, 110, 310, 314, 430, 510, 600.0]),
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
    plan.b_off(tmp_path, band, True)
    output = capsys.readouterr().out
    assert not list(tmp_path.iterdir())
    assert ".ms" not in output and "-repeat-lost-cycles" not in output
    commands = [
        args
        for line in output.splitlines()
        if line.startswith("/usr/bin/time ")
        and (args := shlex.split(line.replace("\\", "/")))[4].endswith("/gemclean")
    ]
    assert len(commands) == 60
    for i, cmd in enumerate(commands):
        assert cmd[0:3] == ["/usr/bin/time", "-v", "-o"]
        assert cmd[cmd.index("-size") + 1 : cmd.index("-scale") + 2] == [
            side,
            side,
            "-scale",
            pixel,
        ]
        assert cmd[cmd.index("-data-column") + 1] == "CORRECTED_DATA"
        assert "-no-update-model-required" in cmd
        assert cmd[-1] == f"<{band}-{plan.CUTS[i // 5]}>"
        assert (
            cmd[cmd.index("-niter") + 2 : -1]
            == [
                ["-no-fast-subminor", "-mgain", "0.3", "-nmiter", "200"],
                ["-no-fast-subminor"],
                ["-fast-subminor", "-mgain", "0.95"],
                ["-mgain", "0.9", "-auto-mask", "5", "-no-fast-subminor"],
                ["-mgain", "0.9", "-auto-mask", "5"],
            ][i % 5]
        )


def report(limit, *shares):
    cycles = [
        {"lost_share": s, "over_lost_share": s is not None and s > limit}
        for s in shares
    ]
    return {
        "cycles": cycles,
        "major_cycles": len(cycles),
        "lost_share_limit": limit,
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
            for arm in plan.ARMS:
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
    refs["l/t1-c3"]["islands"] = 4
    answer = plan.decide(rows, refs)
    assert answer["status"] == "not tested" and answer["off_over_limit"] == 0
    assert len(answer["dropped"]["l/t1-c3"]) == 2
    assert len(answer["dropped"]["l/t1-c1"]) == 1
    rows, refs = fixture(12, 12)
    del rows["uhf", "t1-c1", "default"]
    assert plan.decide(rows, refs)["status"] == "not tested"


def test_count_from_synthetic_fits(tmp_path):
    rows, _ = fixture(12, 12)
    residual = np.ones((1, 1, 8, 8))
    restored = np.zeros_like(residual)
    restored[0, 0, ::2, 0] = 11  # four
    restored[0, 0, 1, 1] = 12  # diagonal only
    restored[0, 0, 0, 6:8] = 10  # exactly 10 sigma
    assert (
        plan.reference_stats(restored.squeeze(), residual.squeeze(), "rms", "8")[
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
    assert result["references"]["uhf/t1-c1"] == {"islands": 5, "residual_rms": 1}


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
    plan.check_quota("Filesystem space quota limit\n/dev/root 9500G 9600G 9700G")
    for text in ("", "/dev/sda 9501G*", "net:/data 10T", "/dev/root unknown"):
        with pytest.raises(ValueError):
            plan.check_quota(text)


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
