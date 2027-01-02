# SPDX-License-Identifier: MIT
"""Runnable with pytest or the source-suppressing unittest entry point."""

import unittest
from unittest import mock

import _core
import core_grid as driver
import core_wgridder as g
import numpy as np
from cases import Case
from gates import adjoint, bits, compare, decide, error, norms
from products import declare_small, products
from reference import direct, extended
from replay import limits

C = 299792458.0
S = 32


def fixture(seed=3, nrow=40, freq=(1e9, 1.3e9), wmax=600.0, meta=False, eps=1e-9):
    rng = np.random.default_rng(seed)
    f = np.array(freq)
    dx = 0.2 / S
    top = max(f) / C
    uvw = np.stack(
        [
            rng.uniform(-0.45, 0.45, nrow) / dx / top,
            rng.uniform(-0.45, 0.45, nrow) / dx / top,
            rng.uniform(-wmax, wmax, nrow) / top,
        ],
        axis=1,
    )
    shape = (nrow, len(f))
    if meta:
        w = rng.uniform(0.5, 1.5, shape)
        x = rng.normal(size=(S, S))
    z = rng.normal(size=shape) + 1j * rng.normal(size=shape)
    if not meta:
        w = rng.uniform(0.5, 1.5, shape)
        x = np.random.default_rng(1).standard_normal((S, S))
    return Case(
        str(seed),
        {
            "uvw": uvw,
            "freq": f,
            "pixsize_x": dx,
            "pixsize_y": dx,
            "epsilon": eps,
            "wgt": w,
        },
        z,
        x,
    )


def metamorphic(seed=423, wmax=400.0):
    return fixture(seed, 50, (1e9, 1.2e9, 1.4e9), wmax, True, 1e-10)


class Interface(unittest.TestCase):
    def setUp(self):
        self.kw = {
            "uvw": np.zeros((1, 3)),
            "freq": np.array([C]),
            "pixsize_x": 0.01,
            "pixsize_y": 0.01,
            "epsilon": 1e-9,
        }
        self.d = dict(self.kw, vis=np.ones((1, 1), complex), npix_x=8, npix_y=6)

    def test_info_options_and_kernel(self):
        self.assertEqual(
            g._options(8, 6, 0.01, 0.01, 1e-9, {}),
            [8, 6, 0.01, 0.01, 1e-9, 0, 0, 1.1, 2.6, 1, 0, 0, 0, 0, 1, -1, 0, 0],
        )
        a, info = g.vis2dirty(**self.d, return_info=True)
        self.assertEqual(tuple(info), g.INFO_NAMES)
        self.assertEqual([type(v) for v in info.values()], [int] * 6 + [float] * 8)
        self.assertEqual(a.shape, (8, 6))
        rows = g.kernel_table()
        self.assertTrue(rows)
        self.assertEqual(g.kernel_row(info["kernel_index"])[0], info["supp"])
        self.assertEqual(
            [type(v) for v in rows[0]], [int, float, float, float, float, int, bool]
        )
        self.assertIsNone(g.kernel_row(len(rows)))
        self.assertIsNone(g.kernel_row(-1))
        self.assertTrue(bits(a, g.vis2dirty(**self.d, kernel=(-1, 3, 5))))
        with self.assertRaises(TypeError):
            g.vis2dirty(**self.d, foo=True)
        with self.assertRaises(TypeError):
            g.vis2dirty(self.d)
        with self.assertRaises(ValueError):
            g.dirty_psf(**self.d, wgt2=np.ones((1, 1)))

    def test_invalid(self):
        for change in [
            {"freq": []},
            {"freq": [[1]]},
            {"freq": [0]},
            {"freq": [-1]},
            {"freq": [np.inf]},
            {"uvw": [1, 2, 3]},
            {"npix_y": 0},
            {"npix_x": 5},
            {"pixsize_x": 0},
            {"pixsize_y": np.nan},
            {"epsilon": 0},
            {"epsilon": np.nan},
            {"epsilon": 1e-14},
            {"sigma_max": 1.0},
            {"kernel": (50, 16, 16)},
            {"kernel": (0, 9, 16)},
            {"kernel": (0, 8, 4)},
            {"vis": np.zeros(1)},
            {"mask": np.ones((2, 2))},
            {"wgt": np.ones((1, 2))},
        ]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                g.vis2dirty(**(self.d | change))
        for override in [(99999, 2, 2), (0, 7, 8), (0, 8, 4)]:
            d, p, info = g.dirty_psf(
                **self.d, wgt=np.zeros((1, 1)), kernel=override, return_info=True
            )
            self.assertTrue(bits(d, np.zeros_like(d)) and bits(p, np.zeros_like(p)))
            self.assertEqual(info["nvis"], 0)
        with self.assertRaisesRegex(ValueError, "too many w planes"):
            g.vis2dirty(**(self.d | {"freq": [np.inf]}))

    def test_nonfinite_geometry(self):
        for patch0 in [
            {"center_x": np.inf},
            {"center_y": np.nan},
            {"pixsize_x": np.inf},
            {"freq": [np.nan]},
        ]:
            d = g.vis2dirty(**(self.d | patch0))
            v = g.dirty2vis(**(self.kw | patch0), dirty=np.ones_like(d))
            self.assertFalse(np.isfinite(d).all())
            self.assertFalse(np.isfinite(v).all())

    def test_horizon_and_outer_phase(self):
        k = self.kw | {"pixsize_x": 0.25, "pixsize_y": 0.25}
        z = np.ones((1, 1), complex)
        dim = {"npix_x": 8, "npix_y": 6}
        d = g.vis2dirty(**k, **dim, vis=z, divide_by_n=True)
        self.assertTrue(np.isposinf(d[0, 3]))
        self.assertEqual(d[0, 0], 0.0)
        for loc in [(0, 0), (0, 3), (1, 3)]:
            x = np.zeros_like(d)
            x[loc] = 1
            v = g.dirty2vis(**k, dirty=x, divide_by_n=True)
            self.assertTrue(np.isnan(v.real).all() and np.isnan(v.imag).all())
        k.update(uvw=np.array([[0.0, 0.0, 0.31]]))
        d = g.vis2dirty(**k, **dim, vis=z)
        self.assertAlmostEqual(
            d[0, 0], np.cos(2 * np.pi * 0.31 * (-1 - 0.75)), places=10
        )
        flat = g.vis2dirty(**k, **dim, vis=z, divide_by_n=True, do_wgridding=False)
        np.testing.assert_allclose(flat, 1, atol=1e-10, rtol=0)
        # Outside the disc, no exactly horizontal pixel on this shifted grid.
        k.update(center_x=-0.011)
        x = np.zeros_like(d)
        x[0, 0] = 2.0
        self.assertTrue(np.all(g.dirty2vis(**k, dirty=x, divide_by_n=True) == 0))

    def test_mixed_and_fits(self):
        a = fixture(21, 50, eps=1e-7)
        z = a.z.astype("c8")
        w = a.kw["wgt"].astype("f4")
        w[3, 1] = 0
        kw = a.kw | a.dims | {"vis": z, "wgt": w}
        b = np.random.default_rng(1).uniform(size=w.shape).astype("f4")
        self.assertIs(g._array(z, z.shape, g.VIS_KIND, "c16"), z)
        self.assertIs(g._array(w, w.shape, g.WGT_KIND, "f8"), w)
        self.assertEqual(g.vis2dirty(**(kw | {"vis": z[:, ::-1]})).dtype, np.float64)
        for single in (True, False):
            dt, ct = ("f4", "c8") if single else ("f8", "c16")
            kw["epsilon"] = 1e-4 if single else 1e-7
            for other in (None, b, b.astype("f8")):
                d, p = g.dirty_psf(**kw, wgt2=other, single=single)
                cast = kw | {
                    "vis": z.astype(ct),
                    "wgt": (w if other is None else w * other).astype(dt),
                }
                self.assertTrue(bits(g.vis2dirty(**cast), d))
                self.assertTrue(
                    bits(g.vis2dirty(**(cast | {"vis": np.ones_like(z, dtype=ct)})), p)
                )
            fit = g.fits_image(
                a.kw["uvw"], a.kw["freq"], z, w, S, S, 30, kw["epsilon"], single, b
            )
            d, p = g.dirty_psf(
                **(kw | {"pixsize_x": 30 * g.ARCSEC, "pixsize_y": 30 * g.ARCSEC}),
                flip_v=True,
                flip_w=True,
                wgt2=b,
                single=single,
            )
            self.assertTrue(bits(fit["dirty"], (d.T / p[16, 16]).astype("f8")))
            self.assertTrue(bits(fit["psf"], (p.T / p[16, 16]).astype("f8")))
            self.assertEqual(fit["info"], fit["info_psf"])

    def test_strided_and_zero_factors(self):
        a = fixture(21, 50)
        w = a.kw["wgt"].astype("f4")[:, ::-1]
        b = np.random.default_rng(2).uniform(size=w.shape).astype("f4")[:, ::-1]
        kw = a.kw | a.dims | {"vis": a.z, "wgt": w}
        for second in [b, b.astype("f8")]:
            d, p = g.dirty_psf(**kw, wgt2=second)
            x, y = g.dirty_psf(**(kw | {"wgt": w * second}))
            self.assertTrue(bits(d, x) and bits(p, y))
        w[0] = 0
        b[0] = np.nan
        a.kw["uvw"][0] = np.inf
        for second in [b, b.astype("f8")]:
            d, p = g.dirty_psf(**kw, wgt2=second)
            self.assertTrue(np.isfinite(d).all() and np.isfinite(p).all())

    def test_q02_auto_and_override(self):
        kw = self.d | {
            "npix_x": 32,
            "npix_y": 24,
            "uvw": np.ones((1, 3)),
            "freq": np.array([1e9]),
            "pixsize_x": 0.003,
            "pixsize_y": 0.002,
        }
        # The wheel accepts this flat request. B15 sets a common automatic
        # floor for both scalar geometries, tested separately below.
        flat = kw | {"do_wgridding": False, "epsilon": 1e-14}
        self.assertTrue(np.isfinite(limits.wheel.vis2dirty(**flat)).all())
        for patch in [
            {"epsilon": 1e-14, "wgt": np.zeros((1, 1))},
            {"epsilon": 1e-14, "kernel": (0, 64, 64)},
            {"sigma_min": 2.0, "sigma_max": 1.0, "kernel": (0, 64, 64)},
            {"kernel": (0, 32, 24)},
            {"kernel": (-1, 3, 3)},
        ]:
            for api in (limits.wheel, g):
                self.assertTrue(np.isfinite(api.vis2dirty(**(kw | patch))).all(), patch)

    def test_automatic_epsilon_floor(self):
        for curved in (False, True):
            kw = self.d | {"do_wgridding": curved, "epsilon": 2e-14}
            np.testing.assert_allclose(g.vis2dirty(**kw), 1, rtol=2e-14, atol=0)
            for eps in (1e-14, np.nextafter(2e-14, 0)):
                with (
                    self.subTest(curved=curved, eps=eps),
                    self.assertRaisesRegex(ValueError, "no appropriate kernel"),
                ):
                    g.vis2dirty(**(kw | {"epsilon": eps}))

    def test_trial_budget(self):
        self.addCleanup(_core.experiment)
        _core.experiment("tiles", 2, budget=1)
        with self.assertRaisesRegex(ValueError, "memory budget"):
            g.vis2dirty(**self.d)
        _core.experiment("tiles", 2)
        g.vis2dirty(**self.d)
        self.assertGreater(_core.diagnostics()["bytes"], 1)
        for invalid in (-1, 2**65):
            with self.assertRaises(ValueError):
                _core.experiment("tiles", 2, budget=invalid)

    def test_experiment_is_opt_in(self):
        self.addCleanup(_core.experiment)
        self.assertEqual(g.backend(), "m4-scalar-1")
        self.assertEqual(_core.experiment("simd", 2), 2)
        g.vis2dirty(**self.d)
        suffix = "-avx2" if _core.diagnostics()["avx2"] else ""
        self.assertEqual(g.backend(), "m4-tiles-1" + suffix)
        self.assertEqual(_core.experiment(), 1)
        self.assertEqual(g.backend(), "m4-scalar-1")

    def test_curved_single_floor(self):
        kw = self.d | {"vis": self.d["vis"].astype("c8")}
        with self.assertRaisesRegex(ValueError, "no appropriate kernel"):
            g.vis2dirty(**(kw | {"epsilon": np.nextafter(8e-9, 0)}))
        d = g.vis2dirty(**(kw | {"epsilon": np.nextafter(8e-9, np.inf)}))
        self.assertEqual(d.dtype, np.float32)
        np.testing.assert_array_equal(d, 1)

    def test_automatic_padding_accuracy(self):
        for single in (False, True):
            a = fixture(nrow=8, eps=1e-6 if single else 1e-12)
            if single:
                a.z = a.z.astype("c8")
                a.sky = a.sky.astype("f4")
            for curved in (False, True):
                a.kw.update(do_wgridding=curved)
                ref, _, _ = direct(a)
                for sigma in (1.05, 1.5, 1.99, np.nextafter(2.0, 0)):
                    with self.subTest(single=single, curved=curved, sigma=sigma):
                        kw = a.kw | {"sigma_min": sigma, "sigma_max": sigma}
                        with self.assertRaisesRegex(
                            ValueError, "no appropriate kernel"
                        ):
                            g.vis2dirty(**kw, **a.dims, vis=a.z)
                        with self.assertRaisesRegex(
                            ValueError, "no appropriate kernel"
                        ):
                            g.dirty2vis(**kw, dirty=a.sky)
                for lo, hi in [(2, 2), (1.1, 2), (3.5, 3.5), (3, 4)]:
                    with self.subTest(single=single, curved=curved, bounds=(lo, hi)):
                        a.kw.update(sigma_min=lo, sigma_max=hi)
                        values, info, _ = products(g, a)
                        self.assertEqual(info["ofactor"], max(2, lo))
                        for name, actual in values.items():
                            err = error(ref[name[-1]], actual, actual.dtype)
                            self.assertEqual(
                                decide(err, a.eps)[0], "passed", (name, err)
                            )
        narrow = self.d | {"sigma_min": 1.05, "sigma_max": 1.05}
        empty = g.vis2dirty(**narrow, wgt=np.zeros((1, 1)))
        self.assertTrue(bits(empty, np.zeros_like(empty)))
        forced = g.vis2dirty(**narrow, kernel=(0, 16, 12))
        np.testing.assert_allclose(forced, 1, rtol=1e-9, atol=0)

    def test_image_precision_weights(self):
        # The two co-located rows cancel only after rounding the f64 weights.
        w = np.array([[1 + 2**-25], [-1.0]])
        kw = self.d | {
            "uvw": np.zeros((2, 3)),
            "vis": np.ones((2, 1), "c8"),
            "epsilon": 1e-6,
        }
        pair = g.dirty_psf(**kw, wgt=w, single=True)
        rounded = g.dirty_psf(**kw, wgt=w.astype("f4"), single=True)
        for y, ref in zip(pair, rounded, strict=True):
            self.assertTrue(bits(y, ref))
            self.assertTrue(np.all(y == 0))
        for y in g.dirty_psf(**kw, wgt=w):
            np.testing.assert_allclose(y, 2**-25, rtol=1e-7, atol=0)
        a = fixture(eps=1e-4)
        x = a.sky.astype("f4")
        v = g.dirty2vis(**a.kw, dirty=x)
        rounded = a.kw | {"wgt": a.kw["wgt"].astype("f4")}
        self.assertTrue(bits(v, g.dirty2vis(**rounded, dirty=x)))

    def test_driver_live_sum_and_precision(self):
        w = np.array([[1 + 2**-25], [100.0], [3.0]])
        b = np.array([[2.0], [0.0], [0.5]])
        z = np.array([[1.0], [9.0], [-1.0]], dtype="c8")
        out = driver.invert(
            np.zeros((3, 3)), [C], z, w, b, width=8, height=6, gridder="wgrid"
        )
        self.assertEqual(out["stats"]["visibility_weight_sum"], 4 + 2**-25)
        self.assertEqual(out["stats"]["image_weight"], 3.5 + 2**-24)
        self.assertEqual(out["stats"]["gridded_count"], 2)
        expected = (0.5 + 2**-24) / (3.5 + 2**-24)
        np.testing.assert_allclose(out["dirty"], expected, atol=1e-14, rtol=0)

    def test_driver_normalization_direction(self):
        # The unshifted PSF centre normally equals the weight sum to roundoff.
        # Supply a distinct raw centre at the FITS boundary to isolate B18.
        fit = {
            "info": {"nvis": 1, "wmin_d": 0, "wmax_d": 0, "nplanes": 1},
            "dirty": np.zeros((6, 8)),
            "psf": np.ones((6, 8)),
            "psf_centre_raw": 0.25,
        }
        with mock.patch.object(g, "fits_image", return_value=fit):
            out = driver.invert(
                np.zeros((1, 3)),
                [C],
                self.d["vis"],
                [[2.0]],
                [[3.0]],
                width=8,
                height=6,
                gridder="wgrid",
            )
        self.assertEqual(out["stats"]["psf_normalization"], 24.0)

    def test_negative_flip_switches(self):
        a = fixture(nrow=3)
        kw = a.kw | a.dims | {"vis": a.z}
        plain = g.vis2dirty(**kw)
        for key in ("flip_u", "flip_v", "flip_w"):
            flipped = g.vis2dirty(**kw, **{key: True})
            self.assertFalse(bits(flipped, plain))
            self.assertTrue(bits(g.vis2dirty(**kw, **{key: -7}), flipped))

    def test_input_overlaps_earlier_output(self):
        opts = g._options(8, 6, 0.01, 0.01, 1e-9, {})
        storage = np.arange(15, dtype="f8")
        before = storage.copy()
        # The last info double is also the real component of the input.
        status = _core.wgridder_vis2dirty_f64(
            opts,
            self.kw["uvw"],
            self.kw["freq"],
            storage[13:].view("c16"),
            None,
            None,
            None,
            np.empty(48),
            None,
            storage[:14],
        )
        self.assertEqual(status, 1)
        self.assertEqual(_core.wgridder_last_error(), "overlapping buffers")
        self.assertTrue(bits(storage, before))

    def test_output_overlaps_earlier_input(self):
        opts = g._options(8, 6, 0.01, 0.01, 1e-9, {})
        storage = np.arange(51, dtype="f8")
        before = storage.copy()
        uvw = storage[:3].reshape(1, 3)
        # Only the last coordinate overlaps the start of the image.
        status = _core.wgridder_vis2dirty_f64(
            opts,
            uvw,
            self.kw["freq"],
            None,
            None,
            None,
            None,
            storage[2:50],
            None,
            np.empty(14),
        )
        self.assertEqual(status, 1)
        self.assertEqual(_core.wgridder_last_error(), "overlapping buffers")
        self.assertTrue(bits(storage, before))

    def test_507(self):
        u = np.random.default_rng(1).normal(0, 200, (40, 3))
        f = np.array([1e9, 1.1e9])
        z = np.ones((40, 2), "c8")
        w = np.ones(z.shape, "f4")
        bad = u.copy()
        bad[3, 1] = np.nan
        bad[9, 2] = np.inf

        def run(uvw):
            return driver.invert(
                uvw, f, z, w, w, width=32, height=32, scale_arcsec=10.0, gridder="wgrid"
            )

        with self.assertRaisesRegex(ValueError, "2 rows .*non-finite uvw.*row 3"):
            run(bad)
        w[[3, 9]] = 0
        for key in ("dirty", "psf"):
            self.assertTrue(bits(run(bad)[key], run(u)[key]))
        u[5, 0] = np.nan
        kw = {
            "uvw": u,
            "freq": f,
            "pixsize_x": 1e-5,
            "pixsize_y": 1e-5,
            "epsilon": 1e-6,
        }
        x = np.ones((32, 32))
        with self.assertRaisesRegex(ValueError, "non-finite uvw"):
            g.dirty2vis(**kw, dirty=x)
        with self.assertRaisesRegex(ValueError, "non-finite uvw"):
            g.vis2dirty(**kw, vis=z, npix_x=S, npix_y=S)
        mask = np.ones_like(w, dtype="u1")
        mask[5] = 0
        v = g.dirty2vis(**kw, dirty=x, mask=mask)
        self.assertTrue(np.isfinite(v).all() and np.all(v[5] == 0))
        g.vis2dirty(**kw, vis=z, wgt=w * mask, npix_x=S, npix_y=S)

    def test_558(self):
        for ct, dt in [("c8", "f4"), ("c16", "f8")]:
            rng = np.random.default_rng(558)
            u = rng.uniform(-500, 500, (200, 3))
            u[:, 2] *= 0.1
            z = (rng.normal(size=(200, 1)) + 1j * rng.normal(size=(200, 1))).astype(ct)
            w = rng.uniform(0.5, 1.5, z.shape).astype(dt)
            params = {
                "uvw": u,
                "freq": [1.4e9],
                "pixsize_x": 1e-4,
                "pixsize_y": 1e-4,
                "npix_x": 64,
                "npix_y": 64,
                "epsilon": 1e-6,
            }
            mask = np.ones(z.shape, "u1")
            mask[42] = 0
            w[17] = 0
            want = g.vis2dirty(**params, vis=z, wgt=w, mask=mask)
            for bad in [np.nan, np.inf]:
                zz = z.copy()
                zz[17] = bad
                zz[42] = complex(0, -bad)
                self.assertTrue(
                    bits(want, g.vis2dirty(**params, vis=zz, wgt=w, mask=mask))
                )
                zz[3] = bad
                d, p = g.dirty_psf(**params, vis=zz, wgt=w, mask=mask)
                self.assertTrue(np.isnan(d).all() and np.isfinite(p).all())

    def test_extension(self):
        o = g._options(8, 6, 0.01, 0.01, 1e-9, {})
        d = np.empty((8, 6))
        u, f = self.kw["uvw"], self.kw["freq"]
        info = np.empty(14)
        fn = _core.wgridder_vis2dirty_f64
        args = [o, u, f, None, None, None, None, None, d, info]
        self.assertEqual(fn(*args), 0)
        np.testing.assert_allclose(d, 1)
        for i, bad in [
            (0, o[:-1]),
            (1, np.empty(4)),
            (3, np.ones((1, 1))),
            (4, np.ones(2)),
            (5, np.ones(1, "f4")),
            (6, np.ones(1)),
            (8, d.T),
            (9, np.empty(13)),
        ]:
            with self.assertRaises(ValueError):
                fn(*args[:i], bad, *args[i + 1 :])
        self.assertEqual(fn(*args[:7], d, d, info), 1)
        with self.assertRaisesRegex(ValueError, "overlapping"):
            g._check(1)
        with self.assertRaises(RuntimeError):
            g._check(2)
        for v in [np.empty(1), np.empty(2, "f4"), np.empty(4)[::2]]:
            with self.assertRaises(ValueError):
                _core.wgridder_dirty2vis_f64(o, u, f, d, None, None, v, info)
        d.flags.writeable = False
        with self.assertRaises(ValueError):
            fn(*args)


class Numerical(unittest.TestCase):
    def test_width_nine_single_pixel_floor(self):
        from search.floor7 import fixture as corner

        self.addCleanup(_core.experiment)
        _core.experiment("simd", 2)
        for seed, i in ((259, 278), (7259, 928)):
            kw, z, ref = corner(seed, i)
            kw.update(epsilon=1.3e-5, return_info=True)
            dirty, plan = g.vis2dirty(**kw, vis=z)
            self.assertLessEqual(
                abs(dirty - ref).max(), kw["epsilon"] * abs(z.astype("c16")).sum()
            )
            self.assertNotEqual(plan["kernel_index"], 26)
            _, double = g.vis2dirty(**kw, vis=z.astype("c16"))
            self.assertEqual(double["kernel_index"], 26)

    def test_rounded_direct_and_adjoint(self):
        for seed in (3, 8, 12, 21):
            a = fixture(
                seed, 50 if seed == 21 else 40, eps=1e-7 if seed in (12, 21) else 1e-9
            )
            if seed == 21:
                a.kw["wgt"][3, 1] = 0
            ref, _, _ = direct(a)
            high = extended(a)
            small = declare_small(a, ref)
            new, info, _ = products(g, a)
            old, _, _ = products(limits.wheel, a)
            self.assertGreater(info["nplanes"], info["supp"])
            for key, arr in new.items():
                label = key[-1]
                err = compare(high[label], arr, old[key], a.eps, arr.dtype)
                self.assertEqual(err["new_gate"][0], "passed")
                self.assertLess(
                    norms(ref[label] - high[label])[1], norms(ref[label])[1] * 1e-12
                )
            gap = adjoint(a.sky, new["D"], new["V"], a.z, info, small=small)
            self.assertTrue(gap["passed"] and gap["metamorphic"])
            self.assertLess(gap["vz"], 1e-12)
            if seed == 8:
                a.sky.fill(0)
                a.sky[5, 20] = 2.0
                v = g.dirty2vis(**a.kw, dirty=a.sky)
                self.assertLess(norms(v - extended(a)["V"])[1], 1e-8 * norms(v)[1])
            if seed == 12:
                aligned = limits.ducc.vis2dirty(
                    **a.kw,
                    **a.dims,
                    vis=a.z,
                    flip_w=True,
                    do_wgridding=True,
                    divide_by_n=False,
                    nthreads=1,
                )
                self.assertLess(norms(old["D"] - aligned)[1], 1e-9 * norms(aligned)[1])
                self.assertLess(
                    norms(aligned - ref["D"])[0], a.eps * norms(ref["D"])[0]
                )

    def test_metamorphic_and_mutants(self):
        for case in ("w", "flat", "flipped", "single"):
            a = metamorphic()
            a.kw.update(epsilon=1e-12, do_wgridding=case != "flat")
            if case == "flipped":
                a.kw.update(
                    center_x=0.013,
                    center_y=-0.007,
                    flip_u=True,
                    flip_v=True,
                    flip_w=True,
                )
            if case == "single":
                a.z = a.z.astype("c8")
                a.sky = a.sky.astype("f4")
                a.kw.update(epsilon=1e-5, wgt=a.kw["wgt"].astype("f4"))
            small = declare_small(a, direct(a)[0])
            v, info = g.dirty2vis(**a.kw, dirty=a.sky, return_info=True)
            d = g.vis2dirty(**a.kw, **a.dims, vis=a.z)
            gap = adjoint(a.sky, d, v, a.z, info, small=small)
            self.assertTrue(gap["passed"] and gap["metamorphic"])
            if case == "w":
                wrong = g.vis2dirty(
                    **(a.kw | {"uvw": a.kw["uvw"] * [1, -1, 1]}), **a.dims, vis=a.z
                )
                for bad_d, bad_v in [
                    (d, v.conj()),
                    (d, g.dirty2vis(**a.kw, dirty=a.sky.T)),
                    (wrong, v),
                ]:
                    mutant = adjoint(a.sky, bad_d, bad_v, a.z, info)
                    self.assertGreater(mutant["vz"], 100 * gap["metamorphic_limit"])

    def test_shift(self):
        a = metamorphic(4235, 0)
        a.kw.pop("wgt")
        a.kw.update(do_wgridding=False)
        u = a.kw["uvw"]
        cx, cy = 3.3 * 0.2 / 32, -5.6 * 0.2 / 32
        v = g.dirty2vis(**a.kw, dirty=a.sky)
        phase = (u[:, 0, None] * cx + u[:, 1, None] * cy) * a.kw["freq"] / C
        expected = v * np.exp(-2j * np.pi * phase)
        for sign in (1, -1):
            moved = g.dirty2vis(
                **a.kw, dirty=a.sky, center_x=sign * cx, center_y=sign * cy
            )
            ratio = norms(moved - expected)[0] / norms(expected)[0]
            if sign == 1:
                self.assertLess(ratio, 1e-9)
            else:
                self.assertGreater(ratio, 1e-7)

    def test_conjugation(self):
        a = metamorphic(4236)
        u = a.kw["uvw"]
        v = g.dirty2vis(**a.kw, dirty=a.sky)
        d = g.vis2dirty(**a.kw, **a.dims, vis=a.z)
        rev = a.kw | {"uvw": -u}
        self.assertLess(
            norms(g.vis2dirty(**rev, **a.dims, vis=a.z.conj()) - d)[0],
            norms(d)[0] * 1e-9,
        )
        self.assertLess(
            norms(g.dirty2vis(**rev, dirty=a.sky) - v.conj())[0], norms(v)[0] * 1e-9
        )
        folded = a.kw | {"uvw": np.where(u[:, 2, None] < 0, -u, u)}
        self.assertGreater(
            norms(g.dirty2vis(**folded, dirty=a.sky) - v)[0], norms(v)[0] * 1e-7
        )

    def test_point_symmetry(self):
        for seed, w in [(4238, 0), (4239, 400)]:
            a = metamorphic(seed, w)
            u = a.kw["uvw"]

            def psf(coords, offset=0.0, a=a, w=w):
                kw = a.kw | {"uvw": coords, "center_x": offset, "do_wgridding": w != 0}
                return g.vis2dirty(**kw, **a.dims, vis=np.ones_like(a.z))

            scale = a.kw["wgt"].sum()
            p = psf(u)
            self.assertLess(norms(p - psf(-u))[1], 1e-9 * scale)

            def reversal(p, scale=scale):
                return norms(p[1:, 1:] - p[:0:-1, :0:-1])[1] / scale

            if w == 0:
                self.assertLess(reversal(p), 1e-9)
                self.assertGreater(reversal(psf(u, 0.2 / S)), 1e-7)
            else:
                self.assertGreater(reversal(p), 1e-7)
                mutant = u.copy()
                mutant[:, 2] = abs(mutant[:, 2])
                self.assertGreater(
                    norms(psf(mutant) - psf(mutant * [-1, -1, 1]))[1], 1e-7 * scale
                )

    def test_cancellation(self):
        a = Case(
            "dipole",
            {
                "uvw": np.array([[1e-7, 0, 1e-7]] * 2),
                "freq": np.array([0.9e9]),
                "epsilon": 1e-9,
                "pixsize_x": 0.003,
                "pixsize_y": 0.002,
            },
            np.array([[1 + 2j], [-1 - 2j + 1e-11]]),
            np.zeros((32, 24)),
            ("D", "V"),
        )
        a.sky[16:18, 12] = [1, -1]
        _, bounds, _ = direct(a)
        ref = extended(a)
        y, _, _ = products(g, a)
        old, _, _ = products(limits.wheel, a)
        for key in a.cancel:
            e = compare(
                ref[key], y[key], old[key], a.eps, y[key].dtype, bound=bounds[key]
            )
            self.assertEqual(e["new_gate"][0], "passed")
            self.assertAlmostEqual(
                bounds[key], sum(abs(a.z.ravel())) if key == "D" else 2.0
            )

    def test_full_psf(self):
        a = fixture()
        dims = {"npix_x": 64, "npix_y": 64}
        p = g.vis2dirty(**a.kw, **dims, vis=np.ones_like(a.z))
        self.assertEqual(p.shape, (64, 64))
        self.assertAlmostEqual(p[32, 32], a.kw["wgt"].sum(), places=9)
