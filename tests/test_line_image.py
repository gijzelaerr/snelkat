# SPDX-License-Identifier: MIT
"""Step L8 (#208, #210): `snel line image`: a cube made in channel
batches equals one-channel snelclean runs byte for byte, and a mask cube
gives each channel the one-channel run with its own plane."""

import importlib.util
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from snel import core_cli, core_ms_write, line_image

fits = pytest.importorskip("astropy.io.fits")
pytestmark = pytest.mark.skipif(
    not core_ms_write.has_creator(), reason="extension built without the table writer"
)
ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "g8", ROOT / "tests/test_g8_snelclean.py"
)
g8 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(g8)
OPTS = [
    "-size", "64", "64", "-scale", "8asec", "-weight", "briggs", "0",
    "-niter", "50", "-gain", "0.1", "-mgain", "0.8", "-auto-threshold", "0.5",
    "-data-column", "DATA", "-no-update-model-required", "-j", "1",
]  # fmt: skip


def one_channel(ms, name, c, extra=()):
    done = subprocess.run(
        [sys.executable, "-m", "snel.snelclean", "-name", str(name),
         "-channel-range", str(c), str(c + 1), *OPTS, *map(str, extra), str(ms)],
        capture_output=True, text=True, check=False,
    )  # fmt: skip
    assert done.returncode == 0, done.stderr[-2000:]


def test_batches_equal_one_channel_runs(tmp_path):
    ms = g8.tiny_ms(tmp_path / "x.ms")
    out = line_image.run(ms, tmp_path / "cube" / "c", OPTS, channels=(1, 6), batch=2)
    assert out["planes"] == 5 and out["batches"] == 3
    for k, c in enumerate(range(1, 6)):
        one_channel(ms, tmp_path / f"s{c}", c)
        for kind in line_image.KINDS:
            got = fits.getdata(tmp_path / "cube" / f"c-{k:04d}-{kind}.fits")
            want = fits.getdata(tmp_path / f"s{c}-{kind}.fits")
            assert got.tobytes() == want.tobytes(), (c, kind)
    assert not list((tmp_path / "cube").glob("*MFS*"))
    assert not list((tmp_path / "cube").glob("snel-line-image-*"))


def test_a_mask_cube_gives_each_channel_its_plane(tmp_path):
    ms = g8.tiny_ms(tmp_path / "x.ms")
    h = fits.Header()
    h["CTYPE3"], h["CRVAL3"], h["CDELT3"], h["CRPIX3"] = "FREQ", 1.28e9, 2e5, 1.0
    mask = np.zeros((3, 64, 64), np.float32)
    mask[0, 30:34, 30:34] = 1  # the source at the centre
    mask[1, 0:4, 0:4] = 1  # a corner: nothing cleaned there
    mask[2, 28:36, 28:36] = 1
    fits.PrimaryHDU(mask, h).writeto(tmp_path / "m.fits")
    out = line_image.run(ms, tmp_path / "c", OPTS, channels=(2, 5), batch=8,
                         mask=tmp_path / "m.fits")  # fmt: skip
    assert out["batches"] == 1  # one snelclean run, a plane per channel
    for k, c in enumerate(range(2, 5)):
        plane = tmp_path / f"p{k}.fits"
        line_image._write_planes(h, mask[k : k + 1], plane)
        one_channel(ms, tmp_path / f"s{c}", c, ["-fits-mask", plane])
        for kind in ("model", "residual", "image"):
            got = fits.getdata(tmp_path / f"c-{k:04d}-{kind}.fits")
            want = fits.getdata(tmp_path / f"s{c}-{kind}.fits")
            assert got.tobytes() == want.tobytes(), (c, kind)
    model = np.squeeze(fits.getdata(tmp_path / "c-0001-model.fits"))
    assert np.count_nonzero(model[4:, 4:]) == 0  # cleaned only in its corner
    with pytest.raises(line_image.LineImageError, match="one mask plane per channel"):
        line_image.run(
            ms, tmp_path / "d", OPTS, channels=(0, 4), mask=tmp_path / "m.fits"
        )


@pytest.mark.parametrize("masked", [False, True])
def test_mf_weighting_never_depends_on_the_batch(tmp_path, masked):
    """Issue #709: `-mf-weighting` shares one weight grid among the channels of
    a snelclean run. `line image` gives the images of one run on all channels,
    as WSClean, or refuses."""
    ms = g8.tiny_ms(tmp_path / "x.ms")
    mask = np.zeros((3, 64, 64), np.float32)
    mask[:, 28:36, 28:36] = 1
    line_image._write_planes(fits.Header(), mask, tmp_path / "m.fits")
    cube = tmp_path / "m.fits" if masked else None

    def images(name, batch, *extra):
        out = line_image.run(ms, tmp_path / name, [*OPTS, *extra], channels=(2, 5),
                             batch=batch, mask=cube)  # fmt: skip
        return out["batches"], [
            fits.getdata(tmp_path / f"{name}-{k:04d}-{kind}.fits").tobytes()
            for k in range(3)
            for kind in line_image.KINDS
        ]

    for batch in (1, 2):
        with pytest.raises(line_image.LineImageError, match="depend on the batch"):
            images("r", batch, "-mf-weighting")
    done = subprocess.run(
        [sys.executable, "-m", "snel.snelclean", "-name", str(tmp_path / "g"),
         "-channel-range", "2", "5", "-channels-out", "3", *OPTS, "-mf-weighting",
         *(["-fits-mask", str(cube)] if masked else []), str(ms)],
        capture_output=True, text=True, check=False,
    )  # fmt: skip
    assert done.returncode == 0, done.stderr[-2000:]
    want = [
        fits.getdata(tmp_path / f"g-{k:04d}-{kind}.fits").tobytes()
        for k in range(3)
        for kind in line_image.KINDS
    ]
    assert images("s", 3, "-mf-weighting") == (1, want)
    assert images("t", 8, "-mf-weighting") == (1, want)
    # Turned off again, and by default: weights per channel, any batch.
    default = images("d", 3)[1]
    assert default != want
    assert images("e", 2, "-mf-weighting", "-no-mf-weighting") == (2, default)


def test_mf_weighting_and_an_empty_channel(tmp_path):
    """An empty channel at the end leaves one run; one between others would
    make two weight grids (#709)."""
    ms = g8.tiny_ms(tmp_path / "x.ms")
    with core_ms_write.open_table(ms, readonly=False) as t:
        flag = t.getcol("FLAG")
        flag[:, 3] = True
        t.putcol("FLAG", flag)
    opts = [*OPTS, "-mf-weighting"]
    out = line_image.run(ms, tmp_path / "a", opts, channels=(3, 6), batch=3)
    assert out["empty"] == [0]
    line_image.run(ms, tmp_path / "b", opts, channels=(4, 6), batch=2)
    for k in range(2):
        a = fits.getdata(tmp_path / f"a-{k + 1:04d}-image.fits")
        assert a.tobytes() == fits.getdata(tmp_path / f"b-{k:04d}-image.fits").tobytes()
    with pytest.raises(line_image.LineImageError, match="channel 3 has no weighted"):
        line_image.run(ms, tmp_path / "c", opts, channels=(2, 6), batch=4)


def _empty_channels(ms, channels):
    with core_ms_write.open_table(ms, readonly=False) as t:
        flag = t.getcol("FLAG")
        flag[:, channels] = True
        t.putcol("FLAG", flag)


@pytest.mark.parametrize("gone", [[3, 4, 5], [1, 2, 3], [1, 4, 5]])
def test_mf_weighting_and_several_empty_end_channels(tmp_path, gone):
    """Empty channels next to each other at an end of the cube split nothing:
    the images are those of a run on the channels with weight (#709)."""
    ms = g8.tiny_ms(tmp_path / "x.ms")
    _empty_channels(ms, gone)
    good = [c for c in range(1, 6) if c not in gone]
    opts = [*OPTS, "-mf-weighting"]
    out = line_image.run(ms, tmp_path / "a", opts, channels=(1, 6), batch=5)
    assert out["empty"] == [c - 1 for c in gone]
    part = (good[0], good[-1] + 1)
    line_image.run(ms, tmp_path / "b", opts, channels=part, batch=5)
    for k, c in enumerate(good):
        a = fits.getdata(tmp_path / f"a-{c - 1:04d}-image.fits")
        assert a.tobytes() == fits.getdata(tmp_path / f"b-{k:04d}-image.fits").tobytes()


def test_mf_weighting_is_refused_before_the_ms_changes(tmp_path):
    """An empty channel between others is found before any run writes
    MODEL_DATA (#709); `check_empty` says so too."""
    ms = g8.tiny_ms(tmp_path / "x.ms")
    _empty_channels(ms, [3])
    opts = [*OPTS, "-niter", "20", "-update-model-required", "-mf-weighting"]
    with pytest.raises(line_image.LineImageError, match="channel 3 has no weighted"):
        line_image.run(ms, tmp_path / "c", opts, channels=(1, 6), batch=5)
    with core_ms_write.open_table(ms) as t:
        assert "MODEL_DATA" not in t.colnames()
    with pytest.raises(line_image.LineImageError, match="channel 3 has no weighted"):
        line_image.check_empty(ms, opts, (1, 6), tmp_path)
    for channels in [(3, 6), (0, 4), (4, 6), (4, 5)]:
        line_image.check_empty(ms, opts, channels, tmp_path)
    with pytest.raises(line_image.LineImageError, match="no channel has weighted"):
        line_image.check_empty(ms, opts, (3, 4), tmp_path)
    with core_ms_write.open_table(ms) as t:
        assert "MODEL_DATA" not in t.colnames()
    assert not list(tmp_path.glob("snel-line-image-*"))


def _flag_xx(ms, channel):
    with core_ms_write.open_table(ms, readonly=False) as t:
        flag = t.getcol("FLAG")
        flag[:, channel, 0] = True
        t.putcol("FLAG", flag)


def test_mf_weighting_counts_the_samples_that_snelclean_images(tmp_path):
    """Stokes I needs both parallel hands: a channel with only XX flagged is
    empty, but not for `-pol YY` (#709, second review)."""
    ms = g8.tiny_ms(tmp_path / "x.ms")
    _flag_xx(ms, 5)
    opts = [*OPTS, "-mf-weighting"]
    _empty_channels(ms, [4])
    # Channels 4 and 5 are empty at the end of 2~5: nothing is split.
    line_image.check_empty(ms, opts, (2, 6), tmp_path)
    out = line_image.run(ms, tmp_path / "a", opts, channels=(2, 6), batch=4)
    assert out["empty"] == [2, 3]
    line_image.run(ms, tmp_path / "b", opts, channels=(2, 4), batch=2)
    for k in range(2):
        a = fits.getdata(tmp_path / f"a-{k:04d}-image.fits")
        assert a.tobytes() == fits.getdata(tmp_path / f"b-{k:04d}-image.fits").tobytes()
    # In YY channel 5 has weight, so channel 4 lies between others.
    with pytest.raises(line_image.LineImageError, match="channel 4 has no weighted"):
        line_image.check_empty(ms, [*opts, "-pol", "YY"], (2, 6), tmp_path)
    # Only XX flagged on a channel between others: empty in Stokes I.
    _flag_xx(ms, 2)
    with pytest.raises(line_image.LineImageError, match="channel 2 has no weighted"):
        line_image.check_empty(ms, opts, (1, 4), tmp_path)
    line_image.check_empty(ms, [*opts, "-pol", "YY"], (1, 4), tmp_path)


def test_a_stokes_cube_is_no_channel_mask(tmp_path):
    """Four Stokes planes for four channels: refused, by both commands."""
    ms = g8.tiny_ms(tmp_path / "x.ms")
    h = fits.Header()
    h["CTYPE3"] = "STOKES"
    mask = tmp_path / "iquv.fits"
    fits.PrimaryHDU(np.ones((4, 64, 64), np.float32), h).writeto(mask)
    with pytest.raises(line_image.LineImageError, match="STOKES"):
        line_image.run(ms, tmp_path / "c", OPTS, channels=(0, 4), mask=mask)
    done = subprocess.run(
        [sys.executable, "-m", "snel.snelclean", "-name", str(tmp_path / "d"), *OPTS,
         "-channel-range", "0", "4", "-channels-out", "4", "-fits-mask", str(mask),
         str(ms)],
        capture_output=True, text=True, check=False,
    )  # fmt: skip
    assert done.returncode != 0
    assert "STOKES" in done.stderr and "ascending frequency" in done.stderr


@pytest.mark.parametrize(
    ("cards", "flipped"),
    [
        ({"CTYPE3": "FREQ", "CDELT3": 1e5}, False),
        ({"CTYPE3": "FREQ", "CDELT3": -1e5}, True),
        ({"CTYPE3": "FREQ", "CDELT3": 1e5, "PC3_3": -1.0}, True),
        ({"CTYPE3": "FREQ", "CDELT3": -1e5, "PC3_3": -1.0}, False),
        ({"CTYPE3": "FREQ", "CD3_3": -1e5}, True),
        ({"CTYPE3": "VRAD", "CD3_3": 5e3}, True),
        ({"CTYPE3": "FREQ", "CDELT3": 1e5, "PC3_1": 0.1}, None),
        ({"CTYPE3": "FREQ", "CDELT3": 1e5, "CROTA3": 180.0}, None),
        ({"CTYPE3": "FREQ-TAB", "CDELT3": 1e5}, None),
    ],
)
def test_the_mask_axis_direction_from_every_card(tmp_path, cards, flipped):
    """The planes snelclean gets ascend in frequency, whichever card turns the
    axis; the written cube says so and nothing else (review of PR 706)."""
    planes = np.arange(3, dtype=np.float32)[:, None, None] * np.ones((1, 4, 4), "f4")
    path = tmp_path / "m.fits"
    fits.PrimaryHDU(planes, fits.Header(cards)).writeto(path)
    if flipped is None:
        with pytest.raises(line_image.LineImageError, match="direction"):
            line_image._mask_planes(path, 3)
        return
    header, got = line_image._mask_planes(path, 3)
    assert list(got[:, 0, 0]) == ([2, 1, 0] if flipped else [0, 1, 2])
    line_image._write_planes(header, got, tmp_path / "w.fits")
    h = fits.getheader(tmp_path / "w.fits")
    assert h["CTYPE3"] == "FREQ"
    assert not {"CDELT3", "PC3_3", "CD3_3", "CROTA3"} & set(h)


def test_one_channel_takes_a_mask_with_stokes_before_frequency(tmp_path):
    ms = g8.tiny_ms(tmp_path / "x.ms")
    h = fits.Header({"CTYPE3": "STOKES", "CTYPE4": "FREQ"})
    mask = np.zeros((1, 1, 64, 64), np.float32)
    mask[..., 30:34, 30:34] = 1
    fits.PrimaryHDU(mask, h).writeto(tmp_path / "m.fits")
    out = line_image.run(
        ms, tmp_path / "c", OPTS, channels=(2, 3), mask=tmp_path / "m.fits"
    )
    assert out["planes"] == 1
    model = np.squeeze(fits.getdata(tmp_path / "c-0000-model.fits"))
    assert np.any(model) and not np.any(model[mask[0, 0] == 0])


@pytest.mark.parametrize("empty", [0, 1])
@pytest.mark.parametrize("extra", [["-multiscale"], ["-auto-mask", "4"]])
def test_snelclean_takes_a_mask_plane_per_output_channel(tmp_path, extra, empty):
    """#210 in snelclean itself, on its other masked loops: channel k of one
    run with a mask cube is the one-channel run with plane k."""
    ms = g8.tiny_ms(tmp_path / "x.ms")
    mask = np.zeros((3, 64, 64), np.float32)
    mask[0, 30:34, 30:34] = 1
    mask[2, 28:36, 28:36] = 1  # plane 1 empty, then plane 0: only their own
    if empty == 0:  # channel stays uncleaned (#570), the others go on
        mask[:2] = mask[1::-1].copy()
    line_image._write_planes(fits.Header(), mask, tmp_path / "m.fits")

    def snelclean(*args):
        return subprocess.run(
            [sys.executable, "-m", "snel.snelclean", *map(str, args)],
            capture_output=True, text=True, check=False,
        )  # fmt: skip

    cube = ["-channel-range", 2, 5, "-channels-out", 3, "-fits-mask"]
    done = snelclean(
        "-name", tmp_path / "c", *cube, tmp_path / "m.fits", *OPTS, *extra, ms
    )
    assert done.returncode == 0, done.stderr[-2000:]
    models = []
    for k, c in enumerate(range(2, 5)):
        plane = tmp_path / f"p{k}.fits"
        line_image._write_planes(fits.Header(), mask[k : k + 1], plane)
        one_channel(ms, tmp_path / f"s{c}", c, ["-fits-mask", plane, *extra])
        for kind in ("model", "residual", "image"):
            got = fits.getdata(tmp_path / f"c-{k:04d}-{kind}.fits")
            want = fits.getdata(tmp_path / f"s{c}-{kind}.fits")
            assert got.tobytes() == want.tobytes(), (c, kind)
        models.append(fits.getdata(tmp_path / f"s{c}-model.fits"))
    assert [bool(np.any(m)) for m in models] == [k != empty for k in range(3)]
    # Joined channels share one loop, and a cube of another length fits no run.
    for bad, why in ((["-join-channels"], "-join-channels"),
                     (["-channels-out", 2], "one per output channel")):  # fmt: skip
        done = snelclean(
            "-name", tmp_path / "d", *cube, tmp_path / "m.fits", *OPTS, *bad, ms
        )
        assert done.returncode != 0 and why in done.stderr


def test_refusals_and_command_line(tmp_path):
    ms = g8.tiny_ms(tmp_path / "x.ms")
    with pytest.raises(line_image.LineImageError, match="set by line image"):
        line_image.run(ms, tmp_path / "c", [*OPTS, "-channels-out", "2"])
    with pytest.raises(line_image.LineImageError, match="the MS has 0~7"):
        line_image.run(ms, tmp_path / "c", OPTS, channels=(4, 9))
    out = core_cli.dispatch(
        ["line", "image", str(ms), "--name", str(tmp_path / "k"), "--channels", "6~7",
         "--", *OPTS]
    )  # fmt: skip
    assert out["planes"] == 2
    assert (tmp_path / "k-0001-image.fits").is_file()


def test_a_channel_without_weighted_visibilities_gets_empty_planes(tmp_path):
    """Gate L-1 row L8 (#208): snelclean refuses a batch with an output
    channel that has no weighted visibilities; `line image` writes that
    channel's planes empty, as WSClean does, and the others are the
    one-channel runs byte for byte."""
    from snel import core_ms_write as cmw
    from snel import line_cube

    ms = g8.tiny_ms(tmp_path / "x.ms")
    with cmw.open_table(ms, readonly=False) as t:
        flag = t.getcol("FLAG")
        flag[:, 3] = True  # channel 3: every row flagged
        flag[:, 5] = True
        t.putcol("FLAG", flag)
    out = line_image.run(ms, tmp_path / "c", OPTS, channels=(1, 7), batch=4)
    assert out["empty"] == [2, 4] and out["planes"] == 6
    for k, c in enumerate(range(1, 7)):
        for kind in line_image.KINDS:
            got = tmp_path / f"c-{k:04d}-{kind}.fits"
            if c in (3, 5):
                assert not np.any(fits.getdata(got)), (c, kind)
                h = fits.getheader(got)
                assert "BMAJ" not in h
                assert h.get("WSCNVIS", 0) == 0
                continue
            one_channel(ms, tmp_path / f"s{c}", c)
            want = tmp_path / f"s{c}-{kind}.fits"
            assert fits.getdata(got).tobytes() == fits.getdata(want).tobytes()
    # The empty planes sit at their own frequencies: the cube stacks them.
    files = line_cube.channel_files(tmp_path / "c", "image")
    done = line_cube.assemble(files, tmp_path / "cube.fits")
    assert done["blanked"] == [2, 4]
    # A batch with no weight in any channel goes channel by channel.
    with cmw.open_table(ms, readonly=False) as t:
        flag[:, 0:3] = True
        t.putcol("FLAG", flag)
    out = line_image.run(ms, tmp_path / "e", OPTS, channels=(0, 5), batch=3)
    assert out["empty"] == [0, 1, 2, 3]
    assert np.any(fits.getdata(tmp_path / "e-0004-dirty.fits"))
    # Every channel empty: refused.
    with cmw.open_table(ms, readonly=False) as t:
        t.putcol("FLAG", np.ones_like(flag))
    with pytest.raises(line_image.LineImageError, match="no channel has weighted"):
        line_image.run(ms, tmp_path / "d", OPTS, channels=(0, 2), batch=2)
