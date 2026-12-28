"""Exercise set_model on the tiny test_calmodels fixture. No persistent MS."""
import hashlib
import runpy
import sys
import tempfile
from pathlib import Path

sys.tracebacklimit = 0
HERE = Path(__file__).resolve().parent
FIELDS = (("J1939-6342", 5.146179, -1.111986), ("3C286", 3.539258, 0.532485),
          ("TGT", 5.2, -0.6))


def attempt(tag, func, *args, **kwargs):
    try:
        print(tag, func(*args, **kwargs))
    except BaseException as exc:
        print(tag, type(exc).__name__, str(exc).split("\n", 1)[0])


def probe(tmp):
    import numpy as np
    from astropy.utils import iers
    from snel import calmodels as cm, core_ms, core_ms_write as wr, core_writeback as wb
    from snel.formats import sky

    iers.conf.auto_download = False
    factory = runpy.run_path(str(HERE.parents[2] / "examples/w1_writeback.py"))["make_ms"]

    def make(name, corr=None, nchan=16):
        ms = factory(tmp / (name + ".ms"), 60, nchan)
        with wr.open_table(ms / "FIELD", readonly=False) as t:
            t.addrows(3)
            t.putcol("NAME", [row[0] for row in FIELDS])
            for j, (_, ra, dec) in enumerate(FIELDS):
                for key in ("PHASE_DIR", "REFERENCE_DIR", "DELAY_DIR"):
                    t.putcell(key, j, np.array([[ra, dec]]))
        with wr.open_table(ms, readonly=False) as t:
            t.putcol("FIELD_ID", np.arange(60, dtype=np.int32) % 3)
        if corr is not None:
            with wr.open_table(ms / "POLARIZATION", readonly=False) as t:
                t.putcell("CORR_TYPE", 0, np.array(corr, np.int32))
        return ms

    def read(ms, column="MODEL_DATA"):
        with core_ms.open_table(ms) as t:
            return t.getcol(column)

    def record(tag, ms, field, spec, chunks, full=False, **kwargs):
        receipt = cm.set_model(ms, field, spec, chunk_rows=chunks, **kwargs)
        out = read(ms, kwargs.get("column", "MODEL_DATA"))
        print("bytes", tag, out.shape, out.dtype, hashlib.sha256(out.tobytes()).hexdigest())
        if "--hex" in sys.argv:
            print("RAW", tag, out.tobytes().hex())
        if full:
            print("receipt", tag, receipt)
        return out

    def fn(hz):
        return np.tile([10., 0.5, -0.25, 0.125], (len(hz), 1))

    standard = {"standard": "SR2016"}
    manual = {"standard": "manual", "fluxdensity": [14.907688923, 0, 0, 0],
              "reffreq": "1.400000GHz", "spix": [-0.19473727, -1.3843252, 0.60533435, 1.43e-6]}
    polar = {"standard": "manual", "fluxdensity": [14.7172, 0, 0, 0.1],
             "reffreq": "1.47GHz", "spix": [-0.4507, -0.1798, 0.0357],
             "polindex": [0.098], "polangle": [0.575959], "rotmeas": 20.0}
    ms = make("sr")
    print("metadata", cm.metadata(ms))
    data = record("sr", ms, "J1939-6342", standard, 16, True)
    print("sr.cells", data[:2, 0].tolist(), "journal", wb.read_journal(ms)["state"])
    print("sr.stage", wb.read_journal(ms)["stage"])
    sel = read(ms, "FIELD_ID") == 0
    print("sr.flags", int(read(ms, "FLAG")[sel].sum()), int(read(ms, "FLAG_ROW")[sel].sum()),
          "same spectrum", data[sel].tobytes() == np.repeat(data[:1], sel.sum(), axis=0).tobytes())
    print("repeat", data.tobytes() == record("sr2", ms, 0, standard, 7).tobytes())
    record("manual", make("manual"), [0, "3C286"], manual, None, True)
    record("polar", make("polar"), "3C286", polar, 11, True)
    record("lin", make("lin"), 1, cm.PointStokes(fn), None, True)
    record("circ", make("circ", [5, 6, 7, 8]), 1, cm.PointStokes(fn), None)
    for tag, corr in [("stokes", [1, 2, 3, 4]), ("reverse", [12, 11, 10, 9])]:
        attempt(tag, lambda: record(tag, make(tag, corr), 1, cm.PointStokes(fn),
                                   17)[:2, 0].tolist())
    source = tmp / "s.txt"
    source.write_text(sky.dumps_wsclean([
        sky.Source(name="A", ra=5.1462, dec=-1.11199, i=12., freq0=1.3e9, spi=(-0.1, -0.6)),
        sky.Source(name="B", ra=5.1440, dec=-1.11150, i=0.02, freq0=1.3e9, spi=(-1.,),
                   emaj=3e-5, emin=1e-5, pa=0.4)]), encoding="utf-8")
    print("sky.input", hashlib.sha256(source.read_bytes()).hexdigest())
    sky_obj = cm.SkyModel(source)
    attempt("sky.sources", sky_obj.sources)
    attempt("sky.describe", sky_obj.describe, "TGT")
    attempt("sky.default", sky_obj.describe)
    record("sky", make("sky"), 0, {"skymodel": str(source)}, 7, True)
    p = tmp / "p.lsm.html"
    p.write_text(sky.dumps_html([sky.Source(name="P", ra=5.1, dec=-1.1, i=1., q=0.1)]),
                 encoding="utf-8")
    attempt("p.sky", cm.set_model, ms, 0, {"skymodel": str(p)})
    single = cm.Manual(4, 1.4e9, [-0.6], v=0.04)
    for j, obj in enumerate([single, cm.Manual(4, 1e9, v=0.1),
                             cm.Manual(4, 1e9, [0], q=1)]):
        attempt("noant" + str(j), cm.set_model, ms, 1, obj)
    ms = make("frame")
    with wr.open_table(ms / "ANTENNA", readonly=False) as t:
        t.addrows(2)
        t.putcol("POSITION", np.array([5109224., 2006790., -3239100.])
                 + np.array([[10., 0, 0], [-10., 0, 0]]))
    record("frame", ms, "3C286", single, None, True)
    for code in (1, 3, 5):
        with wr.open_table(ms / "SPECTRAL_WINDOW", readonly=False) as t:
            t.putcol("MEAS_FREQ_REF", np.array([code], np.int32))
        attempt("ref" + str(code), lambda: cm.set_model(ms, [1, 0], single).get("channel0_frame"))
        attempt("ref.flat" + str(code), lambda: cm.set_model(
            ms, 1, cm.Manual(1, 1e9, q=0.1)).get("channel0_frame"))
    ms = make("sel", nchan=3)
    for j, field in enumerate((None, "", "*", "0", -1, 3, [], [1, "3C286", 0], "TGT,3C286",
                               "3c286", " 3C286 ", np.int64(1), [2, 0], True, 1.5)):
        attempt("field" + str(j), lambda: list(cm.set_model(ms, field, manual)["fields"]))
    for spw in (None, 0, "0", 1, -1, [0], [], "0:1", "*"):
        attempt("spw" + repr(spw), lambda: list(cm.set_model(ms, 0, manual, spw=spw)["fields"]))
    for field, spec in [(2, standard), (1, {"standard": "bad"}), (0, {"standard": "manual"}),
                        ("NOPE", standard), (1, {"standard": "PB2017", "source": "3C138"})]:
        attempt("invalid", cm.set_model, ms, field, spec)
    with wr.open_table(ms / "FIELD", readonly=False) as t:
        t.putcol("NAME", ["a", "a", "b"])
    attempt("duplicate", cm.set_model, ms, "a", cm.Manual(7, 1e9))
    print("duplicate cells", read(ms)[:3, 0, 0].tolist())
    with wr.open_table(ms / "SPECTRAL_WINDOW", readonly=False) as t:
        t.putcell("CHAN_FREQ", 0, np.array([22e9, 1e9, 0.5e9]))
    kw = dict(standard="caracal", source="0408-65")
    attempt("out", cm.set_model, ms, 2, kw)
    ext = cm.Standard(**kw, extrapolate=True)
    attempt("span", cm.extrapolated_span, ext, cm.metadata(ms), [2], [0])
    attempt("span.off", cm.extrapolated_span, cm.Standard(**kw), cm.metadata(ms), [2], [0])
    attempt("span.manual", cm.extrapolated_span, cm.Manual(1, 1e9), cm.metadata(ms), [2], [0])
    attempt("ext", cm.set_model, ms, 2, ext)
    with wr.open_table(ms / "SPECTRAL_WINDOW", readonly=False) as t:
        t.putcell("CHAN_FREQ", 0, np.array([5e8, 6e8, 7e8]))
    attempt("low", cm.extrapolated_span, ext, cm.metadata(ms), [2], [0])
    with wr.open_table(ms / "SPECTRAL_WINDOW", readonly=False) as t:
        t.putcell("CHAN_FREQ", 0, np.array([843e6, 1e9, 20e9]))
    attempt("edges", cm.set_model, ms, 2, ext)
    attempt("onechan", cm.set_model, make("one", nchan=1), 0, standard)
    ms = make("session")
    with wb.WriteBack(ms, stage="calibrate") as w:
        record("shared1", ms, 0, standard, None, session=w)
        record("shared2", ms, 1, {"standard": "PB2010", "source": "3C286"}, None, session=w)
    print("session", wb.read_journal(ms)["stage"], wb.read_journal(ms)["state"])
    scratch = make("scratch")
    record("usescratch.false", scratch, 0, {**standard, "usescratch": False}, None)
    record("cli.manual", make("cli"), [0], cm.Manual(2.5, 1.4e9, (-0.7,)), None)
    old = make("old")
    with wb.WriteBack(old) as w:
        w.ensure_column("MODEL_DATA")
        w.write("MODEL_DATA", 0, np.full((60, 16, 4), 2-3j, np.complex64))
    prior = read(old)
    changed = record("existing", old, "TGT", cm.Manual(1., 1e9), None)
    others = read(old, "FIELD_ID") != 2
    print("kept", prior[others].tobytes() == changed[others].tobytes())
    test = make("pb")
    with wr.open_table(test / "SPECTRAL_WINDOW", readonly=False) as t:
        t.putcell("CHAN_FREQ", 0, 3e9 + 1e3*np.arange(16))
    pb = record("pb", test, "3C286", cm.pb2013_xcal("3C286"), 11)
    print("pb.I", (pb[1, 0, 0]+pb[1, 0, 3]).real/2)
    ms = make("select", nchan=4)
    with wr.open_table(ms / "SPECTRAL_WINDOW", readonly=False) as t:
        t.addrows(1)
        t.putcell("CHAN_FREQ", 1, np.array([1., 1.1, 1.2, 1.3])*1e9)
        t.putcell("NUM_CHAN", 1, 4)
        t.putcell("MEAS_FREQ_REF", 1, 1)
        t.putcell("NAME", 1, "second")
    with wr.open_table(ms / "DATA_DESCRIPTION", readonly=False) as t:
        t.addrows(1)
        t.putcol("SPECTRAL_WINDOW_ID", np.array([1, 0], np.int32))
        t.putcol("POLARIZATION_ID", np.array([0, 0], np.int32))
    with wr.open_table(ms, readonly=False) as t:
        t.putcol("DATA_DESC_ID", np.arange(60, dtype=np.int32) % 2)
    print("multi", cm.metadata(ms))
    attempt("select", cm.set_model, ms, 1, single, spw="1")
    print("selected cells", read(ms)[:6, 0, 0].tolist())
    attempt("multi.std", cm.set_model, ms, [1, 0], cm.Standard(standard="PB2010"))
    attempt("select.name", cm.set_model, ms, 1, manual, spw="second")
    attempt("point.zero", cm.set_model, ms, 0, cm.PointStokes(
        lambda v: np.zeros((len(v), 4))), spw=0)
    attempt("zero.pol", cm.set_model, ms, 0, cm.Manual(1, 1e9, [0, 0],
            polindex=[0], polangle=[0]), spw=0)
    def missed(v):
        result = np.zeros((len(v), 4))
        result[1, 1] = 1
        return result
    attempt("point.middle", cm.set_model, ms, 0, cm.PointStokes(missed), spw=0)
    with wr.open_table(ms, readonly=False) as t:
        t.putcol("FIELD_ID", np.zeros(60, dtype=np.int32))
    attempt("absent", cm.set_model, ms, 2, manual)
    ms = make("block")
    with wr.open_table(ms, readonly=False) as t:
        t.putcol("FIELD_ID", np.repeat(np.arange(3, dtype=np.int32), 20))
    for j, col in enumerate(["MODEL_DATA", "MODEL_DATA", "MODEL_CUSTOM", "CORRECTED_DATA"]):
        events = []
        with wb.WriteBack(ms, stage="calibrate", on_chunk=lambda *a: events.append(a)) as w:
            r = cm.set_model(ms, 0, standard, chunk_rows=16, session=w, column=col)
        out = read(ms, col)
        print("write", j, col, r["column_added"], [e for e in events if e[1] == col],
              "data.rest", out[20:].tobytes() == read(ms, "DATA")[20:].tobytes(),
              "last", out[-1, 0].tolist())
    ms = make("preflight")
    attempt("before", cm.set_model, ms, [0, 2], standard)
    with core_ms.open_table(ms) as t:
        print("after", "MODEL_DATA" in t.colnames(), wb.read_journal(ms))


if __name__ == "__main__":
    try:
        with tempfile.TemporaryDirectory(dir=HERE) as tmp:
            probe(Path(tmp))
    except BaseException as exc:
        print("failed", type(exc).__name__, str(exc).split("\n", 1)[0])
        sys.exit(1)
