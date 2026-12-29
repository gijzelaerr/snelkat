# SPDX-License-Identifier: MIT
"""Small-fixture doubles for the two private gain neighbours.

Use public column access, term packing, chunk loaders, averaging and gain
fit APIs. Assemble test-sized slices in RAM for one global gain solve.
The production gain field solver owns its own bounded replay and stopping.
"""

import numpy as np
from snel import _core, cal_apply, cal_chunks, cal_gain, core_ms


class _Field:
    def __init__(
        self,
        ms,
        rows,
        *,
        data_column,
        model,
        model_column,
        weight_column,
        sigma_column,
        tables,
        interp,
        nant,
        field_id,
        solved,
        freq,
        uvrange,
    ):
        assert solved == "B"
        self.ms, self.rows = ms, rows
        self.freq, self.nant = freq, nant
        with core_ms.open_table(ms) as table:
            self.meta = {
                name: table.getcol_rows(name, rows) for name in cal_gain.META_COLUMNS
            }
        self.auto = self.meta["ANTENNA1"] == self.meta["ANTENNA2"]
        self.flag_row = self.meta["FLAG_ROW"] | ~cal_gain.uvrange_keep(
            self.meta["UVW"], uvrange
        )
        self.model = model
        self.model_divided = False
        self.model_column = model_column
        self.data_column = data_column
        self.packed = (
            cal_apply.pack(tables, nant, field_id=field_id, interp=interp)
            if tables
            else None
        )
        self.weight = sigma_column if tables else weight_column
        self.cells = [data_column, "FLAG"]
        if model is None:
            self.cells.append(model_column)
        if self.weight is not None:
            self.cells.append(self.weight)

    def prepare(self, pos, cols, chans=None):
        band = slice(None) if chans is None else chans
        data = cols[self.data_column]
        flag = cols["FLAG"]
        if self.model is None:
            sky = cols[self.model_column]
        else:
            shape = (len(self.rows), len(self.freq), 4)
            sky = np.broadcast_to(self.model, shape)[pos, band]
        sky = np.ascontiguousarray(sky, np.complex64)
        if self.packed is not None:
            changed = np.empty(sky.shape, np.complex64)
            mask = np.empty(sky.shape, np.uint8)
            _core.cal_apply(
                sky,
                np.ascontiguousarray(flag, np.uint8),
                self.meta["TIME"][pos],
                self.meta["ANTENNA1"][pos].astype(np.uint32),
                self.meta["ANTENNA2"][pos].astype(np.uint32),
                self.freq,
                self.nant,
                **self.packed,
                direction=cal_apply.DIRECTIONS["corrupt"],
                threads=4,
                out_data=changed,
                out_flags=mask,
                first_chan=band.start or 0,
            )
            sky, flag = changed, mask.view(bool)
            weight = cal_gain.sigma_weights(cols[self.weight], data.shape)
        elif self.weight is None:
            weight = np.ones(data.shape, np.float32)
        else:
            weight = cal_gain.over_channels(cols[self.weight], data.shape)
        data, sky, weight, flag = cal_gain.finite_cells(data, sky, weight, flag)
        skip = (self.flag_row | self.auto)[pos]
        row_w = cal_gain.row_weights(weight, flag, skip=skip)
        if self.model_divided:
            data, sky, weight, flag = cal_gain.model_divided(data, sky, weight, flag)
        return {
            "data": data,
            "model": sky,
            "weights": weight,
            "flag": flag,
            "row_w": row_w,
        }


def _solve_gain_field(
    fld,
    tb,
    *,
    nchan,
    per_channel,
    budget,
    what,
    average,
    nant,
    calmode,
    refant,
    refantmode,
    minsnr,
    minblperant,
    positions,
    casa_rules,
    max_iterations,
    stop_criterion,
    stop_fraction,
):
    assert per_channel and calmode == "ap"
    p, q = fld.meta["ANTENNA1"], fld.meta["ANTENNA2"]
    skip = fld.flag_row | fld.auto
    group = None
    if average:
        group = cal_chunks.Average(tb, p, q, skip)
        p, q, skip, tb = group.antenna1, group.antenna2, group.flag_row, group.time_bin
    chunks, block = cal_chunks.plan(
        tb, nchan, 4, budget, per_channel=per_channel, what=what, average=group
    )
    values = {}
    row_w = np.zeros(len(fld.rows))
    with core_ms.open_table(fld.ms) as reader:
        for chunk in chunks:
            args = (reader, fld.rows, chunk, fld.cells, fld.prepare, block)
            if group is None:
                piece = cal_chunks.load(*args)
                row_w[chunk.pos] = piece["row_w"]
            else:
                piece = cal_chunks.load_averaged(*args, group)
                row_w[piece["src"]] = piece["row_w"]
            for key in ("data", "model", "weights", "flag"):
                if key not in values:
                    values[key] = np.empty((len(tb), nchan, 4), piece[key].dtype)
                values[key][chunk.pos, chunk.chans] = piece[key]

    fit = cal_gain.solve(
        **values,
        flag_row=skip,
        antenna1=p,
        antenna2=q,
        time_bin=tb,
        nant=nant,
        freq_bin=np.arange(nchan),
        calmode=calmode,
        refant=refant,
        refantmode=refantmode,
        minsnr=minsnr,
        minblperant=minblperant,
        positions=positions,
        casa_rules=casa_rules,
        max_iterations=max_iterations,
        stop_criterion=stop_criterion,
        stop_fraction=stop_fraction,
    )
    return fit, row_w
