"""M18 paired probe. Run 'casa' in CASA 6.7.6, 'sample' or 'replay' in the wheel.

The only exchange format is the M18 stdout records. No installed file is an input.
"""
import json
import os
import runpy
import sys
import tempfile
from pathlib import Path

sys.tracebacklimit = 0
HERE = Path(__file__).resolve().parent


def manual(flux, spix, **kw):
    return dict(standard="manual", fluxdensity=flux, spix=spix, reffreq="1GHz", **kw)


def cases():
    i = [2., 0., 0., 0.]
    qu = [2., -0.3, 0.4, 0.1]
    p = dict(polindex=[0.1, 0.02, -0.03], polangle=[0.5, -0.2])
    cases = {
        "flat": manual(i, 0.),
        "one": manual(i, -0.7),
        "curve": manual(i, [-0.7, 0.3, -0.04]),
        "pol": manual(i, [-0.7, 0.3], **p),
        "override": manual(qu, [-0.7, 0.3], rotmeas=-10., **p),
        "rm": manual(qu, [-0.7], rotmeas=10.),
        "topo": manual(qu, [-0.7], rotmeas=10.),
        "v": manual([2., 0., 0., 0.1], -0.7),
        "circ": manual(qu, [-0.7, 0.3], **p),
        "fraction_only": manual(i, [-0.7, 0.3], polindex=[0.1]),
        "angle_only": manual(i, [-0.7, 0.3], polangle=[0.5]),
        "q_only": manual([2., 0.1, 0., 0.], [-0.7, 0.3], polangle=[0.5, -0.2]),
        "missing": dict(standard="manual", fluxdensity=i, spix=-0.7),
        "space": dict(standard="manual", fluxdensity=i, spix=-0.7, reffreq="1000 MHz"),
        "averaged": dict(manual(i, -0.7), scalebychan=False),
        "virtual": dict(manual(i, -0.7), usescratch=False),
        "man1934": dict(standard="manual", fluxdensity=[14.907688923, 0., 0., 0.],
                        reffreq="1.400000GHz", spix=[-0.19473727, -1.3843252, 0.60533435, 1.43e-6]),
        "pol286": dict(standard="manual", fluxdensity=[14.7172, 0., 0., 0.1],
                       reffreq="1.47GHz", spix=[-0.4507, -0.1798, 0.0357],
                       polindex=[0.098], polangle=[0.575959], rotmeas=20.),
        "short": manual([2., 0.1], [-0.7, 0.3]),
        "zero": manual([0., 0., 0., 0.], 0.),
        "negative": manual([-1., 0., 0., 0.], 0.),
        "sr": dict(standard="Stevens-Reynolds 2016"),
        "sr_high": dict(standard="Stevens-Reynolds 2016"),
        "pb10_high": dict(standard="Perley-Butler 2010"),
        "pb286": dict(standard="Perley-Butler 2017"),
        "pb138": dict(standard="Perley-Butler 2017"),
        "unknown": dict(standard="Perley-Butler 2017"),
    }
    for tag, config in cases.items():
        field = {"sr": "1934-638", "sr_high": "1934-638", "pb10_high": "1934-638",
                 "pb286": "3C286", "pb138": "3C138"}.get(tag, "M18")
        start, delta = (9_000_000_000, 1_000_000_000) if tag.endswith("high") else (
            800_000_000, 200_000_000)
        yield tag, field, start, delta, config


def emit(**record):
    print("M18 " + json.dumps(record, allow_nan=False, separators=(",", ":")), flush=True)


def failure(tag, exc):
    emit(tag=tag, error=type(exc).__name__, message=str(exc).split("\n", 1)[0])


def casa_case(tmp, tag, field, start, delta, config):
    import numpy as np
    from casatasks import setjy
    from casatools import measures, simulator, table

    path = str(tmp / (tag + ".ms"))
    frame = "TOPO" if tag == "topo" else "LSRK"
    circular = tag == "circ"
    me = measures()
    sm = simulator()
    try:
        sm.open(path)
        sm.setconfig(telescopename="ALMA", x=[0., 120., -120.], y=[0., -75., 75.],
                     z=[0., 0., 0.], dishdiameter=[12., 12., 12.], mount=["alt-az"],
                     antname=["A01", "A02", "A03"], padname=["P1", "P2", "P3"],
                     coordsystem="local", referencelocation=me.observatory("ALMA"))
        sm.setspwindow(spwname="probe", freq=str(start)+"Hz", deltafreq=str(delta)+"Hz",
                       freqresolution=str(delta)+"Hz", refcode=frame, nchannels=5,
                       stokes="RR RL LR LL" if circular else "XX XY YX YY")
        sm.setfeed(mode="perfect R L" if circular else "perfect X Y", pol=[""])
        sm.setlimits(shadowlimit=0.001, elevationlimit="-90deg")
        sm.setauto(autocorrwt=0.)
        sm.setfield(sourcename=field, sourcedirection=me.direction("J2000", "13h31m08s", "-30d00m00s"))
        sm.setfield(sourcename="OTHER", sourcedirection=me.direction("J2000", "13h32m08s", "-30d00m00s"))
        sm.settimes(integrationtime="10s", usehourangle=False,
                    referencetime=me.epoch("UTC", "2017/05/10/04:00:00"))
        sm.observe(field, "probe", starttime="0s", stoptime="20s")
        sm.observe("OTHER", "probe", starttime="30s", stoptime="40s")
    finally:
        sm.close()
        me.done()

    def column(sub, key, cell=False):
        t = table()
        t.open(path + sub)
        try:
            return t.getcell(key, 0) if cell else t.getcol(key)
        finally:
            t.close()

    freq = column("/SPECTRAL_WINDOW", "CHAN_FREQ", True).ravel()
    code = int(column("/SPECTRAL_WINDOW", "MEAS_FREQ_REF", True))
    corr = column("/POLARIZATION", "CORR_TYPE", True).ravel().tolist()
    ids = column("", "FIELD_ID").ravel()
    names = list(column("/FIELD", "NAME"))
    idx = names.index(field)
    if idx != 0 or not (np.any(ids == 0) and np.any(ids == 1)):
        raise ValueError("expected the probe field first and at least one row in each field")
    if code != (5 if tag == "topo" else 1) or freq.size != 5 or len(corr) != 4:
        raise ValueError("unexpected simulator frame or dimensions")
    t = table()
    t.open(path, nomodify=False)
    try:
        if "MODEL_DATA" in t.colnames():
            unity = np.zeros((4, len(freq), len(ids)), dtype=np.complex64)
            unity[[0, 3]] = 1
            t.putcol("MODEL_DATA", unity)
    finally:
        t.close()
    args = dict(scalebychan=True, usescratch=True)
    args.update(config)
    result = setjy(vis=path, field="0", spw="0", **args)
    vis = np.asarray(column("", "MODEL_DATA").transpose(2, 1, 0), dtype="<c8")
    if vis.shape != (len(ids), len(freq), 4):
        raise ValueError("unexpected CASA MODEL_DATA shape")
    emit(tag=tag, field=field, ids=ids.tolist(), freq=freq.tolist(), corr=corr, frame=code,
         epoch=float(column("", "TIME")[0]), result_type=type(result).__name__,
         phase=column("/FIELD", "PHASE_DIR", True).ravel().tolist(),
         xyz=column("/ANTENNA", "POSITION").T.tolist(), data=vis.tobytes().hex())


def casa():
    with tempfile.TemporaryDirectory(dir=HERE) as work:
        previous = Path.cwd()
        try:
            os.chdir(work)
            import casatasks
            try:
                emit(tag="version", version=str(casatasks.version()))
            except Exception as exc:
                failure("version", exc)
            for args in cases():
                try:
                    casa_case(Path(work), *args)
                except BaseException as exc:
                    failure(args[0], exc)
        finally:
            os.chdir(previous)


def sample():
    import numpy as np
    from snel import calmodels as cm

    for tag, field, start, delta, config in cases():
        try:
            hz = start + delta*np.arange(5, dtype=float)
            s = cm.spec_from_config(config).stokes(hz, field)
            emit(tag=tag, first=s[0].tolist(), last=s[-1].tolist())
        except Exception as exc:
            failure(tag, exc)


def replay(record, cfg, tmp):
    import numpy as np
    from astropy.utils import iers
    from snel import calmodels as cm, core_ms, core_ms_write as wr

    iers.conf.auto_download = False
    tag = record["tag"]
    hz = np.asarray(record["freq"], dtype=float)
    ids = np.asarray(record["ids"], np.int32)
    xyz = np.asarray(record["xyz"], dtype=float)
    make = runpy.run_path(str(HERE.parents[2] / "examples/w1_writeback.py"))["make_ms"]
    ms = make(tmp / (tag+".ms"), len(ids), len(hz), nant=len(xyz))
    with wr.open_table(ms / "ANTENNA", readonly=False) as t:
        t.addrows(len(xyz))
        t.putcol("POSITION", xyz)
    with wr.open_table(ms / "FIELD", readonly=False) as t:
        t.addrows(2)
        t.putcol("NAME", [record["field"], "OTHER"])
        for k in (0, 1):
            t.putcell("PHASE_DIR", k, np.array([record["phase"]]))
    with wr.open_table(ms, readonly=False) as t:
        t.putcol("TIME", np.full(len(ids), float(record["epoch"])))
        t.putcol("FIELD_ID", ids)
    with wr.open_table(ms / "SPECTRAL_WINDOW", readonly=False) as t:
        t.putcell("CHAN_FREQ", 0, hz)
        t.putcol("MEAS_FREQ_REF", np.array([record["frame"]], np.int32))
    with wr.open_table(ms / "POLARIZATION", readonly=False) as t:
        t.putcell("CORR_TYPE", 0, np.array(record["corr"], np.int32))
    receipt = cm.set_model(ms, 0, cfg)
    with core_ms.open_table(ms) as t:
        actual = t.getcol("MODEL_DATA")
    expected = np.frombuffer(bytes.fromhex(record["data"]), "<c8").reshape(len(ids), len(hz), 4)
    a = actual[ids == 0].astype(np.complex128)
    b = expected[ids == 0].astype(np.complex128)
    denom = cm.spec_from_config(cfg).stokes(hz, record["field"])[:, 0][None, :, None]
    cross = [1, 2]
    para = [0, 3]
    scale = np.abs(a[:, :, :1].real)
    emit(tag=tag, real_equal=bool(np.array_equal(a.real, b.real)),
         para_equal=bool(np.array_equal(a[..., para].real, b[..., para].real)),
         other_bytes=actual[ids != 0].tobytes() == expected[ids != 0].tobytes(),
         g1=float(np.max(np.abs(a-b)/denom)), g2_imag=float(np.max(np.abs(a.imag-b.imag)/denom)),
         c3a_cross=float(np.max(np.abs(b[..., cross])/scale)),
         c3a_imag=float(np.max(np.abs(b[..., para].imag)/scale)),
         c3a_zero=bool(np.all(a.imag == 0) and np.all(a[..., cross] == 0)
                       and np.array_equal(a[..., 0], a[..., 3])),
         frame=receipt.get("channel0_frame"), first_vis=a[0].view(float).tolist())


def main():
    if sys.argv[1:] == ["casa"]:
        casa()
    elif sys.argv[1:] == ["sample"]:
        sample()
    elif sys.argv[1:] == ["replay"]:
        configs = {tag: cfg for tag, _, _, _, cfg in cases()}
        seen = set()
        for line in sys.stdin:
            if not line.startswith("M18 "):
                continue
            r = json.loads(line[4:])
            tag = r["tag"]
            if tag == "version":
                emit(**r)
                continue
            if tag not in configs or tag in seen:
                raise ValueError("unexpected case")
            seen.add(tag)
            if "error" in r:
                emit(**r)
                continue
            try:
                with tempfile.TemporaryDirectory(dir=HERE) as work:
                    replay(r, configs[tag], Path(work))
            except BaseException as exc:
                failure(tag, exc)
        emit(tag="missing_records", cases=sorted(set(configs) - seen))
    else:
        raise ValueError("choose casa, sample or replay")


if __name__ == "__main__":
    try:
        main()
    except BaseException as exc:
        failure("fatal", exc)
        sys.exit(1)
