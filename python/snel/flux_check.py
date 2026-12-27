# SPDX-License-Identifier: MIT
"""The flux scale of the corrected data on 3C286 and 3C138 (issue #615).

A flux scale transferred from another calibrator cannot be judged from that
calibrator's own corrected data. When `snel apply` also corrects 3C286 or 3C138
with tables that carry such a scale (`unscaled`), their corrected Stokes I is
compared with Perley and Butler (2017), and a difference above `LIMIT` in any
part of the band is a warning. Nothing is changed: the check only reads the
chunks that apply is about to write.

Per row and part of the band the visibilities are divided by the model of a point
source at the catalogue position, averaged over the channels, and their
amplitude taken; the ratio is the median over the rows. So neither a phase centre
off the source nor a phase left by the transfer (one per antenna and hand)
changes the ratio.
"""

import numpy as np

from . import applycal, core_ms, fluxstd, lightcurve

STANDARD = "Perley-Butler 2017"
# J2000 positions (rad). A field is one of these when its phase centre is
# within `RADIUS`, or, without a readable phase centre, by its name.
SOURCES = {
    "3C286": tuple(np.deg2rad((202.784533, 30.509155))),
    "3C138": tuple(np.deg2rad((80.291192, 16.639459))),
}
RADIUS = np.deg2rad(1.0 / 60.0)
LIGHTSPEED = 299_792_458.0
# The advice of a MeerKAT astronomer quoted in #615: beyond 10 %, look for RFI
# and for saturated gains.
LIMIT = 0.10
BLOCKS = 8  # equal parts of the band, as the table of #615
# Rows used per field and window. The median of 5,000 amplitudes is good to well
# under 1 %, and a random choice does not favour a baseline or a time.
MAX_ROWS = 5_000
SLICE_ROWS = 512  # at a time, so the copies stay small beside apply's chunk
# A row counts in a part of the band with at least half of its channels, so the
# ratio stands for the part and not for one edge of it. The rows only add up
# noise, so a tenth of them is enough.
MIN_CHANNELS = 0.5
MIN_ROWS = 0.1

NO_TRANSFER = "the tables applied to it do not carry the primary calibrator's scale"
NO_COVER = "a table has no solution for this field and window"
NO_CENTRE = "the field has no readable phase centre"
NO_MODEL = f"outside the range of {STANDARD}"


def source_of(name, phase_dir):
    """`3C286`, `3C138` or None for a field."""
    if np.all(np.isfinite(phase_dir)):
        for source, position in SOURCES.items():
            if applycal.separation(phase_dir, position) <= RADIUS:
                return source
        return None
    source = fluxstd.ALIASES.get(str(name), str(name))
    if source == "J0521+1638":
        source = "3C138"
    return source if source in SOURCES else None


def unscaled(calibrate, names):
    """Why the CASA tables `names` of the `calibrate` section do not give data
    on the primary calibrator's flux scale, or None when they do: that takes
    an F term, or a primary G with amplitudes, or a primary B that is neither
    normalised nor solved after such a G; and every term with amplitudes that it
    was solved behind must be applied too (F after B without B is no scale)."""
    primary = {t["name"]: t for t in calibrate["primary"]["terms"]}
    terms = {t["name"]: t for t in calibrate["secondary"]["terms"]} | primary

    def amplitude(name):
        term = terms.get(name, {})
        if term.get("type") in ("G", "F"):
            return term.get("calmode") != "p"
        return term.get("type") == "B"

    for name in names:
        if not amplitude(name):
            continue
        term = terms[name]
        behind = [p for p in term["preapply"] if amplitude(p)]
        if any(p not in names for p in behind):
            continue
        if term["type"] == "F" or (term["type"] == "G" and name in primary):
            return None
        if term["type"] == "G":
            continue
        behind_g = any(terms[p]["type"] == "G" for p in behind)
        if name in primary and not term.get("solnorm") and not behind_g:
            return None
    return NO_TRANSFER


class FluxCheck:
    """The amplitudes of the corrected 3C286 and 3C138 rows of `fields` (ids)
    in `ms`, given apply's chunks through `tap`."""

    def __init__(self, ms, fields, scans=None):
        info = applycal.ms_info(ms)
        self.names, self.freqs = info["fields"], info["chan_freq"]
        self.sources = {}
        for f in fields:
            source = source_of(info["fields"][f], info["phase_dir"][f])
            if source is not None:
                self.sources[int(f)] = source
        self.skipped = {}  # (field, window): why it is not compared
        self.sums = {}  # (field, window): what `_prepare` gives
        if not self.sources:
            return
        spw_of = np.asarray(info["spw_of_ddid"])
        with core_ms.open_table(ms) as t:
            field = np.asarray(t.getcol("FIELD_ID"))
            keep = np.isin(field, list(self.sources))
            keep &= np.asarray(t.getcol("ANTENNA1")) != t.getcol("ANTENNA2")
            keep &= ~np.asarray(t.getcol("FLAG_ROW"), bool)
            if scans is not None:
                keep &= np.isin(t.getcol("SCAN_NUMBER"), scans)
            spw = spw_of[np.asarray(t.getcol("DATA_DESC_ID"))]
            rng = np.random.default_rng(615)
            for f, source in self.sources.items():
                for s in np.unique(spw[keep & (field == f)]):
                    rows = np.flatnonzero(keep & (field == f) & (spw == s))
                    if len(rows) > MAX_ROWS:
                        rows = np.sort(rng.choice(rows, MAX_ROWS, replace=False))
                    self._prepare(
                        t, f, int(s), rows, source, info["phase_dir"][f], self.freqs[s]
                    )

    def _prepare(self, table, f, s, rows, source, centre, freq):
        key = f, s
        standard = fluxstd.model(source, STANDARD)
        low, high = standard.valid_hz
        if freq.min() < low or freq.max() > high:
            self.skipped[key] = NO_MODEL
        elif not np.all(np.isfinite(centre)):
            # the phase across a part of the band is then unknown
            self.skipped[key] = NO_CENTRE
        parts = np.array_split(np.arange(len(freq)), min(BLOCKS, len(freq)))
        delay = np.zeros(len(rows))
        if key not in self.skipped:
            uvw = np.concatenate(
                [
                    np.asarray(
                        table.getcol_rows("UVW", rows[i : i + SLICE_ROWS]), float
                    )
                    for i in range(0, len(rows), SLICE_ROWS)
                ]
            )
            x, y = lightcurve.lm_from_radec(*SOURCES[source], *centre)
            n = np.sqrt(1.0 - x * x - y * y)
            delay = uvw @ np.array([x, y, n - 1.0], float) / LIGHTSPEED
        self.sums[key] = {
            "rows": rows,
            "delay": delay,
            "parts": parts,
            "model": standard.stokes_i(freq),
            "ratio": np.full((len(rows), len(parts)), np.nan, np.float32),
        }

    def tap(self, groups):
        """The `tap` of an `applycal` call that corrects `groups`, a list of
        (fields, why their data are not on the primary's flux scale or None).
        A field corrected again starts anew."""
        mine = []
        for fields, reason in groups:
            for key, entry in self.sums.items():
                if key[0] not in fields:
                    continue
                if self.skipped.get(key) in (NO_TRANSFER, NO_COVER):
                    del self.skipped[key]
                if reason is not None:
                    self.skipped.setdefault(key, reason)
                entry["ratio"][:] = np.nan
                if key not in self.skipped:
                    mine.append(key)
        if not mine:
            return None

        def tap(start, out, flag):
            if flag is None:
                return
            for key in mine:
                rows = self.sums[key]["rows"]
                lo, hi = np.searchsorted(rows, (start, start + len(out)))
                for i in range(lo, hi, SLICE_ROWS):
                    j = min(hi, i + SLICE_ROWS)
                    at = rows[i:j] - start
                    self._add(key, slice(i, j), out[at], flag[at])

        return tap

    def _add(self, key, at, vis, flag):
        entry, freq = self.sums[key], self.freqs[key[1]]
        hands = vis[:, :, (0, 3)]
        good = ~np.asarray(flag[:, :, (0, 3)], bool).any(-1)
        good &= np.isfinite(hands).all(-1)
        # The MS's phase of a source is exp(+2 pi i (u l + v m + w (n - 1)));
        # a point source at the catalogue position gives 1 after this.
        turn = np.exp(-2j * np.pi * entry["delay"][at, None] * freq[None, :])
        unit = np.where(good[..., None], hands, 0) * (turn / entry["model"])[..., None]
        for k, part in enumerate(entry["parts"]):
            count = good[:, part].sum(1)
            total = np.abs(unit[:, part].sum(1)).mean(-1)  # Stokes I: both hands
            entry["ratio"][at, k] = np.where(
                count >= max(1, MIN_CHANNELS * len(part)), total / np.maximum(count, 1),
                np.nan,
            )  # fmt: skip

    def uncovered(self, fields, entries):
        """`entries`: the `uncovered` of the summary of an apply on `fields`. Its
        rows were written without a correction (applycal, CASA's rule)."""
        missing = {(u["field"], int(u["spw"])) for u in entries}
        for f, s in self.sums:
            if f in fields and (self.names[f], s) in missing:
                self.skipped.setdefault((f, s), NO_COVER)

    def result(self):
        """`(records, warnings)`: per field and window the measured over model
        ratio in `BLOCKS` parts of the band (None without enough unflagged data),
        or why it was not compared."""
        records, warnings = [], []
        for (f, s), entry in self.sums.items():
            freq, source = self.freqs[s], self.sources[f]
            record = {
                "field": self.names[f],
                "source": source,
                "standard": STANDARD,
                "spw": s,
            }
            records.append(record)
            if (f, s) in self.skipped:
                record["not_compared"] = self.skipped[f, s]
                continue
            nrows, blocks = len(entry["rows"]), []
            for part, ratio in zip(entry["parts"], entry["ratio"].T, strict=True):
                known = ratio[np.isfinite(ratio)]
                enough = len(known) >= max(1, MIN_ROWS * nrows)
                blocks.append(
                    {
                        "frequency_hz": float(freq[part].mean()),
                        "ratio": float(np.median(known)) if enough else None,
                    }
                )
            record.update(
                rows_used=nrows,
                limit=LIMIT,
                measured_over_model=blocks,
                over_limit=False,
            )
            known = [b for b in blocks if b["ratio"] is not None]
            if not known:
                continue
            worst = max(known, key=lambda b: abs(b["ratio"] - 1))
            record["over_limit"] = abs(worst["ratio"] - 1) > LIMIT
            if record["over_limit"]:
                warnings.append(self._warning(record, worst, known))
        return records, warnings

    @staticmethod
    def _warning(record, worst, known):
        text = (
            f"apply: the corrected data of field {record['field']!r} give "
            f"{record['source']} {worst['ratio']:.2f} times its {STANDARD} flux density "
            f"at {worst['frequency_hz'] / 1e6:.0f} MHz (window {record['spw']}, median "
            f"over the band {np.median([b['ratio'] for b in known]):.2f}), more than "
            f"{LIMIT:.0%} off. The flux scale of the other fields may be off as well: "
            "check the flux calibrator's scans for RFI and saturated gains, and its "
            "model. About 9% too bright at the bottom of UHF with PKS 1934-638 as the "
            "flux calibrator is a known difference of unknown cause (issue #615)"
        )
        if record["source"] == "3C138":
            text += ". 3C138 itself varies, so this can also be the source and not the scale"
        return text
