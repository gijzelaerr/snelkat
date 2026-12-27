# SPDX-License-Identifier: MIT
"""Issue #615: `snel apply` compares its corrected 3C286 and 3C138 with Perley
and Butler (2017) and warns beyond 10 %."""

import json

import numpy as np
import pytest
from snel import core, core_config, core_ms, core_ms_write, flux_check, fluxstd
from test_c2e_calibrate import CONFIG, calibrator_ms, sha
from test_w2_commands import STRATEGY, cli

pytestmark = pytest.mark.skipif(
    not core_ms_write.has_creator(), reason="extension built without the table writer"
)


def source_ms(path, scale, source="3C286", **field):
    """`calibrator_ms` with TGT as `source`: its model times `scale(x)`, x from
    0 to 1 over the band."""
    ms = calibrator_ms(path)
    with core_ms.open_table(ms / "SPECTRAL_WINDOW") as t:
        freq = t.getcol("CHAN_FREQ")[0]
    flux = fluxstd.model(source, flux_check.STANDARD).stokes_i(freq)
    flux = flux * scale(np.linspace(0, 1, len(freq)))
    with core_ms_write.open_table(ms, readonly=False) as t:
        data = t.getcol("DATA")
        on = t.getcol("FIELD_ID") == 1
        data[on] *= (flux / 0.6)[None, :, None].astype(np.float32)
        t.putcol("DATA", data)
    with core_ms_write.open_table(ms / "FIELD", readonly=False) as t:
        direction = t.getcol("PHASE_DIR")
        direction[1, 0] = field.get("position", flux_check.SOURCES[source])
        t.putcol("PHASE_DIR", direction)
    return ms


def apply_summary(tmp_path, ms, text=CONFIG):
    (tmp_path / "strategy.yaml").write_text(STRATEGY, encoding="utf-8")
    config = tmp_path / "config.yaml"
    config.write_text(text, encoding="utf-8")
    state = cli("run", config, ms)
    assert state["stages"]["apply"]["status"] == "done"
    path = ms.with_name(ms.name + ".snel-run") / "apply" / "summary.json"
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.mark.parametrize("source", ["3C286", "3C138"])
def test_apply_warns_beyond_ten_percent(tmp_path, capsys, source):
    # 16 % too bright at the bottom of the band, right at the top, as reported.
    ms = source_ms(tmp_path / "x.ms", lambda x: 1.16 - 0.16 * x, source)
    summary = apply_summary(tmp_path, ms)
    (record,) = summary["flux_scale"]
    assert record["source"] == source and record["field"] == "TGT"
    assert record["over_limit"] is True
    ratios = [b["ratio"] for b in record["measured_over_model"]]
    middle = (np.arange(8) + 0.5) / 8
    np.testing.assert_allclose(ratios, 1.16 - 0.16 * middle, atol=0.01)
    (text,) = summary["warnings"]
    assert f"field 'TGT' give {source} 1.15 times" in text
    assert "PKS 1934-638" in text and ("3C138 itself varies" in text) == (
        source == "3C138"
    )
    assert f"snel: warning: {text}" in "".join(capsys.readouterr())


def test_apply_is_quiet_within_the_limit(tmp_path):
    summary = apply_summary(
        tmp_path, source_ms(tmp_path / "x.ms", lambda x: 1.08 - 0.08 * x)
    )
    assert summary["warnings"] == []
    assert summary["flux_scale"][0]["over_limit"] is False


def test_apply_ignores_other_fields_and_writes_the_same(tmp_path):
    """A field elsewhere is no 3C286, whatever its flux, and the check changes
    no written byte."""
    columns = ("DATA", "CORRECTED_DATA", "FLAG", "FLAG_ROW", "WEIGHT", "SIGMA")
    written = []
    for name, position in (("a", flux_check.SOURCES["3C286"]), ("b", (0.1, -1.0))):
        folder = tmp_path / name
        folder.mkdir()
        ms = source_ms(folder / "x.ms", lambda x: 1.5 + 0 * x, position=position)
        summary = apply_summary(folder, ms)
        assert ("flux_scale" in summary) == (name == "a")
        assert len(summary["warnings"]) == (name == "a")
        written.append([sha(ms, c) for c in columns])
    assert written[0] == written[1]


def test_source_of():
    lon, lat = flux_check.SOURCES["3C286"]
    nowhere = np.array([np.nan, np.nan])
    assert flux_check.source_of("anything", np.array([lon - 2 * np.pi, lat])) == "3C286"
    # The name does not outrank a phase centre a degree away.
    assert flux_check.source_of("3C286", np.array([lon, lat + 0.017])) is None
    assert flux_check.source_of("J1331+3030", nowhere) == "3C286"
    assert flux_check.source_of("J0521+1638", nowhere) == "3C138"
    assert flux_check.source_of("J1939-6342", nowhere) is None


def terms(text=CONFIG):
    return core_config.resolve(core_config.loads(text))[0]["calibrate"]


@pytest.mark.parametrize(
    "names, scaled",
    [
        (["K", "F", "B"], True),
        (["K", "G", "B"], True),
        (["K"], False),
        ([], False),
        (["K", "B"], False),  # B was solved behind G
        (["K", "F"], False),  # F was solved behind B
    ],
)
def test_which_tables_carry_the_scale(names, scaled):
    assert (flux_check.unscaled(terms(), names) is None) == scaled


def test_phase_only_and_normalised_terms_carry_no_scale():
    f, g, b = "type: F, name: F", "type: G, name: G", "type: B, name: B"
    phase = CONFIG.replace(f, f + ", calmode: p").replace(g, g + ", calmode: p")
    assert phase.count("calmode: p") == 2
    assert flux_check.unscaled(terms(phase), ["K", "G"])
    # B behind a phase-only G has the amplitudes, unless it is normalised.
    assert flux_check.unscaled(terms(phase), ["K", "G", "B"]) is None
    normal = phase.replace(b, b + ", solnorm: true")
    assert flux_check.unscaled(terms(normal), ["K", "G", "B"])
    # The gain calibrator's own G (unit model) is not on the primary's scale.
    own = CONFIG.replace(f, "type: G, name: Gsec")
    own = own.replace("tables: [K, F, B]", "tables: [K, Gsec, B]")
    assert flux_check.unscaled(terms(own), ["K", "Gsec", "B"])


def test_a_delay_only_apply_is_not_compared(tmp_path):
    ms = source_ms(tmp_path / "x.ms", lambda x: 4.0 + 0 * x)
    text = CONFIG.replace(
        "tables: [K, F, B], gainfield: [CAL, nearest, CAL]",
        "tables: [K], gainfield: [CAL]",
    )
    assert text != CONFIG
    summary = apply_summary(tmp_path, ms, text)
    (record,) = summary["flux_scale"]
    assert record["not_compared"] == flux_check.NO_TRANSFER
    assert "over_limit" not in record
    assert not [w for w in summary["warnings"] if "3C286" in w]


def filled(ms, change=None):
    """The check of field 1 after one pass over `ms`'s DATA as corrected."""
    check = flux_check.FluxCheck(ms, [0, 1])
    with core_ms.open_table(ms) as t:
        data, flag = t.getcol("DATA"), t.getcol("FLAG")
    if change is not None:
        change(data, flag)
    tap = check.tap([([1], None)])
    if tap is not None:
        tap(0, data, flag)
    return check


def ideal(path, offset=0.0, band=None, source="3C286"):
    """Field 1 as a perfectly calibrated point `source`, its phase centre
    `offset` arcsec away, on baselines up to 8 km; `band` (Hz, Hz) if given."""
    ms = source_ms(path, lambda x: 1 + 0 * x, source)
    ra, dec = flux_check.SOURCES[source]
    step = np.deg2rad(offset / 3600) / np.sqrt(2)
    centre = np.array([ra + step / np.cos(dec), dec + step])
    with core_ms_write.open_table(ms / "FIELD", readonly=False) as t:
        direction = t.getcol("PHASE_DIR")
        direction[1, 0] = centre
        t.putcol("PHASE_DIR", direction)
    with core_ms_write.open_table(ms / "SPECTRAL_WINDOW", readonly=False) as t:
        freq = t.getcol("CHAN_FREQ")
        if band is not None:
            freq[0] = np.linspace(*band, freq.shape[1])
            t.putcol("CHAN_FREQ", freq)
        freq = freq[0]
    with core_ms_write.open_table(ms, readonly=False) as t:
        data, uvw = t.getcol("DATA"), t.getcol("UVW")
        rng = np.random.default_rng(3)
        uvw[:] = rng.uniform(-4600, 4600, uvw.shape)
        on = t.getcol("FIELD_ID") == 1
        # the repository's own predictor, which gemclean's convention follows
        vis = core.predict_components(
            uvw[on], freq, np.full((1, 2), -step), np.zeros(1, np.int64), np.ones(1),
            np.zeros((1, 1)), np.zeros(1, bool), np.array([1e9]), np.zeros((1, 3)),
        )  # fmt: skip
        flux = fluxstd.model(source, flux_check.STANDARD).stokes_i(freq)
        data[on] = (vis * flux)[..., None]
        t.putcol("DATA", data)
        t.putcol("UVW", uvw)
    return ms


@pytest.mark.parametrize("band", [(544e6, 1088e6), (856e6, 1712e6), (2.6e9, 3.5e9)])
@pytest.mark.parametrize("offset", [0, 1, 5, 55])
def test_an_offset_phase_centre_changes_nothing(tmp_path, band, offset):
    records, warnings = filled(ideal(tmp_path / "x.ms", offset, band)).result()
    assert not warnings
    ratios = [b["ratio"] for b in records[0]["measured_over_model"]]
    np.testing.assert_allclose(ratios, 1.0, atol=2e-3)


def test_phases_left_by_the_transfer_change_nothing(tmp_path):
    ms = ideal(tmp_path / "x.ms")
    with core_ms.open_table(ms) as t:
        a1, a2 = t.getcol("ANTENNA1"), t.getcol("ANTENNA2")
    phase = np.random.default_rng(1).uniform(-1, 1, (a2.max() + 1, 1, 4))

    def turn(data, flag):
        data *= np.exp(1j * (phase[a1] - phase[a2]))

    records, warnings = filled(ms, turn).result()
    assert not warnings
    ratios = [b["ratio"] for b in records[0]["measured_over_model"]]
    np.testing.assert_allclose(ratios, 1.0, atol=2e-3)


def test_rows_flagged_only_in_flag_row_are_left_out(tmp_path):
    ms = ideal(tmp_path / "x.ms")
    with core_ms_write.open_table(ms, readonly=False) as t:
        rows = np.flatnonzero(t.getcol("FIELD_ID") == 1)
        bad = rows[: 2 * len(rows) // 3]
        data, flag_row = t.getcol("DATA"), t.getcol("FLAG_ROW")
        data[bad] *= 2
        flag_row[bad] = True
        t.putcol("DATA", data)
        t.putcol("FLAG_ROW", flag_row)
    check = filled(ms)
    assert check.result()[1] == []
    assert check.result()[0][0]["rows_used"] == len(rows) - len(bad)


def test_a_part_needs_half_of_its_channels(tmp_path):
    ms = ideal(tmp_path / "x.ms")
    parts = np.array_split(np.arange(filled(ms).freqs[0].size), flux_check.BLOCKS)
    width = min(len(p) for p in parts)

    def keep(n):
        def change(data, flag):
            flag[:, parts[0][n:]] = True

        return filled(ms, change).result()[0][0]["measured_over_model"]

    half = -(-width // 2)
    assert keep(half)[0]["ratio"] is not None
    if half > 1:
        assert keep(half - 1)[0]["ratio"] is None
    assert keep(0)[0]["ratio"] is None
    assert all(b["ratio"] is not None for b in keep(0)[1:])


def test_a_field_without_a_centre_or_a_solution_is_not_compared(tmp_path, monkeypatch):
    ms = ideal(tmp_path / "x.ms")
    check = filled(ms, lambda data, flag: data.__imul__(4))
    assert len(check.result()[1]) == 1
    check.uncovered([1], [{"table": 0, "field": "TGT", "spw": 0}])
    records, warnings = check.result()
    assert not warnings and records[0]["not_compared"] == flux_check.NO_COVER
    info = flux_check.applycal.ms_info(ms)
    info["phase_dir"][1], info["fields"][1] = np.nan, "3C286"
    monkeypatch.setattr(flux_check.applycal, "ms_info", lambda _: info)
    records, warnings = filled(ms).result()
    assert not warnings and records[0]["not_compared"] == flux_check.NO_CENTRE


def test_ratios_do_not_depend_on_chunks_or_repeats(tmp_path, monkeypatch):
    ms = source_ms(tmp_path / "x.ms", lambda x: 1.2 + 0 * x)
    monkeypatch.setattr(flux_check, "MAX_ROWS", 40)
    with core_ms.open_table(ms) as t:
        data, flag = t.getcol("DATA"), t.getcol("FLAG")
    check = flux_check.FluxCheck(ms, [0, 1])
    assert len(check.sums[1, 0]["rows"]) == 40
    seen = []
    for step in (len(data), 7, 7):
        tap = check.tap([([1], None)])
        for start in range(0, len(data), step):
            tap(start, data[start : start + step], flag[start : start + step])
        seen.append(check.result()[0])
    assert seen[0] == seen[1] == seen[2]
    assert check.tap([([0], None)]) is None
    # Without unflagged data there is no ratio and no warning.
    check.tap([([1], None)])(0, data, np.ones_like(flag))
    records, warnings = check.result()
    assert not warnings and records[0]["measured_over_model"][0]["ratio"] is None
