"""Numerical discriminants for the M18 public API. No MS is needed."""
import sys

sys.tracebacklimit = 0


def probe():
    import numpy as np
    from astropy.utils import iers
    from snel import calmodels as cm, fluxstd, line_regrid

    iers.conf.auto_download = False
    nu = np.array([8e8, 1e9, 1.5e9, 2e9])
    for tag, spix, kw in [
        ("flat", (), {}),
        ("plain", -0.7, {}),
        ("curve", [-0.7, 0.3, -0.04], {}),
        ("fraction", [-0.7, 0.3], dict(polindex=[0.1, 0.02, -0.03], polangle=[0.5, -0.2])),
        ("override", [-0.7, 0.3], dict(q=-0.3, u=0.4, v=-0.1, polindex=[0.1, 0.02],
                                      polangle=[0.5, -0.2], rotmeas=-10.0)),
        ("onlyp", -0.7, dict(u=0.2, polindex=[1, 2])),
        ("onlya", -0.7, dict(q=1, polangle=[2, 3])),
        ("negative", 0, dict(polindex=[-2], polangle=[0])),
        ("v", -0.7, dict(v=0.1)),
        ("qu", -0.7, dict(q=-0.3, u=0.4, v=0.1, rotmeas=10)),
        ("rm", -0.7, dict(polindex=[0.1], polangle=[0.5], rotmeas=10)),
        ("noindex", (), dict(q=0.5, u=0.2, rotmeas=10)),
    ]:
        obj = cm.Manual(2, "1GHz", spix, **kw)
        s = obj.stokes(nu)
        shifted = obj.stokes(nu, "field", 1.01)
        print(tag, obj.casa_path, s.tolist(), "k=1.01", shifted[0].tolist(),
              "same bytes", s.tobytes() == shifted.tobytes())
        if tag in ("flat", "plain", "curve", "fraction", "override"):
            target = fluxstd.manual(nu, 2, 1e9, obj.spix)
            print(tag, "I bytes", target.tobytes() == s[:, 0].tobytes())
    grid = np.linspace(856e6, 1712e6, 37)
    obj = cm.Manual(4, 1.4e9, -0.6, v=0.04)
    for k in (1., 1.00002):
        got = obj.stokes(grid, ch0_frame_ratio=k)[:, 0]
        anchor = fluxstd.manual(grid[:1] * k, 4, 1.4e9, [-0.6])[0]
        for tag, test in (("scaled", fluxstd.manual(grid * k, 4, 1.4e9, [-0.6])),
                          ("channel0", anchor * (grid/grid[0])**-0.6)):
            print(tag, k, got[0], "mismatches", int(np.count_nonzero(
                got.view(np.uint64) != test.view(np.uint64))),
                "max", float(np.max(np.abs(got-test))))
    xyz = np.array([5109224., 2006790., -3239100.])
    for ra, dec in [(5.146179, -1.111986), (3.539258, 0.532485), (5.2, -0.6)]:
        a = (5e9, ra, dec, xyz)
        ratio = cm.lsrk_over_topo(*a)
        ref = line_regrid.frame_factors(*a, "LSRK")[0]
        print("frame", ra, ratio, "equal bytes", np.float64(ratio).tobytes() == ref.tobytes())
    for name in ("3C286", "3C138"):
        hz = np.array([557941996., 1010000000., 1496788647., 3000000000.])
        # Table 5 and the four main-test anchors. Compare published precision
        # with the public fluxstd coefficients, independent of any new factory.
        if name == "3C286":
            paper = [1.2481, -0.4507, -0.1798, 0.0357]
            refs = [22.396759033203125, 17.625808715820312, 14.582452774047852, 9.908513069152832]
        else:
            paper = [1.0088, -0.4981, -0.155, -0.010, 0.022]
            refs = [13.344904899597168, 10.1541748046875, 8.255760192871094, 5.443312168121338]
        for mode, coef in (("paper", paper), ("catalogue", fluxstd.model(name, "PB2017").pieces[0].coeffs)):
            test = cm.Manual(10.**coef[0], 1e9, coef[1:])
            print("pivot", name, mode, test.fluxdensity,
                  "max rel", float(np.max(np.abs(test.stokes(hz)[:, 0]/refs-1))))
        for valid in (False, True):
            try:
                std = cm.Standard(name, "PB2017", False, valid)
                print(name, valid, std.stokes(hz, "TGT")[:, 0].tolist())
            except Exception as exc:
                print(name, valid, type(exc).__name__, str(exc).split("\n", 1)[0])
    # Read a 0.7.0 datum and compare with the main test's published CASA anchor.
    p = cm.pb2013_xcal("3C286").stokes(np.array([3e9]))
    xx, yy = cm.correlations(p, (9, 12)).astype(np.complex64)[0]
    print("pb.3GHz", xx, yy, (xx + yy).real / 2, "main test", 9.908513069152832)
    for val in ("1PHZ", "1G", "1 KHz", "1 mhz", "1GHz x", "1e-3Hz"):
        try:
            print("extra", val, cm.parse_frequency(val))
        except Exception as exc:
            print("extra", val, type(exc).__name__, str(exc).split("\n", 1)[0])


if __name__ == "__main__":
    try:
        probe()
    except BaseException as exc:
        print("failed", type(exc).__name__, str(exc).split("\n", 1)[0])
        sys.exit(1)
