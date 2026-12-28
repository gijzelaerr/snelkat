"""Public calls only. Run with -I -B -W ignore. Output labels are stable."""
import sys

sys.tracebacklimit = 0


def ask(label, fn, *args, **kwargs):
    try:
        print(label, repr(fn(*args, **kwargs)))
    except BaseException as exc:
        print(label, type(exc).__name__, str(exc).split("\n", 1)[0])


def surface():
    import numpy as np
    import snel
    from snel import calmodels as cm, fluxstd

    print("versions", snel.__version__, sys.version.split()[0], np.__version__)
    print("aliases", fluxstd.STANDARD_ALIASES, fluxstd.ALIASES)
    nu = np.array([0.8, 1, 1.5, 2]) * 1e9
    for key in ("C_LIGHT", "CORR_NAMES", "MEAS_FREQ_LSRK", "MEAS_FREQ_TOPO",
                "NRAO_XCAL_ALIASES", "PB2013_RANGE_HZ", "PB2013_TABLE3_3C286"):
        ask(key, getattr, cm, key)
    for s in ("3C286", "3C138", "J1331+3030", "J0521+1638", "3C48",
              "3c286", " 3C286 ", "3C 286"):
        for factory in ("caracal_xcal", "nrao_xcal", "pb2013_xcal"):
            ask(factory + "." + s, lambda: getattr(cm, factory)(s))
    for band in ([1.45e9, 3.75e9], [1.44e9], [3.76e9], [], [np.nan]):
        ask("band" + repr(band), cm.pb2013_xcal, "3C286", freq_hz=band)
    ask("legacy.band", cm.caracal_xcal, "3C286", nu)
    for key in ("3C286", "3C138"):
        x = cm.caracal_xcal(key)
        ask("legacy.constant." + key, lambda: x == cm.Manual(**cm.NRAO_XCAL[key]))
    x = cm.pb2013_xcal("3C286")
    ask("pb.constant", lambda: x == cm.Manual(**cm.PB2013_XCAL["3C286"]))
    print("pb.I", x.stokes(np.array([3e9]))[0].tolist())
    for std in fluxstd.standards():
        print("catalogue", std, fluxstd.sources(std))
    for pair in (("1934-638", "SR2016"), ("1934-638", "PB2010"), ("0408-65", "caracal"),
                 ("3C286", "PB2017"), ("3C138", "PB2017")):
        ask("standard." + pair[0] + "." + pair[1], fluxstd.model, *pair)
    for j, val in enumerate((1, 2.5, True, 0, -1, np.inf, np.nan, "0", "-1Hz", "-.1MHz",
                             "+1.e3 Hz", ".4GHz", " 1.47 ghz ", "856 MHz", "2kHZ", "1.0E9",
                             "1", "1Hz", "1THz", "1.4 parsecs", "1_000", "1e309GHz",
                             None, [1], "", "3.", "1e-1MHz", "0Hz", "NaN", "+1.0GHz")):
        ask(f"freq{j}.{val!r}", cm.parse_frequency, val)
    configs = [
        {}, {"source": "3C286"}, {"standard": "PB2010", "source": "3C286",
                                  "extrapolate": True, "unverified_ok": True},
        {"standard": "missing"}, {"standard": "manual"}, {"fluxdensity": 1},
        {"fluxdensity": 1, "reffreq": "1GHz"}, {"standard": "Manual", "fluxdensity": 1},
        {"standard": "manual", "fluxdensity": 1}, {"standard": "manual", "reffreq": 2},
        {"standard": "manual", "fluxdensity": 1, "reffreq_hz": 2},
        {"standard": "manual", "fluxdensity": 1, "reffreq": 2, "reffreq_hz": 3},
        {"standard": "manual", "fluxdensity": 1, "q": 0.1, "reffreq": 2},
        {"standard": "manual", "fluxdensity": 1, "source": "3C286", "reffreq": 2},
        {"standard": "SR2016", "fluxdensity": 2}, {"standard": "SR2016", "colour": "red"},
        {"standard": "SR2016", "scalebychan": False}, {"scalebychan": True},
        {"skymodel": "x"}, {"skymodel": "x", "standard": "manual"},
        {"skymodel": "x", "source": "y"}, {"model": "x"}, {"usescratch": True},
        {"standard": "manual", "fluxdensity": [1, 0, 0, 0], "reffreq": 2, "spix": -0.6,
         "polindex": 0.3, "polangle": 0.5, "rotmeas": 4},
        {"standard": "manual", "fluxdensity": 1, "reffreq": 2, "extrapolate": True},
        {"standard": "MANUAL", "fluxdensity": 1, "reffreq": 2}, {"standard": "Manual"},
        {"standard": "SR2016", "spix": [1], "polindex": [1]},
        {"standard": "PB2017", "extrapolate": "false"},
        {"standard": "manual", "fluxdensity": 1, "reffreq": 2, "polindex": [0.1]},
        {"standard": "manual", "fluxdensity": 1, "reffreq": 2, "spix": [1, 2],
         "polindex": [0.1], "polangle": [0.5]}, {"skymodel": "x", "scalebychan": False},
        {"standard": "manual", "fluxdensity": 1, "reffreq_hz": 2, "polangle": [0.5]},
        cm.Standard(), None, "SR2016",
        {"standard": "SR2016", "usescratch": False}, {"standard": "SR2016", "usescratch": True},
        {"standard": " manual "}, {"standard": None}, {"standard": "PB2017", "unverified_ok": "false"},
        {"standard": "SR2016", "scalebychan": None},
        {"standard": "manual", "fluxdensity": 1, "reffreq": 2, "unverified_ok": True},
        {"standard": "SR2016", "field": "TGT", "spw": 0, "model": ""},
    ]
    for j, config in enumerate(configs):
        ask(f"config{j}", cm.spec_from_config, config)
    cases = [
        (1, 2, {}), ([1], 2, {}), ([1, 2], 2, {}), ([1, 2, 3], 2, {}), ([], 2, {}),
        ([1, 2, 3, 4, 5], 2, {}), ([1, 0, 0, 0], 2, {"q": 0.2}),
        ([1, 0.1, 0, 0], 2, {"u": 0.3}), ([1], 2, {"v": 2}), ("12", "3GHz", {}),
        (np.array([1., 0, 0, 0]), 2, {}), (0, 2, {}), (-1, 2, {}), (np.nan, 2, {}),
        (np.inf, 2, {}), (1, 0, {}), (1, -2, {}), (1, np.nan, {}),
        (1, 2, {"spix": None}), (1, 2, {"spix": "0.2"}), (1, 2, {"spix": np.nan}),
        (1, 2, {"q": np.nan}), (1, 2, {"polindex": [0]}), (1, 2, {"polangle": [0.2]}),
        (1, 2, {"q": 0.1, "polangle": [1, 2]}), (1, 2, {"rotmeas": 1}),
        (1, 2, {"polindex": [0], "polangle": [0]}), (1, 2, {"v": 0.1}),
        (1, 2, {"spix": [0, 0]}), (1, 2, {"spix": [-0.5, 0], "q": 1}),
        (1, 2, {"polindex": [-2, 0], "polangle": [0]}), (1, 2, {"spix": [0]}),
        (1, 2, {"polindex": None, "polangle": None}), (1, 2, {"polindex": [0.1],
                                                             "polangle": [np.inf]}),
        (1, 2, {"rotmeas": np.nan}), (1, 2, {"spix": np.array([1, 2])}),
        (1, 2, {"polindex": [0.5], "polangle": [0.4]}),
        (1, 2, {"u": 0.1, "polindex": [1, 2]}), (1, 2, {"q": 1, "spix": [0]}),
        ([1, 0, 0, 0.1], 2, {"polindex": 0.1}), (1, 2, {"spix": [0, 0, 0]}),
    ]
    for j, (i, f, kw) in enumerate(cases):
        def manual():
            a = cm.Manual(i, f, **kw)
            return a.polarised, a.casa_path, a.describe()
        ask(f"manual{j}", manual)
    for obj in (cm.Standard(), cm.Standard("3C286", "PB2010", True, True),
                cm.Manual(1, 2), cm.PointStokes(sum), cm.SkyModel("dummy")):
        print("object", obj)
        print("pass through", cm.spec_from_config(obj) is obj)
        ask("frozen", setattr, obj, "attr", 1)
        if not isinstance(obj, cm.SkyModel):
            ask("no_field", obj.describe)
            ask("describe", obj.describe, "J1939-6342")
            ask("stokes", obj.stokes, nu, "J1939-6342")
    for val in (nu, nu[0], nu.reshape(2, 2), [], [0], [-1], [np.nan]):
        for kind, obj in (("plain", cm.Manual(1, 1e9)), ("V", cm.Manual(1, 1e9, v=0.1)),
                          ("poly", cm.Manual(1, 1e9, [-1, 0.1], u=1))):
            ask(f"shape.{kind}.{np.shape(val)}", lambda: obj.stokes(val).shape)
    for out in ([1, 2, 3, 4], [[1, 2, 3, 4]], [[np.inf]*4], [[1j]*4], [[-1]*4]):
        ask("point", cm.PointStokes(lambda _: out).stokes, nu[:1])
    def point_input(v):
        print("point.input", type(v).__name__, v.dtype)
        return np.zeros(v.shape + (4,))
    ask("point.shape", cm.PointStokes(point_input).stokes, [[0, -1]])
    ask("standard.empty", cm.Standard("").describe, "J1939-6342")
    ask("standard.requires", cm.Standard("3C286", "PB2010").stokes, nu)
    ask("manual.positional", cm.Manual, 1, 2, 3, 4, 5, 6, 7, 8, 9)
    ask("extra.axis", cm.Manual(1, 1e9, -0.7, v=1).stokes, [1e9, -1])
    ask("bad.ratio", cm.Manual(1, 1e9, -0.7, v=1).stokes, [1e9], ch0_frame_ratio=0)
    ask("zeros", lambda: cm.correlations([1., -0., -0., -0.], range(1, 13)).view(float).tolist())
    ask("arity", cm.set_model, None, None, None, None)
    for codes in (range(1, 13), [12, 9, 9], [0], [13], ["XX"], []):
        ask(f"corr{codes}", cm.correlations, np.array([[10., 2., -3., 4.]]), codes)
    for s in ([1, 2, 3, 4], np.array([[1, 2, 3]]), np.ones((1, 2, 4), np.float32),
              np.ones((1, 4), np.complex64) * 1j):
        ask("corr.shape", lambda: (cm.correlations(s, [9, 10]), cm.correlations(s, [9]).dtype))
    for fn in (cm.parse_frequency, cm.set_model, cm.lsrk_over_topo, cm.extrapolated_span, cm.metadata,
               cm.spec_from_config, cm.correlations):
        ask("arguments", fn)


if __name__ == "__main__":
    try:
        surface()
        print("end")
    except BaseException as exc:
        print("failed", type(exc).__name__, str(exc).split("\n", 1)[0])
        sys.exit(1)
