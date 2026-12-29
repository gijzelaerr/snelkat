# SPDX-License-Identifier: MIT
"""Standalone tests. Also runnable directly with NumPy when pytest is absent."""

import sys
from pathlib import Path

import numpy as np

if __package__:
    from . import core
    from . import core_weights as w
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from m6 import core
    from m6 import core_weights as w


def test_strided_inputs_and_independent_defaults():
    uvw = np.zeros((3, 4), "f4")[:, :3]
    q = np.array([[1, 9], [10, 2], [100, 3]], "f8")[:, :1]
    uvw[2, 0] = 1000
    for width, height, shape in [
        (None, None, (308, 616)),
        (10, None, (308, 10)),
        (None, 10, (5, 616)),
    ]:
        result = w.imaging_weights(
            uvw, [1], q, [2, 1, 0], "uniform", width=width, height=height
        )
        assert list(result) == ["weights", "sums", "grid"]
        assert result["grid"].shape == shape
        assert (
            result["weights"].tobytes() == np.array([1 / 11, 1 / 11, 0], "f4").tobytes()
        )
        assert type(result["sums"]["count"]) is int
    result = w.imaging_weights(uvw, [1], q, [1, 1, 1], "uniform", rank_filter=None)
    assert (
        result["weights"].tobytes()
        == np.array([1 / 11, 1 / 11, 1 / 100], "f4").tobytes()
    )


def test_wavelength_extended_division():
    freq = np.linspace(856e6, 1711791015.625, 4097).reshape(17, 241)
    result = w.wsclean_wavelengths(freq)
    assert result.dtype == np.float64 and result.shape == freq.shape
    reference = np.divide(299792458, freq, dtype=np.longdouble).astype("f8")
    assert result.tobytes() == reference.tobytes()


def test_empty_grid_shape_is_queryable_but_imaging_rejects_it():
    for width, height in [(1, 616), (616, 1), (1, 1)]:
        assert 0 in w.grid_shape(width, height, 3.0)
        with np.testing.assert_raises_regex(RuntimeError, "code 1"):
            w.imaging_weights(
                [[0, 0, 0]], [1], [[1]], [1], width=width, height=height, super_weight=3
            )


def test_invalid_yy_cannot_poison_density():
    data = np.ones((4, 4), "c8")
    data[1, 3] = complex(0, np.inf)
    flags = np.zeros_like(data, "u1")
    flags[[0, 2], 3] = 1
    q = np.ones_like(data, "f4")
    q[:, 0] = [-1, np.nan, -0.0, 1]
    _, weights = w.stokes_i(data, q, flags)
    assert weights.tobytes() == np.array([0, 0, 0, 4], "f4").tobytes()
    for mode in ("uniform", "briggs"):
        result = w.imaging_weights(
            np.zeros((4, 3)), [1], weights[:, None], [1] * 4, mode
        )
        assert np.isfinite(result["grid"]).all()
        assert result["sums"]["count"] == 1


def test_stokes_axes_flags_and_mismatch():
    shape = (2, 3, 4)
    data = np.ones(shape, "c8")
    data[..., 0] = 1 + 2j
    data[..., 3] = 3 - 2j
    data[1, 2, 0] = np.nan
    q = np.full(shape, 2.0)
    q[0, 1, 3] = 0.5
    flags = np.zeros(shape, bool)
    flags[0, 0, 3] = True
    z, weight = w.stokes_i(data[:, ::-1], q[:, ::-1], flags[:, ::-1])
    assert z.dtype == np.complex64 and weight.dtype == np.float32
    assert z.shape == weight.shape == (2, 3)
    assert z.tobytes() == np.array([[2, 2, 2], [0, 2, 2]], "c8").tobytes()
    assert weight.tobytes() == np.array([[8, 2, 0], [0, 8, 8]], "f4").tobytes()
    with np.testing.assert_raises(ValueError):
        w.stokes_i(data, q[:1], flags)
    with np.testing.assert_raises(ValueError):
        w.stokes_i(data, q, flags[:, :1])


def test_extension_lengths_before_writing():
    a = np.ones(4, "f4")
    mask = np.ones(4, "u1")
    out = np.array([5, 6], "f4")
    weight = np.array([7], "f4")
    with np.testing.assert_raises(ValueError):
        core.stokes_i(1, a, a, mask, out, weight)
    assert out.tolist() == [5, 6] and weight.tolist() == [7]
    with np.testing.assert_raises(ValueError):
        core.imaging_weights(
            2,
            1,
            np.ones((2, 3)),
            np.ones(1),
            a[:2],
            mask[:2],
            1,
            0.5,
            8,
            8,
            0.125,
            0.125,
            1.0,
            3.0,
            16,
            out,
            np.zeros(31),
            None,
        )
    assert out.tolist() == [5, 6]


def test_native_and_numpy_maxima():
    result = w.imaging_weights([[0, 0, 0]], [1], [[np.nan]], [1], "uniform")
    assert result["sums"]["max_gridded_weight"] == 0
    assert np.isnan(w.weight_sums([[np.nan]], result["weights"])["max_gridded_weight"])
    with np.testing.assert_raises(ValueError):
        w.weight_sums(np.ones((2, 2)), np.ones(4))


def test_large_standalone_sums():
    q = np.ones(70000, "f4")
    q[0] = 2**54
    factors = np.ones_like(q)
    factors[1::4] = 0
    values = w.weight_sums(q, factors)
    products = (q * factors).astype("f8")
    expected = np.array([q[products != 0].astype("f8").sum(), products.sum()])
    assert np.array(list(values.values())[:2]).tobytes() == expected.tobytes()


if __name__ == "__main__":
    try:
        for name, test in list(globals().items()):
            if name.startswith("test_"):
                test()
                print(name, "ok")
    except BaseException as exc:  # noqa: BLE001 - no tracebacks in the wheel environment
        print(type(exc).__name__, str(exc))
        sys.exit(1)
