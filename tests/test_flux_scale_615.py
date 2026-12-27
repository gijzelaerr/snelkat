# SPDX-License-Identifier: MIT
"""Issue #615: `snel apply` compares its corrected 3C286 and 3C138 with Perley
and Butler (2017) and warns beyond 10 %."""

import json

import numpy as np
import pytest
from snel import core_ms, core_ms_write, flux_check, fluxstd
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


def apply_summary(tmp_path, ms):
    (tmp_path / "strategy.yaml").write_text(STRATEGY, encoding="utf-8")
    config = tmp_path / "config.yaml"
    config.write_text(CONFIG, encoding="utf-8")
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


def test_sums_do_not_depend_on_chunks_or_repeats(tmp_path, monkeypatch):
    ms = source_ms(tmp_path / "x.ms", lambda x: 1.2 + 0 * x)
    monkeypatch.setattr(flux_check, "MAX_ROWS", 40)
    with core_ms.open_table(ms) as t:
        data, flag = t.getcol("DATA"), t.getcol("FLAG")
    check = flux_check.FluxCheck(ms, [0, 1])
    assert len(check.rows) == 40
    seen = []
    for step in (len(data), 7, 7):
        tap = check.tap([1])
        for start in range(0, len(data), step):
            tap(start, data[start : start + step], flag[start : start + step])
        seen.append(check.result()[0])
    assert seen[1] == seen[2]
    for a, b in zip(*(s[0]["measured_over_model"] for s in seen[:2]), strict=True):
        assert a["ratio"] == pytest.approx(b["ratio"], rel=1e-12)
    assert check.tap([0]) is None
    # Without unflagged data there is no ratio and no warning.
    check.tap([1])(0, data, np.ones_like(flag))
    records, warnings = check.result()
    assert not warnings and records[0]["measured_over_model"][0]["ratio"] is None
