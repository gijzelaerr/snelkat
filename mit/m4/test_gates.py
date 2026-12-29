# SPDX-License-Identifier: MIT
"""Decision rules, including deliberately failing controls."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import core_wgridder as g
import numpy as np
from cases import Case, controls, points, signs
from gates import (
    adjoint,
    aligned_fallback,
    bits,
    compare,
    decide,
    empty,
    error,
    manifest,
    norms,
    order_envelope,
    same_order,
    stable_receipt,
    within_envelope,
)
from products import declare_small
from reference import weights
from replay import limits
from test_contract import fixture


class Gates(unittest.TestCase):
    def test_validity_and_norms(self):
        x = np.array([0j, 3 + 4j, complex(np.nan, 1)])
        y = x.copy()
        y[0] = 1
        e = error(x, y, x.dtype)
        self.assertEqual(e["peak"], 1.0)
        self.assertAlmostEqual(e["rms"], 2**-0.5)
        self.assertEqual(e["relative_rms"], 0.2)
        self.assertEqual(
            error(x, y, x.dtype, mask=np.array([False, True, True]))["peak"], 0.0
        )
        for z in [y.real, y[:, None], y.astype("c8"), np.nan_to_num(y)]:
            with self.assertRaises(ValueError):
                error(x, z, x.dtype)
        self.assertTrue(empty(np.array([0.0, -0.0])))
        self.assertFalse(bits(np.array([0.0]), np.array([-0.0])))
        self.assertFalse(empty(y, np.array([True, False, False])))
        self.assertEqual(norms(np.zeros(0)), (0.0, 0.0))
        self.assertEqual(norms(np.array([1e250]))[0], 1e250)

    def test_direct_boundaries(self):
        e = {"relative_rms": 0.01, "relative_peak": 0.03, "peak": 0.03}
        self.assertEqual(decide(e, 0.01), ("passed", 1.0))
        self.assertEqual(decide(e, 0.01, uncertainty=1e-15)[0], "unresolved")
        for change in ({"relative_rms": 0.01001}, {"relative_peak": 0.03001}):
            self.assertEqual(decide(e | change, 0.01)[0], "failed")
            self.assertEqual(decide(e | change, 0.01, fallback=True)[0], "passed")
        self.assertEqual(
            decide(e | {"relative_rms": 0.0201}, 0.01, fallback=True)[0], "failed"
        )
        self.assertEqual(
            decide(e | {"relative_peak": 0.0601}, 0.01, fallback=True)[0], "failed"
        )
        self.assertEqual(
            decide(e | {"relative_rms": 1e99}, 0.01, bound=1.0)[0], "passed"
        )
        self.assertEqual(decide(e, 0.01, bound=0.99)[0], "failed")
        with self.assertRaises(ValueError):
            decide(e, 0.01, bound=1.0, fallback=True)
        x = np.zeros(3)
        result = compare(x, x + 0.1, x, 0.1, x.dtype)
        self.assertTrue(result["needs_cause"])
        self.assertEqual(result["new_gate"][0], "failed")
        self.assertEqual(result["ratios"], [None, None])
        self.assertEqual(compare(x, x, x, 0.1, x.dtype)["new_gate"][0], "passed")
        result = compare(x + 1, x + 1.03, x + 1.01, 0.1, x.dtype)
        self.assertTrue(result["needs_cause"])
        self.assertAlmostEqual(result["delta"][0], 0.02)

    def test_fallback_contract(self):
        a = fixture()
        opts = a.kw | a.dims | {"vis": a.z, "do_wgridding": True, "divide_by_n": False}
        checks = {"long_baselines": True, "corners": True}
        metadata = {
            "operations": a.sky.size * a.z.size,
            "reason": "test dispatch only",
            "versions": "0.42.0",
            "host": "glacier",
            "flags": "scalar",
            "epsilon": a.eps,
            "precision": "f64",
            "threads": 1,
        }
        for m, c in [
            ({}, checks),
            (metadata, {}),
            (metadata, checks | {"corners": False}),
        ]:
            with self.assertRaises(ValueError):
                aligned_fallback(m, c, limits.ducc, "vis2dirty", opts)
        x = aligned_fallback(metadata, checks, limits.ducc, "vis2dirty", opts)
        self.assertTrue(bits(x, limits.ducc.vis2dirty(**opts, flip_w=True, nthreads=1)))

    def test_declared_adjoint(self):
        x = np.array([1.0, 0.0])
        d = np.array([1e-5, 1.0])
        v = np.array([1e-5 + 1e-14j, 1.0], complex)
        z = np.array([1 + 1j, 0.0])
        p = {"nplanes": 1, "supp": 8, "nu": 32, "nv": 32}
        self.assertFalse(adjoint(x, d, v, z, p)["passed"])
        self.assertTrue(adjoint(x, d, v, z, p, small=True)["passed"])
        with self.assertRaises(ValueError):
            adjoint(x, x, z, z, p, small=True)
        self.assertEqual(adjoint(x, x * 0, v * 0, z, p)["fraction"], 0.0)
        v[0] += 1e-10
        self.assertFalse(adjoint(x, d, v, z, p, small=True)["passed"])
        v[0] += 1e-4
        self.assertFalse(adjoint(x.astype("f4"), d, v, z, p)["passed"])

    def test_adjoint_limit_neighbors(self):
        plan = {"nplanes": 1, "supp": 8, "nu": 32, "nv": 32}
        x = np.array([1.0, 0.0])
        for small, limit in [(False, 1e-12), (True, 1e-13)]:
            for gap in (np.nextafter(limit, 0), limit, np.nextafter(limit, 1)):
                with self.subTest(small=small, gap=gap):
                    if small:
                        # s=0, t=gap, norm product=1.
                        d, v, z = x[::-1], gap * x, x
                    else:
                        # s=1, t=1-gap. Form t inside the high-precision dot.
                        d, v, z = x, np.array([1.0, -gap]), np.ones(2)
                    result = adjoint(x, d, v, z, plan, small=small)
                    metric = "normalized" if small else "relative"
                    self.assertEqual(result[metric], gap)
                    self.assertEqual(result["passed"], gap <= limit)

    def test_small_dot_neighbors(self):
        plan = {"nplanes": 1, "supp": 8, "nu": 32, "nv": 32}
        x = np.array([1.0, 0.0])
        case = Case("cutoff", {}, x.astype("c16"), x)
        # The visibility norm product is 100 and its dot is zero.
        v = np.array([0j, 100 + 0j])
        for s in (np.nextafter(1.0, 0), 1.0, np.nextafter(1.0, 2)):
            with self.subTest(s=s):
                d = s * x
                self.assertEqual(declare_small(case, {"D": d, "V": v}), s < 1)
                if s < 1:
                    result = adjoint(x, d, v, case.z, plan, small=True)
                    self.assertFalse(result["passed"])
                else:
                    with self.assertRaisesRegex(ValueError, "did not qualify"):
                        adjoint(x, d, v, case.z, plan, small=True)

    def test_changed_order_and_byte_gates(self):
        unit = np.ones(1)
        near = unit - 1e-12
        beyond = np.nextafter(near, 0)
        self.assertLess(1 - near[0], 1e-12)
        self.assertGreater(1 - beyond[0], 1e-12)
        self.assertTrue(same_order(unit, near))
        self.assertFalse(same_order(unit, beyond))
        a = np.arange(4.0).reshape(2, 2)
        b = a.copy()
        b[1, 0] += 1e-13
        self.assertFalse(bits(a, b))
        self.assertTrue(same_order(a, b))
        self.assertFalse(same_order(a, a + 0.01))
        self.assertFalse(same_order(a * 0, -a * 0))
        env = order_envelope([a, a], [b, b], {"perimeter_inverse": 1.0}, [1])
        self.assertEqual(env["repeats"][0]["pixel"], (1, 0))
        self.assertTrue(within_envelope(env, a, b, [1]))
        self.assertFalse(within_envelope(env, a, b, [2]))
        self.assertFalse(within_envelope(env, a, b + 0.01, [1]))
        with TemporaryDirectory(dir="target") as tmp:
            root = Path(tmp)
            f = root / "x.txt"
            f.write_bytes(b"# SPDX-License-Identifier: MIT\n1")
            original = manifest(root)
            self.assertEqual(manifest(root), original)
            f.write_bytes(b"# SPDX-License-Identifier: MIT\n2")
            self.assertNotEqual(manifest(root), original)
            f.rename(root / "y.txt")
            self.assertNotEqual(manifest(root), original)

    def test_control_inventory(self):
        self.assertEqual(len(list(points())), 7)
        self.assertEqual(len(list(signs())), 32)
        for eps in (1e-4, 1e-6, 1e-9, 1e-12):
            cases = {a.name: a for a in controls(eps)}
            self.assertEqual(len(cases), 28)
            self.assertTrue(
                np.isfinite(cases["data-nan"].z[weights(cases["data-nan"]) != 0]).all()
            )
            self.assertFalse(weights(cases["empty"]).any())
            self.assertTrue((cases["w-1"].kw["uvw"][:, 2] <= 0).all())
            self.assertTrue((cases["w1"].kw["uvw"][:, 2] >= 0).all())

    def test_fresh_metadata(self):
        a = fixture()
        d, info = g.vis2dirty(**a.kw, **a.dims, vis=a.z, return_info=True)
        original = stable_receipt({"D": d}, info, 0)
        for _ in range(5):
            q, p = g.vis2dirty(**a.kw, **a.dims, vis=a.z, return_info=True)
            self.assertTrue(bits(d, q))
            self.assertEqual(original, stable_receipt({"D": q}, p, 0))
        for kw in [
            {"flip_u": True},
            {"mask": (a.z.real > 0).astype("u1")},
            {"uvw": a.kw["uvw"][::-1]},
            {"wgt": a.kw["wgt"] * 2},
            {"freq": a.kw["freq"] * 1.01},
        ]:
            q, p = g.vis2dirty(**(a.kw | kw), **a.dims, vis=a.z, return_info=True)
            self.assertNotEqual(original, stable_receipt({"D": q}, p, 0))
