# SPDX-License-Identifier: MIT
"""Check the public snelkat 0.7.0 defaults behind the M6 round 4 amendment."""

from inspect import signature

import snel
from snel import core_weights as w


def test_grid_options_public_defaults_070():
    assert snel.__version__ == "0.7.0"
    assert signature(w.padded_size).parameters["padding"].default.hex() == (1.2).hex()
    assert w.padded_size(512) == 616
    for func in (w.grid_shape, w.imaging_weights):
        assert signature(func).parameters["super_weight"].default.hex() == (1.0).hex()
    level, size = signature(w.imaging_weights).parameters["rank_filter"].default
    assert level.hex() == (3.0).hex()
    assert size == 16

    # Move only the fourth sample across each edge of the first cell's window.
    cases = [(-9, 1.0), (-8, 0.9375), (3, 0.9375), (7, 0.9375), (8, 1.0)]
    for offset, expected in cases:
        args = (
            [[x + 0.125, 2.125, 0] for x in (0, 1, 2, offset)],
            [1.0],
            [[1], [10], [20], [10]],
            [1] * 4,
        )
        opts = dict(mode="uniform", width=64, height=64, pixel_scale=1 / 64)
        omitted = w.imaging_weights(*args, **opts)
        explicit = w.imaging_weights(
            *args, **opts, super_weight=1.0, rank_filter=(3.0, 16)
        )
        assert omitted["grid"].shape == (32, 64)
        assert omitted["weights"][0, 0] == expected, offset
        for key in ("grid", "weights"):
            a, b = omitted[key], explicit[key]
            assert a.dtype == b.dtype and a.shape == b.shape, (offset, key)
            assert a.tobytes() == b.tobytes(), (offset, key)
        print(offset, omitted["weights"][0, 0].item())


if __name__ == "__main__":
    test_grid_options_public_defaults_070()
