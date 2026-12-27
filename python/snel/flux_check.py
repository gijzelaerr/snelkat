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
# The mean amplitude of a noisy visibility is too high by 1 / (2 snr^2): 0.5 % at
# 10, and 10 %, the whole limit, near 2.3. `snr` is of one row and hand in one
# part of the band, over the noise of the real or the imaginary part.
MIN_SNR = 10.0

NO_TRANSFER = "the tables applied to it do not carry the primary calibrator's scale"
TOO_COMPLEX = (
    "the calibration chain is too complex to judge whether the tables applied to it "
    "carry the primary calibrator's scale"
)
NO_COVER = "a table has no solution for this field and window"
NO_CENTRE = "the field has no readable phase centre"
LOW_SNR = f"signal-to-noise ratio of a row under {MIN_SNR:g}"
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
    on the primary calibrator's flux scale, or None when they do.

    Each table's amplitudes hold a multiple of two unknowns: the raw scale of the
    data (`raw`) and the flux density of the secondary, which is solved against
    1 Jy (`own`). A solve takes what its pre-applied tables leave; a phase-only
    or normalised one takes nothing. `fluxscale` gives an F table the mean
    amplitude of the primary's last G, whatever F's own `calmode`: with a
    phase-only G an F carries no scale. A phase-only F of a G with amplitudes does,
    but not each antenna's own amplitude, so its ratio is as good as these are equal. The data are on the primary's scale when
    the applied tables hold `raw` once and `own` not at all, and when the
    amplitudes that an applied gain was solved behind, or a later solve in their
    place, are applied too (F after B without B leaves the bandpass). Other chains
    are not guessed at: `TOO_COMPLEX`."""
    primary = {t["name"]: t for t in calibrate["primary"]["terms"]}
    terms = {t["name"]: t for t in calibrate["secondary"]["terms"]} | primary
    last_g = [t["name"] for t in primary.values() if t["type"] == "G"][-1:]

    def amplitude(term):
        if term.get("type") in ("G", "F"):
            return term.get("calmode") != "p"
        return term.get("type") == "B"

    def level(name):
        """(raw, own) of a table's amplitudes."""
        term = terms.get(name, {})
        if term.get("type") == "F":
            return level(last_g[0]) if last_g else (0, 0)
        if not amplitude(term) or (term["type"] == "B" and term.get("solnorm")):
            return 0, 0
        raw, own = total(term["preapply"])
        return 1 - raw, (name not in primary) - own

    def total(names):
        levels = [level(name) for name in names]
        return sum(x[0] for x in levels), sum(x[1] for x in levels)

    raw, own = total(names)
    if raw == 0 or own != 0:
        return NO_TRANSFER
    if raw != 1:
        return TOO_COMPLEX
    for name in names:
        term = terms.get(name, {})
        if term.get("type") not in ("G", "F"):
            continue
        behind = [p for p in term["preapply"] if amplitude(terms.get(p, {}))]
        for p in behind:
            if p in names:
                continue
            # A later solve of the same type and level takes its place: B1,
            # solved behind the G1 that was solved behind B0 (a refined bandpass).
            kind = terms[p]["type"]
            others = [
                n for n in names if n != name and terms.get(n, {}).get("type") == kind
            ]
            if not any(level(n) == level(p) for n in others):
                return TOO_COMPLEX if others or kind != "B" else NO_TRANSFER
        # An F with amplitudes must have been left as much as its G was, or the
        # antennas' amplitudes come in twice (F beside B, not after it).
        twice = 1 - total(behind)[0] != level(name)[0]
        if term["type"] == "F" and amplitude(term) and twice:
            return TOO_COMPLEX
    return None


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
            "noise": np.full((len(rows), len(parts)), np.nan, np.float32),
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
                if self.skipped.get(key) in (NO_TRANSFER, TOO_COMPLEX, NO_COVER):
                    del self.skipped[key]
                if reason is not None:
                    self.skipped.setdefault(key, reason)
                entry["ratio"][:] = entry["noise"][:] = np.nan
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
            enough = count >= max(1, MIN_CHANNELS * len(part))
            mean = np.abs(unit[:, part].sum(1)) / np.maximum(count, 1)[:, None]
            # Stokes I: both hands
            entry["ratio"][at, k] = np.where(enough, mean.mean(-1), np.nan)
            # The scatter over the channels gives the noise of that mean.
            power = (np.abs(unit[:, part]) ** 2).sum(1) / np.maximum(count, 1)[:, None]
            scatter = np.maximum(power - mean**2, 0).mean(-1)
            entry["noise"][at, k] = np.where(
                enough & (count > 1),
                np.sqrt(scatter / np.maximum(count - 1, 1) / 2),
                np.nan,
            )

    def uncovered(self, fields, entries):
        """`entries`: the `uncovered` of the summary of an apply on `fields`. Its
        rows were written without a correction (applycal, CASA's rule)."""
        missing = {(u["field"], int(u["spw"])) for u in entries}
        for f, s in self.sums:
            if f in fields and (self.names[f], s) in missing:
                self.skipped.setdefault((f, s), NO_COVER)

    def result(self):
        """`(records, warnings)`: per field and window the measured over model
        ratio in `BLOCKS` parts of the band (None without enough unflagged data,
        or with `not_compared` when these are too noisy), or why it was not compared."""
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
            for part, ratio, noise in zip(
                entry["parts"], entry["ratio"].T, entry["noise"].T, strict=True
            ):
                known, noise = ratio[np.isfinite(ratio)], noise[np.isfinite(noise)]
                block = {"frequency_hz": float(freq[part].mean()), "ratio": None}
                blocks.append(block)
                if len(known) < max(1, MIN_ROWS * nrows):
                    continue
                middle = float(np.median(known))
                # A part of one channel has no scatter, so no estimate.
                if len(noise) and middle < MIN_SNR * np.median(noise):
                    block["not_compared"] = LOW_SNR
                else:
                    block["ratio"] = middle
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
