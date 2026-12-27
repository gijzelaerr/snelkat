# SPDX-License-Identifier: MIT
"""The flux scale of the corrected data on 3C286 and 3C138 (issue #615).

A flux scale transferred from another calibrator cannot be judged from that
calibrator's own corrected data. When `snel apply` also corrects 3C286 or 3C138,
their corrected Stokes I is compared with Perley and Butler (2017), and a
difference above `LIMIT` in any part of the band is a warning. Nothing is
changed: the check only reads the chunks that apply is about to write.
"""

import numpy as np

from . import applycal, core_ms, fluxstd

STANDARD = "Perley-Butler 2017"
# J2000 phase centres (rad) that count as the source; a field without a
# readable phase centre is known by its name.
SOURCES = {
    "3C286": tuple(np.deg2rad((202.784533, 30.509155))),
    "3C138": tuple(np.deg2rad((80.291192, 16.639459))),
}
RADIUS = np.deg2rad(1.0 / 60.0)
# The advice of a MeerKAT astronomer quoted in #615: beyond 10 %, look for RFI
# and for saturated gains.
LIMIT = 0.10
BLOCKS = 8  # equal parts of the band, as the table of #615
# Rows used per field and window. 5,000 rows of 0.3 Jy noise leave 0.004 Jy per
# channel, and a random choice does not favour a baseline or a time.
MAX_ROWS = 5_000
SLICE_ROWS = 512  # at a time, so the copies stay small beside apply's chunk
MIN_FILL = 0.1  # of the rows a channel, and of the channels a block, needs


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


class FluxCheck:
    """Sums corrected Stokes I of the 3C286 and 3C138 rows of `fields` (ids)
    in `ms`, given apply's chunks through `tap`."""

    def __init__(self, ms, fields, scans=None):
        info = applycal.ms_info(ms)
        self.names, self.freqs = info["fields"], info["chan_freq"]
        self.spw_of = np.asarray(info["spw_of_ddid"])
        self.sources = {}
        for f in fields:
            source = source_of(info["fields"][f], info["phase_dir"][f])
            if source is not None:
                self.sources[int(f)] = source
        self.sums = {}
        self.rows = np.zeros(0, np.int64)
        if not self.sources:
            return
        with core_ms.open_table(ms) as t:
            field = np.asarray(t.getcol("FIELD_ID"))
            keep = np.isin(field, list(self.sources))
            keep &= np.asarray(t.getcol("ANTENNA1")) != t.getcol("ANTENNA2")
            if scans is not None:
                keep &= np.isin(t.getcol("SCAN_NUMBER"), scans)
            spw = self.spw_of[np.asarray(t.getcol("DATA_DESC_ID"))]
        rng = np.random.default_rng(615)
        chosen = []
        for f in self.sources:
            for s in np.unique(spw[keep & (field == f)]):
                rows = np.flatnonzero(keep & (field == f) & (spw == s))
                if len(rows) > MAX_ROWS:
                    rows = np.sort(rng.choice(rows, MAX_ROWS, replace=False))
                chosen.append(rows)
                nchan = len(self.freqs[s])
                self.sums[f, int(s)] = [
                    len(rows), np.zeros(nchan), np.zeros(nchan, np.int64)
                ]  # fmt: skip
        if chosen:
            self.rows = np.sort(np.concatenate(chosen))
        self.field, self.spw = field[self.rows], spw[self.rows]

    def tap(self, fields=None):
        """The `tap` of an `applycal` call that corrects `fields` (None: all).
        Other fields' rows pass through that call unchanged, so they are not
        counted; a field corrected again starts from zero."""
        mine = [k for k in self.sums if fields is None or k[0] in fields]
        if not mine:
            return None
        for key in mine:
            self.sums[key][1][:] = 0
            self.sums[key][2][:] = 0

        def tap(start, out, flag):
            if flag is None:
                return
            lo, hi = np.searchsorted(self.rows, (start, start + len(out)))
            if lo == hi:
                return
            rows = self.rows[lo:hi] - start
            for key in mine:
                at = rows[(self.field[lo:hi] == key[0]) & (self.spw[lo:hi] == key[1])]
                for i in range(0, len(at), SLICE_ROWS):
                    part = at[i : i + SLICE_ROWS]
                    vis = 0.5 * (out[part, :, 0].real + out[part, :, 3].real)
                    good = ~(flag[part, :, 0] | flag[part, :, 3]).astype(bool)
                    good &= np.isfinite(vis)
                    self.sums[key][1] += np.where(good, vis, 0).sum(0, dtype=np.float64)
                    self.sums[key][2] += good.sum(0)

        return tap

    def result(self):
        """`(records, warnings)`: per field and window the measured over model
        ratio in `BLOCKS` parts of the band (the median over a part's
        channels; None without enough unflagged data)."""
        records, warnings = [], []
        for (f, s), (nrows, total, count) in self.sums.items():
            freq, source = self.freqs[s], self.sources[f]
            standard = fluxstd.model(source, STANDARD)
            if freq.min() < standard.valid_hz[0] or freq.max() > standard.valid_hz[1]:
                continue
            model = standard.stokes_i(freq)
            used = count >= max(1, MIN_FILL * nrows)
            ratio = np.full(len(freq), np.nan)
            ratio[used] = total[used] / count[used] / model[used]
            blocks = []
            for part in np.array_split(np.arange(len(freq)), min(BLOCKS, len(freq))):
                values = ratio[part][used[part]]
                enough = len(values) >= max(1, MIN_FILL * len(part))
                blocks.append(
                    {
                        "frequency_hz": float(freq[part].mean()),
                        "ratio": float(np.median(values)) if enough else None,
                    }
                )
            known = [b for b in blocks if b["ratio"] is not None]
            record = {
                "field": self.names[f],
                "source": source,
                "standard": STANDARD,
                "spw": s,
                "rows_used": nrows,
                "limit": LIMIT,
                "measured_over_model": blocks,
                "over_limit": False,
            }
            records.append(record)
            if not known:
                continue
            worst = max(known, key=lambda b: abs(b["ratio"] - 1))
            record["over_limit"] = abs(worst["ratio"] - 1) > LIMIT
            if record["over_limit"]:
                warnings.append(
                    f"apply: the corrected data of field {self.names[f]!r} give "
                    f"{source} {worst['ratio']:.2f} times its {STANDARD} flux density "
                    f"at {worst['frequency_hz'] / 1e6:.0f} MHz (window {s}, median over "
                    f"the band {np.median([b['ratio'] for b in known]):.2f}). The flux "
                    f"scale transferred to it is off by more than {LIMIT:.0%}, so other "
                    "fields may be off as well: check the flux calibrator's scans for "
                    "RFI and saturated gains, and its model (issue #615)"
                )
        return records, warnings
