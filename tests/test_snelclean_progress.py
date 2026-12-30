# SPDX-License-Identifier: MIT
"""Issue #56: snelclean writes one progress line per major cycle as the cycle
ends (cycle, peak, threshold, components so far, wall seconds), before the
end-of-run report, and `snel watch` shows the last one."""

import importlib.util
import json
import os
import re
import subprocess
from pathlib import Path

import numpy as np
import pytest
from astropy.io import fits
from snel import core_ms_write, core_pipeline, line_image, watch

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("g8", HERE / "test_g8_snelclean.py")
g8 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(g8)

LINE = re.compile(
    r"^snelclean cycle (\d+): peak (\S+), threshold (\S+), (\d+) components so far, ([\d.]+) s$"
)


def test_one_line_per_major_cycle_before_the_report(tmp_path):
    ms = g8.tiny_ms(tmp_path / "tiny.ms")
    log = tmp_path / "snelclean.log"
    with log.open("w", encoding="utf-8") as fh:
        done = subprocess.run(
            [str(a) for a in (g8.script(), "-name", tmp_path / "img", *g8.SMALL, ms)],
            stdout=fh,
            stderr=subprocess.STDOUT,
            check=False,
        )
    text = log.read_text(encoding="utf-8", errors="replace").splitlines()
    assert done.returncode == 0, text[-5:]
    # The end-of-run summary the pipeline parses; no progress line matches it.
    stop = [(i, core_pipeline._SNELCLEAN_STOP.search(t)) for i, t in enumerate(text)]
    summary, m = next((i, m) for i, m in stop if m)
    cycles = int(m.group(2))
    assert sum(1 for _, m in stop if m) == 1
    found = [
        (i, LINE.match(t))
        for i, t in enumerate(text)
        if t.startswith("snelclean cycle ")
    ]
    assert len(found) == cycles >= 1
    assert all(m for _, m in found), [text[i] for i, m in found if not m]
    numbers = [int(m.group(1)) for _, m in found]
    assert numbers == list(range(1, cycles + 1))
    comps = [int(m.group(4)) for _, m in found]
    assert comps == sorted(comps)
    # Written as each cycle ends: every progress line comes before the summary.
    assert max(i for i, _ in found) < summary
    # snel watch shows the last one.
    assert watch.last_cycle_line(log) == text[found[-1][0]]


@pytest.mark.parametrize(
    "options, target, reason",
    [
        ("-abs-auto-mask 0.6 -niter 1", 0.01, "Components"),
        ("-abs-auto-mask 0.01 -nmiter 1 -niter 200", 0.01, "MajorCycles"),
        (
            "-abs-auto-mask 0.6 -auto-mask-nmiter 0 -channels-out 2 -join-channels -niter 200",
            0.01,
            "CycleBudget",
        ),
        ("-multiscale -multiscale-scales 0 -niter 1", 0.5, "Components"),
    ],
)
def test_budget_stop_in_report_and_selfcal_summary(tmp_path, options, target, reason):
    ms = g8.tiny_ms(tmp_path / "tiny.ms")
    args = g8.SMALL[: g8.SMALL.index("-niter")]
    done = g8.run(
        [
            g8.script(), "-name", tmp_path / "img", *args, "-mgain", "0.8",
            "-threshold", target, "-no-update-model-required", "-j", "2",
            *options.split(), ms,
        ]
    )  # fmt: skip
    assert done.returncode == 0, done.stdout + done.stderr
    assert "auto-mask: threshold reached" not in done.stdout
    log = tmp_path / "snelclean.log"
    log.write_text(done.stdout, encoding="utf-8")
    run = json.loads((tmp_path / "img-report.json").read_text(encoding="utf-8"))["run"]
    assert run["stop"] == reason
    assert run["residual_peak_abs"] > run["target_threshold"] == target
    keys = (
        "stop",
        "components",
        "major_cycles",
        "residual_peak_abs",
        "target_threshold",
    )
    assert core_pipeline.snelclean_stop(log) == {k: run[k] for k in keys}


# `-repeat-lost-cycles` does nothing at the -nmiter 3 used here, so it must not
# take the warning away (#678).
@pytest.mark.parametrize("repeat", [[], ["-repeat-lost-cycles"]])
@pytest.mark.parametrize(
    "options, group",
    [
        ("-channels-out 2 -join-channels -mgain 1", 0),
        ("-abs-auto-mask 0.001 -mgain 0.99", 0),
        ("-channels-out 4 -mgain 0.99", 1),
    ],
)
def test_multiscale_divergence_is_reported(tmp_path, options, group, repeat):
    # #681 in miniature. Move the point off centre and between pixels, and
    # use a deep, high-gain sub-loop to trip the existing peak-growth limit.
    ms = g8.tiny_ms(tmp_path / "tiny.ms")
    separate = "-channels-out" in options and "-join-channels" not in options
    with core_ms_write.open_table(ms / "SPECTRAL_WINDOW") as t:
        freq = t.getcol("CHAN_FREQ")[0]
    with core_ms_write.open_table(ms, readonly=False) as t:
        u, v, w = t.getcol("UVW").T
        x, y = np.deg2rad(np.array([-24.5, 5.6]) * 4 / 3600)
        phase = u * x - v * y - w * (np.sqrt(1 - x * x - y * y) - 1)
        data = t.getcol("DATA")
        # Only the second of four separate groups diverges, so a normal
        # last channel must not hide it in the pipeline summary.
        chans = slice(2, 4) if separate else slice(None)
        vis = np.exp(-2j * np.pi * phase[:, None] * freq[chans] / 299792458)
        data[:, chans, 0] = data[:, chans, 3] = vis
        t.putcol("DATA", data)
    done = g8.run(
        [
            g8.script(), "-name", tmp_path / "img", "-size", 64, 64, "-scale", "4asec",
            "-weight", "briggs", 0, "-gain", 1.9, "-multiscale", "-multiscale-scales", 0,
            "-multiscale-gain", 1, "-threshold", 0.0001, "-niter", 10000, "-nmiter", 3,
            "-no-update-model-required", "-j", 2, *options.split(), *repeat, ms,
        ]
    )  # fmt: skip
    assert done.returncode == 0, done.stdout + done.stderr
    report = json.loads((tmp_path / "img-report.json").read_text(encoding="utf-8"))
    run = report["channels"][group]["run"] if separate else report["run"]
    cycle = run["cycles"][-1]
    assert "end Diverged" in done.stdout
    assert run["stop"] == cycle["stop"] == "Diverged"
    assert "stop Diverged;" in done.stdout
    warnings = [s for s in (done.stdout + done.stderr).splitlines() if "warning" in s]
    assert len(warnings) == 1
    assert warnings[0] in done.stderr
    match = re.fullmatch(
        rf"warning: snelclean multiscale Diverged in report cycle {cycle['index']}, "
        rf"channel group {group}, Q before (\S+), Q after (\S+)",
        warnings[0],
    )
    assert match and tuple(map(float, match.groups())) == (
        cycle["q_before"],
        cycle["q_after"],
    )
    log = tmp_path / "snelclean.log"
    log.write_text(done.stdout, encoding="utf-8")
    summary = core_pipeline.snelclean_stop(log)
    assert summary["stop"] == "Diverged"
    assert summary["components"] == run["components"]


def _offset_sky(ms, cell):
    """Three points far from the centre of a 128-pixel image of `cell` arcsec."""
    with core_ms_write.open_table(ms / "SPECTRAL_WINDOW") as t:
        freq = t.getcol("CHAN_FREQ")[0]
    vis = 0
    with core_ms_write.open_table(ms, readonly=False) as t:
        u, v, w = t.getcol("UVW").T
        for a, b, flux in ((-44.8, 38.4, 1), (38.4, -48.64, 0.6), (12.8, 51.2, 0.4)):
            x, y = np.deg2rad(np.array([a, b]) * cell / 3600)
            path = u * x - v * y - w * (np.sqrt(1 - x * x - y * y) - 1)
            vis = vis + flux * np.exp(-2j * np.pi * path[:, None] * freq / 299792458)
        data = t.getcol("DATA")
        data[..., 0] = data[..., 3] = vis
        t.putcol("DATA", data)


WIDE = [
    "-size", 128, 128, "-weight", "briggs", 0, "-niter", 4000, "-mgain", 0.5,
    "-abs-threshold", 0.005, "-no-update-model-required", "-j", 2,
]  # fmt: skip


@pytest.mark.parametrize(
    "options, place",
    [
        ("", ""),
        ("-fast-subminor", ""),
        ("-multiscale -multiscale-scales 0", ""),
        ("-channels-out 2", r", channel \d \(2 of 2 groups affected\)"),
        ("-channels-out 2 -join-channels", ""),
        ("-pol I,Q", r", polarization group \[0\] \(1 of 2 groups affected\)"),
        ("-no-wgridding", None),
        ("-mgain 0.1", None),
    ],
)
def test_a_cycle_that_loses_its_gain_is_warned_about(tmp_path, options, place):
    # Issue #678: the misfit falls in every cycle and the run ends normally.
    # Without the w-term, or with shallow cycles, nothing is lost.
    ms = g8.tiny_ms(tmp_path / "tiny.ms")
    _offset_sky(ms, 20)
    argv = [g8.script(), "-name", tmp_path / "img", *WIDE, "-scale", "20asec"]
    done = g8.run([*argv, *options.split(), ms])
    assert done.returncode == 0, done.stderr
    report = json.loads((tmp_path / "img-report.json").read_text(encoding="utf-8"))
    runs = report.get("runs") or [report.get("run")]
    if runs == [None]:
        runs = [c["run"] for c in report["channels"]]
    lost = [[c["lost_share"] or 0 for c in run["cycles"]] for run in runs]
    over = [
        sum(x > run["lost_share_limit"] for x in shares)
        for run, shares in zip(runs, lost, strict=True)
    ]
    assert [run["major_cycles_over_lost_share"] for run in runs] == over
    assert not any(run["ascending_major_cycles"] for run in runs)
    said = [t for t in done.stderr.splitlines() if t.startswith("warning: ")]
    if place is None:
        assert not said and not any(over)
        return
    worst = max(x for shares in lost for x in shares)
    cycle = next(shares.index(worst) for shares in lost if worst in shares)
    assert len(said) == 1 and re.fullmatch(
        rf"warning: snelclean lost {100 * worst:.0f} % of the predicted misfit "
        rf"decrease in report cycle {cycle}{place}: source fluxes can be wrong\. "
        r".* \(#678\)",
        said[0],
    ), said


@pytest.mark.parametrize(
    "cell, options, text",
    [
        (240, "", "left a misfit too large to measure"),
        (40, "", "raised the misfit instead of lowering it"),
        (20, "-single -gain 1e-20 -niter 1", "did not lower the misfit"),
    ],
)
def test_the_warning_says_what_the_misfit_did(tmp_path, cell, options, text):
    ms = g8.tiny_ms(tmp_path / "tiny.ms")
    _offset_sky(ms, cell)
    argv = [g8.script(), "-name", tmp_path / "img", *WIDE, "-scale", f"{cell}asec"]
    done = g8.run([*argv, *options.split(), ms])
    assert done.returncode == 0, done.stderr
    assert f"warning: snelclean {text} in report cycle" in done.stderr
    report = json.loads((tmp_path / "img-report.json").read_text(encoding="utf-8"))
    cycles = report["run"]["cycles"]
    over = [c for c in cycles if c["over_lost_share"]]
    assert len(over) == report["run"]["major_cycles_over_lost_share"] > 0
    assert (over[0]["lost_share"] is None) == (cell == 240)


@pytest.mark.parametrize("rule", ["-minor-to-threshold", "-stale-rule 1"])
def test_the_advice_fits_the_cycle_rule(tmp_path, rule):
    ms = g8.tiny_ms(tmp_path / "tiny.ms")
    _offset_sky(ms, 20)
    argv = [g8.script(), "-name", tmp_path / "img", *WIDE, "-scale", "20asec"]
    i = argv.index("-mgain")
    del argv[i : i + 2]
    done = g8.run([*argv, *rule.split(), ms])
    assert done.returncode == 0, done.stderr
    assert "A smaller -mgain" not in done.stderr
    assert "use -mgain in place of the cycle rule given." in done.stderr


@pytest.mark.parametrize("masked", [False, True])
def test_the_advice_adds_a_mask_where_there_is_none(tmp_path, masked):
    ms = g8.tiny_ms(tmp_path / "tiny.ms")
    _offset_sky(ms, 20)
    argv = [g8.script(), "-name", tmp_path / "img", *WIDE, "-scale", "20asec"]
    done = g8.run([*argv, *(["-abs-auto-mask", 0.1] if masked else []), ms])
    assert done.returncode == 0, done.stderr
    (said,) = [
        x for x in done.stderr.splitlines() if x.startswith("warning: snelclean")
    ]
    assert "A smaller -mgain makes the cycles shallower" in said
    assert ("a mask, such as -auto-mask 5 together with -mgain:" in said) is not masked
    assert said.endswith(" (#678)")


@pytest.mark.parametrize("options", ["", "-channels-out 2", "-multiscale", "-pol I,Q"])
def test_a_warning_nobody_reads_does_not_stop_the_run(tmp_path, options):
    ms = g8.tiny_ms(tmp_path / "tiny.ms")
    _offset_sky(ms, 20)
    outputs = []
    for name in ("read", "closed"):
        argv = [g8.script(), "-name", tmp_path / name, *WIDE, "-scale", "20asec"]
        argv.remove("-no-update-model-required")
        update = (
            "-no-update-model-required"
            if "-pol" in options
            else "-update-model-required"
        )
        argv += [*options.split(), update, ms]
        with core_ms_write.open_table(ms, readonly=False) as t:
            if "MODEL_DATA" in t.colnames():
                t.putcol("MODEL_DATA", 0 * t.getcol("MODEL_DATA"))
        if name == "read":
            done = g8.run(argv)
            assert "warning: snelclean" in done.stderr
        else:
            reader, writer = os.pipe()
            os.close(reader)
            try:
                done = subprocess.run(
                    [str(a) for a in argv],
                    check=False,
                    stdout=subprocess.DEVNULL,
                    stderr=writer,
                )
            finally:
                os.close(writer)
        assert done.returncode == 0
        with core_ms_write.open_table(ms) as t:
            written = "MODEL_DATA" in t.colnames()
            model = t.getcol("MODEL_DATA").tobytes() if written else None
        assert written == ("-pol" not in options)
        files = {p.name.removeprefix(name) for p in tmp_path.glob(f"{name}-*")}
        outputs.append((files, model))
    assert outputs[0] == outputs[1]
    assert "-report.json" in outputs[0][0]


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("options", ["", "-pol I,Q", "-pol I,Q -join-polarizations"])
def test_a_line_cube_names_the_output_plane(tmp_path, options, reverse):
    """Only one channel holds the sky that loses its cycles; its plane is the
    one snelclean's image of that channel ends up in, also when the frequencies
    descend, where snelclean sorts the channels first."""
    ms = g8.tiny_ms(tmp_path / "tiny.ms")
    _offset_sky(ms, 20)
    if reverse:
        with core_ms_write.open_table(ms / "SPECTRAL_WINDOW", readonly=False) as t:
            t.putcol("CHAN_FREQ", t.getcol("CHAN_FREQ")[:, ::-1])
    with core_ms_write.open_table(ms, readonly=False) as t:
        data = t.getcol("DATA")
        data[:, [c for c in range(data.shape[1]) if c != 2]] *= 1e-6
        t.putcol("DATA", data)
        nchan = data.shape[1]
    given = [o for o in WIDE if o not in ("-j", 2)] + ["-scale", "20asec"]
    said = []
    line_image.run(
        ms, tmp_path / "c", given + options.split(), (1, nchan - 1), 2, log=said.append
    )
    bright = nchan - 4 if reverse else 1
    if not options:  # line image keeps the files of Stokes I only
        files = [tmp_path / f"c-{k:04d}-model.fits" for k in range(nchan - 2)]
        assert np.argmax([abs(fits.getdata(f)).max() for f in files]) == bright
    said = [t for t in said if t.startswith("warning: snelclean ")]
    assert len(said) == 1 and said[0].endswith(f"(#678); output plane {bright}")
    assert "channel" not in said[0] and "polarization" not in said[0]


def test_a_line_cube_without_a_report_names_the_batch(tmp_path):
    assert line_image._affected(tmp_path / "none.json", 3) == [0, 1, 2]


def test_a_line_cube_names_the_planes_of_each_warning(tmp_path):
    """Three warnings of one batch are for three different planes (#678)."""

    def run(stop, lost=0, rejected=None):
        r = {"stop": stop, "major_cycles_over_lost_share": lost}
        return r if rejected is None else r | {"rejected": {"major_cycles": rejected}}

    runs = [
        run("Threshold", rejected=1),
        run("MajorCycles", rejected=2),
        run("Threshold", lost=1, rejected=0),
        run("Diverged", rejected=3),
        run("MajorCycles", rejected=0),
        run("MajorCycles"),
    ]
    channels = [{"index": k, "run": r} for k, r in enumerate(runs)]
    report = tmp_path / "report.json"
    report.write_text(json.dumps({"run": None, "channels": channels}), encoding="utf-8")
    for line, planes in [
        ("warning: snelclean lost 36 % of the predicted misfit decrease", [2]),
        ("warning: snelclean ended on -nmiter 9 in 1 of 6 groups after", [1]),
        ("warning: snelclean Diverged in report cycle 3, channel 3: it", [3]),
        ("warning: snelclean multiscale Diverged in report cycle 3, chan", [3]),
    ]:
        assert line_image._affected(report, 6, line) == planes


@pytest.mark.parametrize(
    "options",
    [
        "",
        "-abs-auto-mask 0.1",
        "-fast-subminor",
        "-fast-subminor -abs-auto-mask 0.1",
        "-multiscale -multiscale-scales 0",
        "-multiscale -multiscale-scales 0,4 -abs-auto-mask 0.1",
        "-channels-out 2",
        "-channels-out 2 -join-channels",
        "-channels-out 2 -join-channels -multiscale -multiscale-scales 0",
        "-pol I,Q -join-polarizations",
    ],
)
def test_a_lost_cycle_is_repeated_shallower(tmp_path, options):
    """`-repeat-lost-cycles` (#678): every kept cycle meets the limit,
    and the report's totals are those of the kept cycles."""
    ms = g8.tiny_ms(tmp_path / "tiny.ms")
    _offset_sky(ms, 20)
    argv = [g8.script(), "-name", tmp_path / "img", *WIDE, "-scale", "20asec"]
    argv += ["-mgain", 0.95, "-nmiter", 100, "-repeat-lost-cycles"]
    done = g8.run([*argv, *options.split(), ms])
    assert done.returncode == 0, done.stderr
    assert "warning: snelclean" not in done.stderr
    report = json.loads((tmp_path / "img-report.json").read_text(encoding="utf-8"))
    runs = report.get("runs") or [report.get("run")]
    if runs == [None]:
        runs = [c["run"] for c in report["channels"]]
    for run in runs:
        rejected, kept = run["rejected"]["cycles"], run["cycles"]
        assert rejected and run["rejected"]["major_cycles"] == len(rejected)
        assert run["rejected"]["components"] == sum(c["components"] for c in rejected)
        assert run["major_cycles"] == len(kept)
        assert run["resyncs"]["total"] == sum(c["resyncs"]["total"] for c in kept)
        # The loops over a subset, the default with -mgain, have their own
        # limit with an automatic mask.
        fast_masked = "-multiscale" not in options and "-abs-auto-mask" in options
        limit = 0.06 if fast_masked else 0.1
        assert run["lost_share_limit"] == limit
        assert all(c["lost_share"] > limit for c in rejected)
        assert all((c["lost_share"] or 0) <= limit for c in kept)
        assert sum(c["components"] for c in kept) == run["components"]
        assert run["stop"] == "Threshold" and run["major_cycles_over_lost_share"] == 0
    # The same run without it goes wrong.
    done = g8.run([*argv, *options.split(), "-no-repeat-lost-cycles", ms])
    report = json.loads((tmp_path / "img-report.json").read_text(encoding="utf-8"))
    worse = report.get("runs") or [report.get("run")]
    if worse == [None]:
        worse = [c["run"] for c in report["channels"]]
    assert "warning: snelclean" in done.stderr
    assert "rejected" not in json.dumps(worse)
    for run, bad in zip(runs, worse, strict=True):
        assert run["q_final_over_q0"] < 0.03
        assert run["q_final_over_q0"] < bad["q_final_over_q0"]


def test_lost_cycles_repeat_inside_each_channels_own_mask(tmp_path):
    """`-repeat-lost-cycles` with a mask plane per output channel (#678, #210):
    each channel repeats its own cycles inside its own plane, as when it is
    imaged alone."""
    ms = g8.tiny_ms(tmp_path / "tiny.ms")
    _offset_sky(ms, 20)
    boxes = [(102, 19), (15, 102), (115, 77)]
    mask = np.zeros((2, 128, 128), np.float32)
    for k, sources in enumerate((boxes, boxes[:2])):
        for y, x in sources:
            mask[k, y - 4 : y + 5, x - 4 : x + 5] = 1

    def run(name, planes, *options):
        path = tmp_path / f"{name}-mask.fits"
        line_image._write_planes(fits.Header(), planes, path)
        argv = [g8.script(), "-name", tmp_path / name, *WIDE, "-scale", "20asec"]
        argv += ["-mgain", 0.95, "-nmiter", 100, "-repeat-lost-cycles"]
        done = g8.run([*argv, "-fits-mask", path, *options, ms])
        assert done.returncode == 0, done.stderr
        text = (tmp_path / f"{name}-report.json").read_text(encoding="utf-8")
        return json.loads(text)

    both = run("both", mask, "-channels-out", 2)["channels"]
    for k in range(2):
        alone = run(f"c{k}", mask[k : k + 1], "-channel-range", 4 * k, 4 * k + 4)
        got, want = both[k]["run"], alone["run"]
        assert got["rejected"]["cycles"]
        for key in ("major_cycles", "components", "stop", "q_final_over_q0"):
            assert got[key] == want[key], key
        assert got["rejected"]["major_cycles"] == want["rejected"]["major_cycles"]
        for kind in ("model", "residual", "image"):
            a = fits.getdata(tmp_path / f"both-{k:04d}-{kind}.fits")
            b = fits.getdata(tmp_path / f"c{k}-{kind}.fits")
            assert a.tobytes() == b.tobytes(), (k, kind)
        model = np.squeeze(fits.getdata(tmp_path / f"both-{k:04d}-model.fits"))
        assert np.any(model) and not np.any(model[mask[k] == 0])


def test_joined_channels_use_the_masked_limit_before_the_mask(tmp_path):
    """A loss of 9 % in a cycle that still makes the mask: over the 6 % of the
    masked fast loops, under the 10 % of the others (#678)."""
    ms = g8.tiny_ms(tmp_path / "tiny.ms")
    _offset_sky(ms, 20)
    argv = [g8.script(), "-name", tmp_path / "img", *WIDE, "-scale", "20asec"]
    argv += ["-channels-out", 2, "-join-channels", "-mgain", 0.35]

    def run(*options):
        done = g8.run([*argv, "-abs-auto-mask", 0.2, *options, ms])
        assert done.returncode == 0, done.stderr
        read = [
            json.loads((tmp_path / f"img-{name}.json").read_text(encoding="utf-8"))
            for name in ("report", "mask")
        ]
        (auto,) = read[1]["auto"]
        return done.stderr, read[0]["run"], auto

    # Cycle 2 loses it, cycle 3 finishes the mask and later ones use it.
    said, off, auto = run()
    assert off["lost_share_limit"] == 0.06 and off["major_cycles_over_lost_share"] == 1
    assert [c["index"] for c in off["cycles"] if c["over_lost_share"]] == [1]
    assert 0.06 < off["cycles"][1]["lost_share"] < 0.1
    assert "lost 9 % of the predicted misfit decrease in report cycle 1" in said
    assert auto["finishing_iteration"] == 3 and auto["masked_picks"] > 0

    said, on, auto = run("-repeat-lost-cycles")
    assert "warning: snelclean" not in said
    assert on["lost_share_limit"] == 0.06 and on["major_cycles_over_lost_share"] == 0
    rejected = on["rejected"]["cycles"]
    assert rejected[0]["lost_share"] == off["cycles"][1]["lost_share"]
    assert all(0.06 < c["lost_share"] < 0.1 for c in rejected)
    assert all(c["index"] < auto["finishing_iteration"] for c in rejected)
    assert all((c["lost_share"] or 0) <= 0.06 for c in on["cycles"])
    # The kept cycles go on into the mask, with the numbering of the report.
    phases = [c["phase2"] for c in auto["cycles"]]
    assert phases == sorted(phases) and phases[-1]
    assert len(phases) == len(on["cycles"]) and on["stop"] == "Threshold"
    assert auto["masked_picks"] > 0


@pytest.mark.parametrize(
    "options",
    [
        "",
        "-abs-auto-mask 0.1",
        "-channels-out 2",
        "-channels-out 2 -join-channels -abs-auto-mask 0.1",
    ],
)
def test_a_repeat_needs_enough_major_cycles(tmp_path, options):
    """A cycle taken back counts for `-nmiter`. Up to 8 the option changes no
    image, `-nmiter 1` included; from 9 on it warns when they run out (#678)."""
    ms = g8.tiny_ms(tmp_path / "tiny.ms")
    _offset_sky(ms, 20)
    argv = [g8.script(), *WIDE, "-scale", "20asec", "-mgain", 0.95, *options.split()]

    def run(name, nmiter, *more):
        done = g8.run([*argv, "-name", tmp_path / name, "-nmiter", nmiter, *more, ms])
        assert done.returncode == 0, done.stderr
        images = {
            path.name.removeprefix(name): fits.getdata(path, memmap=False)
            for path in sorted(tmp_path.glob(f"{name}-*.fits"))
        }
        assert any("model" in key for key in images)
        return done.stderr, images

    needs = "-repeat-lost-cycles needs -nmiter 9 or more"
    ended = "snelclean ended on -nmiter 9"
    for nmiter in (1, 8):
        said, off = run("off", nmiter)
        assert "warning: snelclean" in said and "-repeat-lost" not in said
        said, on = run("on", nmiter, "-repeat-lost-cycles")
        assert needs in said and ended not in said
        assert on.keys() == off.keys()
        for key, image in on.items():
            assert image.tobytes() == off[key].tobytes(), key
            assert "model" not in key or image.any()
    said, _ = run("on", 9, "-repeat-lost-cycles", "-threshold", 1e-9)
    assert ended in said and needs not in said
    separate = "-channels-out" in options and "-join-channels" not in options
    groups = " in 2 of 2 groups" if separate else ""
    assert f"{ended}{groups} after taking back major cycles" in said


def test_a_cycle_is_taken_back_with_8_left_and_kept_with_7(tmp_path):
    """The second cycle loses 9 % and the limit is 6 %: `-nmiter 10` leaves 8
    after it, `-nmiter 9` leaves 7 (#678)."""
    ms = g8.tiny_ms(tmp_path / "tiny.ms")
    _offset_sky(ms, 20)
    argv = [g8.script(), *WIDE, "-scale", "20asec", "-channels-out", 2]
    argv += ["-join-channels", "-mgain", 0.35, "-abs-auto-mask", 0.2]

    def run(name, nmiter, *more):
        done = g8.run([*argv, "-name", tmp_path / name, "-nmiter", nmiter, *more, ms])
        assert done.returncode == 0, done.stderr
        report = tmp_path / f"{name}-report.json"
        return done.stderr, json.loads(report.read_text(encoding="utf-8"))["run"]

    def images(name):
        return [
            fits.getdata(p).tobytes() for p in sorted(tmp_path.glob(f"{name}-*.fits"))
        ]

    option = "-repeat-lost-cycles"
    said, seven = run("seven", 9, option)
    assert seven["rejected"]["major_cycles"] == 0
    assert seven["cycles"][1]["over_lost_share"]
    assert "lost 9 % of the predicted misfit decrease in report cycle 1" in said
    off, _ = run("off", 9)
    assert said == off and images("seven") == images("off") != []
    _, eight = run("eight", 10, option)
    assert [c["index"] for c in eight["rejected"]["cycles"]] == [1]
    assert not eight["cycles"][1]["over_lost_share"]


@pytest.mark.parametrize(
    "options, what",
    [
        ("", "it did not lower the misfit"),
        (
            "-multiscale -multiscale-scales 0 -multiscale-gain 1 -gain 1.9 -mgain 0.99",
            "its minor loop ran away",
        ),
    ],
)
def test_a_last_bad_cycle_says_it_was_not_repeated(tmp_path, options, what):
    ms = g8.tiny_ms(tmp_path / "tiny.ms")
    _offset_sky(ms, 240)
    argv = [g8.script(), "-name", tmp_path / "img", *WIDE, "-scale", "240asec"]
    done = g8.run([*argv, "-nmiter", 9, "-repeat-lost-cycles", *options.split(), ms])
    assert done.returncode == 0, done.stderr
    run = json.loads((tmp_path / "img-report.json").read_text(encoding="utf-8"))["run"]
    last = len(run["cycles"])
    assert run["stop"] == "Diverged"
    assert [c["index"] for c in run["rejected"]["cycles"]].count(last) == 1
    (line,) = (s for s in done.stderr.splitlines() if "Diverged" in s)
    assert line == (
        f"warning: snelclean Diverged in report cycle {last}: {what} "
        "and no major cycle was left to repeat it; the model is that of the last good "
        "cycle (#678)"
    )


def test_a_short_run_needs_no_memory_for_the_repeat(tmp_path):
    """The option does nothing up to `-nmiter 8`, so -memory-limit must not
    count its copies there (#678)."""
    ms = g8.tiny_ms(tmp_path / "tiny.ms")
    argv = [g8.script(), "-name", tmp_path / "img", *WIDE, "-scale", "20asec"]
    argv += ["-channels-out", 2, "-join-channels", "-multiscale", "-memory-limit", 8]
    argv += ["-abs-auto-mask", 0.1]

    def loop_bytes(nmiter, *more):
        done = g8.run([*argv, "-nmiter", nmiter, *more, ms])
        assert done.returncode == 0, done.stderr
        report = json.loads((tmp_path / "img-report.json").read_text(encoding="utf-8"))
        found = report["memory_estimate"]
        phases = {p["phase"]: p["bytes"] for p in found["phases"]}
        # The process itself differs a little from run to run.
        return phases["multiscale cycles"] - found["inputs"]["resident"]

    option = "-repeat-lost-cycles"
    assert loop_bytes(8, option) == loop_bytes(8) < loop_bytes(9, option)


def test_repeats_hold_on_a_field_far_too_wide(tmp_path):
    """Where the default overflows, and the peak hardly falls in a cycle."""
    ms = g8.tiny_ms(tmp_path / "tiny.ms")
    _offset_sky(ms, 240)
    argv = [g8.script(), "-name", tmp_path / "img", *WIDE, "-scale", "240asec"]
    done = g8.run([*argv, "-nmiter", 40, "-repeat-lost-cycles", ms])
    assert done.returncode == 0, done.stderr
    report = json.loads((tmp_path / "img-report.json").read_text(encoding="utf-8"))
    assert report["run"]["stop"] == "MajorCycles"
    assert report["run"]["q_final_over_q0"] < 0.2


def test_the_pipeline_repeats_snelcleans_warning(tmp_path):
    log = tmp_path / "snelclean.log"
    text = "warning: snelclean lost 36 % of the predicted misfit decrease"
    log.write_text(
        f"warning: something else\nstop Threshold\n{text}\n", encoding="utf-8"
    )
    said = []
    found = core_pipeline._snelclean_warnings(log, "image: field A", said.append)
    assert found == [f"image: field A: {text.removeprefix('warning: ')}"]
    assert said == [f"snel: warning: {found[0]}"]
