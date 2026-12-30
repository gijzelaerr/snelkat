# SPDX-License-Identifier: MIT
"""Issue #218: the line stage of `snel run` (snel.line_stage) end to
end on a synthetic MS (L5, L7, L6, L8 with the mask loop, L10, L13), the
CARACal 1.2.2 line keys mapped or refused by name, and the defaults: the
line stage is not in run.stages and leaves every other stage hash."""

import copy
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest
from astropy.io import fits
from snel import core_cli, core_config, core_ms_write, line_regrid, line_stage
from snel import core_writeback as wb

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "tests" / "data" / "line" / "caracal-1.2.2-line-defaults.json"
_spec = importlib.util.spec_from_file_location(
    "test_line_regrid", ROOT / "tests" / "test_line_regrid.py"
)
lr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lr)


def _config(**line):
    raw = {"schema": "snel-config", "version": 1, "line": line}
    config, errors = core_config.resolve(raw)
    assert not errors, errors
    return config


def test_defaults_leave_run_stages_and_other_hashes():
    config = _config()
    assert config["run"]["stages"] == [
        s for s in core_config.CHAIN_STAGES if s != "selfcal"
    ]
    assert "line" not in config["run"]["stages"]
    other = _config(cube={"npix": [64, 64]})
    for stage in core_config.CHAIN_STAGES:
        assert core_config.stage_hash(config, stage) == core_config.stage_hash(
            other, stage
        )
    assert core_config.stage_hash(config, "line") != core_config.stage_hash(
        other, "line"
    )
    without = copy.deepcopy(config)
    del without["line"]
    for stage in core_config.CHAIN_STAGES:
        assert core_config.stage_hash(config, stage) == core_config.stage_hash(
            without, stage
        )


def test_every_caracal_default_maps_and_resolves():
    section = json.loads(DATA.read_text(encoding="utf-8"))
    mapped, refused = line_stage.from_caracal(section)
    assert refused == []
    assert mapped["cube"]["npix"] == [900, 900] and mapped["cube"]["cell"] == 2.0
    assert mapped["mask"]["kernels_z"] == [0, 3, 7, 15]
    # mstransform is off in the schema: uvlin and doppler follow it.
    assert mapped["uvlin"]["enable"] is False and mapped["doppler"]["enable"] is False
    _config(**mapped)


def test_meerkat_defaults_and_refusals_by_name():
    section = {
        "enable": True,
        "restfreq": "1.420405752GHz",
        "make_cube": {"enable": True, "npix": [1800], "cell": 2},
        "mstransform": {
            "enable": True,
            "doppler": {"enable": True, "telescope": "meerkat"},
        },
    }
    mapped, refused = line_stage.from_caracal(section)
    assert refused == []
    assert mapped["cube"]["npix"] == [1800, 1800]
    config = _config(**mapped)
    assert config["line"]["doppler"]["frame"] == "bary"
    bad = {
        "make_cube": {"binchans": 2, "image_with": "casa", "wscl_onlypsf": True},
        "sunblocker": {"enable": True},
        "mstransform": {"doppler": {"mode": "velocity"}},
        "imcontsub": {"order": [3, 5]},
        "nonsense": 1,
    }
    _, refused = line_stage.from_caracal(bad)
    names = {r.split(":")[0] for r in refused}
    assert names == {
        "line.make_cube.binchans",
        "line.make_cube.image_with",
        "line.make_cube.wscl_onlypsf",
        "line.sunblocker.enable",
        "line.mstransform.doppler.mode",
        "line.imcontsub.order",
        "line.nonsense",
    }


def test_snelclean_args():
    cube = _config(cube={"taper": 10, "multiscale": True})["line"]["cube"]
    args = line_stage.snelclean_args(cube, 0)
    assert args[:3] == ["-size", "900", "900"]
    assert "-taper-gaussian" in args and "10.0asec" in args
    assert "-multiscale" in args and "-no-update-model-required" in args
    assert args[args.index("-weight") + 1 : args.index("-weight") + 3] == [
        "briggs",
        "0.0",
    ]


def test_command_line_caracal(tmp_path, capsys):
    path = tmp_path / "c.yml"
    path.write_text(
        "line:\n  enable: true\n  make_cube: {enable: true, npix: [64], cell: 4,"
        " binchans: 3}\n",
        encoding="utf-8",
    )
    result = core_cli.dispatch(["line", "caracal", str(path)])
    out = capsys.readouterr()
    assert "npix:\n    - 64\n    - 64" in out.out
    assert "refused: line.make_cube.binchans" in out.err
    assert result["refused"] and result["line"]["cube"]["cell"] == 4.0


@pytest.mark.skipif(
    not core_ms_write.has_creator(), reason="extension built without the table writer"
)
def test_the_stage_runs_l5_to_l13(tmp_path):
    ms, freq, times = lr.make_ms(tmp_path / "in.ms", spectrum=False)
    nrow = len(times)
    k = line_regrid.row_factors(ms, "BARY")
    f_line = freq[32] * k.mean()
    topo_line = np.abs(freq[None, :] * k[:, None] - f_line).argmin(axis=1)
    model = 2.0 * np.ones((nrow, lr.NCHAN, 4))
    model[..., 1:3] = 0
    data = model + 0.2
    data[..., 1:3] = 0
    rows = np.arange(nrow)
    data[rows, topo_line, 0] += 0.5
    data[rows, topo_line, 3] += 0.5
    with core_ms_write.open_table(ms, readonly=False) as t:
        t.putcol("DATA", data.astype(np.complex64))
    with wb.WriteBack(ms, stage="test") as w:
        w.ensure_column("MODEL_DATA", init=lambda s, n: model[s : s + n])
    nchan, start, width = line_regrid.common_grid(ms, "BARY", [0])
    centres = float(start[:-2]) + float(width[:-2]) * np.arange(int(nchan))
    line_chan = int(np.abs(centres - f_line).argmin())
    lo, hi = int(topo_line.min()) - 2, int(topo_line.max()) + 2
    config = tmp_path / "config.yaml"
    config.write_text(
        "version: 1\n"
        "fields: {target: [COSMOS]}\n"
        "run: {stages: [line]}\n"
        "line:\n"
        f"  uvlin: {{fitspw: '0~{lo - 1};{hi + 1}~{lr.NCHAN - 1}'}}\n"
        "  cube:\n"
        f"    firstchan: {line_chan - 2}\n"
        "    nchans: 5\n"
        "    npix: [32, 32]\n"
        "    cell: 20\n"
        "    niter: 20\n"
        "    auto_mask: 3\n"
        "    batch: 5\n"
        "    mask_iterations: 2\n"
        "    mask_converge: 0.5\n"
        "  mask: {threshold: 3, min_xy: 1, min_z: 1, scale_noise: none}\n",
        encoding="utf-8",
    )
    state = core_cli.dispatch(["--no-receipt", "run", str(config), str(ms)])
    assert state["stages"]["line"]["status"] == "done"
    run_dir = Path(str(ms) + ".snel-run") / "line"
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    assert summary["steps"] == ["subtract_model", "uvlin", "doppler", "cube", "qa"]
    runs = summary["cube"]["runs"]
    assert len(runs) == 2 and runs[1]["mask"]
    with fits.open(summary["cube"]["final"], memmap=False) as h:
        cube = np.asarray(h[0].data)[0]
        assert h[0].header["SPECSYS"] == "BARYCENT"
    peaks = np.nanmax(cube, axis=(1, 2))
    assert int(np.argmax(peaks)) == 2  # the line channel, firstchan + 2
    assert peaks[2] > 0.3 and np.all(np.delete(peaks, 2) < 0.1)
    assert (run_dir / "HI_1.image-qa.json").exists()
    # Forced again: the subtractions are recorded, so they are skipped.
    core_cli.dispatch(["--no-receipt", "run", str(config), str(ms), "--force", "line"])
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    assert summary["subtract_model"] == {"skipped": "already subtracted"}
    assert summary["uvlin"] == {"skipped": "already subtracted"}


@pytest.mark.skipif(
    not core_ms_write.has_creator(), reason="extension built without the table writer"
)
def test_one_pass_stage_writes_the_same_regridded_ms(tmp_path, capsys):
    """Issue #221: `line.doppler.one_pass` gives the stage's regridded MS of
    the steps one by one, writes nothing to the input MS, and is refused
    without the regrid."""
    import shutil

    src, _ = lr._chain_ms(tmp_path / "src.ms", True)
    out = {}
    for arm, one in (("steps", "false"), ("fused", "true")):
        ms = tmp_path / arm / "in.ms"
        shutil.copytree(src, ms)
        config = tmp_path / arm / "config.yaml"
        config.write_text(
            "version: 1\n"
            "fields: {target: [COSMOS]}\n"
            "run: {stages: [line]}\n"
            "line:\n"
            "  uvlin: {fitspw: '0~20;40~63'}\n"
            f"  doppler: {{one_pass: {one}}}\n"
            "  cube: {enable: false}\n"
            "  qa: false\n",
            encoding="utf-8",
        )
        state = core_cli.dispatch(["--no-receipt", "run", str(config), str(ms)])
        assert state["stages"]["line"]["status"] == "done"
        run_dir = Path(str(ms) + ".snel-run") / "line"
        summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
        assert summary["steps"] == ["subtract_model", "uvlin", "doppler"]
        out[arm] = (ms, run_dir / "in.ms.mst", summary)
    lr._same_ms(out["steps"][1], out["fused"][1])
    assert out["fused"][2]["subtract_model"]["one_pass"]
    assert out["fused"][2]["uvlin"]["one_pass"]
    before, after = lr._main_columns(src), lr._main_columns(out["fused"][0])
    assert sorted(before) == sorted(after)
    for c in before:
        if before[c] is not None:
            assert before[c].tobytes() == after[c].tobytes(), c
    config = tmp_path / "fused" / "config.yaml"
    text = config.read_text(encoding="utf-8").replace(
        "{one_pass: true}", "{one_pass: true, enable: false}"
    )
    config.write_text(text, encoding="utf-8")
    with pytest.raises(SystemExit):
        core_cli.dispatch(
            [
                "--no-receipt",
                "run",
                str(config),
                str(src),
                "--run-dir",
                str(tmp_path / "r"),
            ]
        )
    assert "one_pass needs line.doppler.enable" in capsys.readouterr().err


@pytest.mark.skipif(
    not core_ms_write.has_creator(), reason="extension built without the table writer"
)
def test_the_stage_regrids_onto_the_auto_rms_grid(tmp_path):
    """Issue #539: `line.doppler.changrid: auto-rms` in a pipeline run gives
    the regrid onto `common_grid(align="rms")`; uneven channels are refused
    before the subtractions touch the MS."""
    import shutil

    src, _ = lr._chain_ms(tmp_path / "src.ms", True)

    def run(arm, changrid):
        ms = tmp_path / arm / "in.ms"
        shutil.copytree(src, ms)
        if arm == "uneven":
            with core_ms_write.open_table(ms / "SPECTRAL_WINDOW", readonly=False) as s:
                width = np.where(np.arange(lr.NCHAN) % 2, 1.25, 1.0) * lr.WIDTH
                s.putcell("CHAN_FREQ", 0, lr.F0 + np.cumsum(width) - width / 2)
                s.putcell("CHAN_WIDTH", 0, width)
        config = tmp_path / arm / "config.yaml"
        config.write_text(
            "version: 1\n"
            "fields: {target: [COSMOS]}\n"
            "run: {stages: [line]}\n"
            "line:\n"
            "  uvlin: {fitspw: '0~20;40~63'}\n"
            f"  doppler: {{changrid: '{changrid}'}}\n"
            "  cube: {enable: false}\n"
            "  qa: false\n",
            encoding="utf-8",
        )
        core_cli.dispatch(["--no-receipt", "run", str(config), str(ms)])
        return Path(str(ms) + ".snel-run") / "line" / "in.ms.mst"

    grid = line_regrid.common_grid(src, "BARY", [0], "rms")
    assert grid != line_regrid.common_grid(src, "BARY", [0])
    lr._same_ms(run("rms", "auto-rms"), run("explicit", ",".join(grid)))
    with pytest.raises(SystemExit):
        run("uneven", "auto-rms")
    before, after = lr._main_columns(src), lr._main_columns(tmp_path / "uneven/in.ms")
    assert before["MODEL_DATA"].tobytes() == after["MODEL_DATA"].tobytes()
    assert before["DATA"].tobytes() == after["DATA"].tobytes()
    assert ("CORRECTED_DATA" in before) == ("CORRECTED_DATA" in after)


SMALL = "batch: 64, npix: [64, 64], cell: 8, "


@pytest.mark.skipif(
    not core_ms_write.has_creator(), reason="extension built without the table writer"
)
@pytest.mark.parametrize(
    ("doppler", "cube", "hands", "text"),
    [
        ("true", "", slice(None), "depend on the batch"),
        ("false", "", slice(None), "depend on the batch"),
        ("false", SMALL, slice(None), "channel 30 has no weighted"),
        # Stokes I needs both parallel hands.
        ("false", SMALL, 0, "channel 30 has no weighted"),
    ],
)
def test_mf_weighting_is_refused_before_the_ms_changes(
    tmp_path, capsys, doppler, cube, hands, text
):
    """Issue #709: with `nchans: 0` only the MS gives the number of channels;
    the stage asks before it subtracts anything."""
    ms, _ = lr._chain_ms(tmp_path / "in.ms", True)
    with core_ms_write.open_table(ms, readonly=False) as t:
        flag = t.getcol("FLAG")
        flag[:, 30, hands] = True
        t.putcol("FLAG", flag)
    before = lr._main_columns(ms)
    config = tmp_path / "config.yaml"
    config.write_text(
        "version: 1\n"
        "fields: {target: [COSMOS]}\n"
        "run: {stages: [line]}\n"
        "line:\n"
        "  uvlin: {fitspw: '0~20;40~63'}\n"
        f"  doppler: {{enable: {doppler}}}\n"
        f"  cube: {{{cube}extra_args: [-mf-weighting]}}\n",
        encoding="utf-8",
    )
    with pytest.raises(SystemExit) as failed:
        core_cli.dispatch(["--no-receipt", "run", str(config), str(ms)])
    assert text in str(failed.value) + "".join(capsys.readouterr())
    after = lr._main_columns(ms)
    assert before.keys() == after.keys()
    for name in before:
        assert np.array_equal(before[name], after[name]), name


@pytest.mark.skipif(
    not core_ms_write.has_creator(), reason="extension built without the table writer"
)
def test_mf_weighting_takes_a_cube_with_empty_channels_at_its_end(tmp_path):
    """Channel 30 has no samples and 31 only YY, so both are empty in Stokes I
    and nothing lies between channels with weight (#709, second review)."""
    ms, _ = lr._chain_ms(tmp_path / "in.ms", True)
    with core_ms_write.open_table(ms, readonly=False) as t:
        flag = t.getcol("FLAG")
        flag[:, 30] = True
        flag[:, 31, 0] = True
        t.putcol("FLAG", flag)
    config = tmp_path / "config.yaml"
    config.write_text(
        "version: 1\n"
        "fields: {target: [COSMOS]}\n"
        "run: {stages: [line]}\n"
        "line:\n"
        "  uvlin: {enable: false}\n"
        "  doppler: {enable: false}\n"
        f"  cube: {{{SMALL}firstchan: 28, nchans: 4, niter: 10, mask_iterations: 1,"
        " extra_args: [-mf-weighting]}\n",
        encoding="utf-8",
    )
    core_cli.dispatch(["--no-receipt", "run", str(config), str(ms)])
    cube = next(tmp_path.rglob("*_0.image.fits"))
    data = np.squeeze(pytest.importorskip("astropy.io.fits").getdata(cube))
    # `line cube` blanks the planes without weight.
    held = [bool(np.nan_to_num(plane).any()) for plane in data]
    assert held == [True, True, False, False]
