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


PRIMARY_G = "type: G, name: G"
PRIMARY_B = "{type: B, name: B, combine: scan, fillgaps: 2, preapply: [K, G]}"
SECONDARY_F = "{type: F, name: F, preapply: [K, B], interp: [linear, linear]}"
TARGET = "tables: [K, F, B], gainfield: [CAL, nearest, CAL]"


def chain(g, second, bandpass):
    """CONFIG with the primary's G of calmode `g`; the secondary's `second`: an F
    of that calmode, `own` for its own G, or None for the primary's G alone; and
    B `after` G, `before` it, or None. Returns the text and TGT's tables."""
    text = CONFIG.replace("      - {type: A, name: A}\n", "")
    text = text.replace(PRIMARY_G, f"{PRIMARY_G}, calmode: {g}")
    lines = text.splitlines(keepends=True)
    at = next(i for i, line in enumerate(lines) if PRIMARY_B in line)
    if bandpass is None:
        del lines[at]
    elif bandpass == "before":
        lines[at - 1 : at + 1] = [
            lines[at].replace("[K, G]", "[K]"),
            lines[at - 1].replace("[K], interp: [linear]", "[K, B]"),
        ]
    text = "".join(lines)
    behind = "[K]" if bandpass is None else "[K, B]"
    name, term = {
        "own": ("Gs", f"{{type: G, name: Gs, preapply: {behind}}}"),
        # `smodel` near 3C286's flux density, for a phase-only solve's S/N.
        "ap": ("F", f"{{type: F, name: F, smodel: [14, 0, 0, 0], preapply: {behind}}}"),
        None: ("G", "{type: K, name: K2}"),
    }.get(second) or (
        "F",
        f"{{type: F, name: F, calmode: p, smodel: [14, 0, 0, 0], preapply: {behind}}}",
    )
    names = ["K", name] + ([] if bandpass is None else ["B"])
    near = ["CAL", "CAL" if name == "G" else "nearest", "CAL"][: len(names)]
    text = text.replace(SECONDARY_F, term).replace(
        TARGET, f"tables: [{', '.join(names)}], gainfield: [{', '.join(near)}]"
    )
    if bandpass is None:
        text = text.replace("tables: [K, G, B]", "tables: [K, G]")
    return text, names


@pytest.mark.parametrize("bandpass", ["after", "before", None])
@pytest.mark.parametrize("second", ["ap", "p", "own", None])
@pytest.mark.parametrize("g", ["ap", "p"])
def test_every_solve_mode(tmp_path, g, second, bandpass):
    """The primary's data 16 % too low against its model makes 3C286 come out at
    1 / 0.84 wherever the scale is the primary's, and only there it is compared."""
    ms = source_ms(tmp_path / "x.ms", lambda x: 1 + 0 * x)
    with core_ms_write.open_table(ms, readonly=False) as t:
        data = t.getcol("DATA") * np.float32(1.3)
        data[t.getcol("FIELD_ID") == 0] *= np.float32(0.84)
        t.putcol("DATA", data)
    text, _ = chain(g, second, bandpass)
    summary = apply_summary(tmp_path, ms, text)
    (record,) = summary["flux_scale"]
    warned = [w for w in summary["warnings"] if "3C286" in w]
    # B solved behind a phase-only G has the amplitudes and so the scale.
    if second == "own" or (g == "p" and bandpass is None):
        assert record["not_compared"] == flux_check.NO_TRANSFER and not warned
        return
    ratio = np.median([b["ratio"] for b in record["measured_over_model"]])
    # A phase-only F leaves the four antennas' own amplitudes in the data.
    loose = g == "ap" and second == "p" and bandpass != "before"
    assert ratio == pytest.approx(1 / 0.84, abs=0.12 if loose else 0.01)
    assert record["over_limit"] is True or loose
    assert len(warned) == record["over_limit"]


REFINED = """\
      - {type: G, name: G0, preapply: [K]}
      - {type: B, name: B0, combine: scan, fillgaps: 2, preapply: [K, G0]}
      - {type: K, name: K1, preapply: [G0, B0]}
      - {type: G, name: G1, preapply: [K1, B0]}
      - {type: B, name: B1, combine: scan, fillgaps: 2, preapply: [K1, G1]}
"""


def refined(applied, behind_f=None):
    """tests/data/w2/e2a.yaml's chain: G1 behind B0, then B1 behind G1. TGT gets
    `applied`; with `behind_f`, after an F solved behind those."""
    head, rest = CONFIG.split("      - {type: G, name: G, ")
    tail = rest[rest.index("  secondary:") :]
    f = "{type: K, name: K2}"
    if behind_f:
        f = f"{{type: F, name: F, smodel: [14, 0, 0, 0], preapply: [{behind_f}]}}"
    near = ", ".join("nearest" if n == "F" else "CAL" for n in applied)
    tail = tail.replace(SECONDARY_F, f).replace("[K, G, B]", "[K1, G1, B1]")
    tail = tail.replace(TARGET, f"tables: [{', '.join(applied)}], gainfield: [{near}]")
    return head + REFINED + tail


@pytest.mark.parametrize(
    "applied, behind_f",
    [
        (["K1", "G1", "B1"], None),
        (["K1", "F", "B1"], "K1, B1"),
        (["K1", "F", "B1"], "K1, B0"),
    ],
)
def test_a_refined_bandpass_replaces_the_first(tmp_path, applied, behind_f):
    ms = source_ms(tmp_path / "x.ms", lambda x: 1 + 0 * x)
    with core_ms_write.open_table(ms, readonly=False) as t:
        data = t.getcol("DATA") * np.float32(1.3)
        data[t.getcol("FIELD_ID") == 0] *= np.float32(0.84)
        t.putcol("DATA", data)
    summary = apply_summary(tmp_path, ms, refined(applied, behind_f))
    (record,) = summary["flux_scale"]
    ratios = [b["ratio"] for b in record["measured_over_model"]]
    np.testing.assert_allclose(ratios, 1 / 0.84, atol=0.01)
    assert len([w for w in summary["warnings"] if "3C286" in w]) == 1


def test_a_chain_too_complex_to_judge_says_so():
    chain_terms = terms(refined(["K1", "G1", "B1"]))
    assert flux_check.unscaled(chain_terms, ["K1", "G1", "B1"]) is None
    assert flux_check.unscaled(chain_terms, ["K1", "G1", "B0"]) is None
    # Without a bandpass the scale is not what is judged, and G0 is no G1.
    assert flux_check.unscaled(chain_terms, ["K1", "G1"]) == flux_check.NO_TRANSFER
    # Both gains: the raw scale twice.
    twice = flux_check.unscaled(chain_terms, ["K1", "G0", "G1", "B1"])
    assert twice == flux_check.TOO_COMPLEX


def test_what_a_gain_was_solved_behind_counts():
    # The gain calibrator's own G beside the primary's undoes the scale.
    own = CONFIG.replace(SECONDARY_F, "{type: G, name: Gs, preapply: [K, G, B]}")
    assert flux_check.unscaled(terms(own), ["K", "G", "B"]) is None
    assert flux_check.unscaled(terms(own), ["K", "G", "Gs", "B"])
    # G solved after B leaves B's amplitudes to B.
    text, _ = chain("ap", "ap", "before")
    assert flux_check.unscaled(terms(text), ["K", "F", "B"]) is None
    assert flux_check.unscaled(terms(text), ["K", "F"])
    # F solved beside B, with G phase only: B's antenna amplitudes come in twice.
    text, _ = chain("p", "ap", "after")
    beside = terms(text.replace("0], preapply: [K, B]", "0], preapply: [K]"))
    assert beside["secondary"]["terms"][0]["preapply"] == ["K"]
    assert flux_check.unscaled(beside, ["K", "F", "B"]) == flux_check.TOO_COMPLEX
    # A normalised B (not ported yet) takes no amplitude.
    normal = terms(chain("p", "ap", "after")[0])
    normal["primary"]["terms"][2]["solnorm"] = True
    assert flux_check.unscaled(normal, ["K", "G", "B"])


@pytest.mark.parametrize("snr, compared", [(5, False), (30, True)])
def test_a_noisy_part_is_not_compared(tmp_path, snr, compared):
    """The noise is per row, hand and part of the band, as `MIN_SNR` counts it."""
    ms = ideal(tmp_path / "x.ms")
    part = np.array_split(np.arange(filled(ms).freqs[0].size), flux_check.BLOCKS)[0]
    rng = np.random.default_rng(5)

    def noise(data, flag):
        flux = np.abs(data).max()
        size = (len(data), len(part), 4, 2)
        z = rng.standard_normal(size) @ np.array([1, 1j])
        data[:, part] += flux * np.sqrt(len(part)) / snr * z

    records, warnings = filled(ms, noise).result()
    first, *rest = records[0]["measured_over_model"]
    assert not warnings and all(b["ratio"] is not None for b in rest)
    if compared:
        assert first["ratio"] == pytest.approx(1, abs=0.02)
    else:
        assert first["ratio"] is None
        assert first["not_compared"] == flux_check.LOW_SNR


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
        # the repository's own predictor, which snelclean's convention follows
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
