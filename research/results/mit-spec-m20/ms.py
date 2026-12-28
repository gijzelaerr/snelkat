"""M20 MS probes. Run plan, then prepare/snel on Windows and casa on glacier.

Plan and memory run without scratch files. Each disk run takes fresh copies of the
same generated inputs. The snapshots contain table values, never source text.
"""

import contextlib
import io
import json
import shutil
import sys
from pathlib import Path

sys.tracebacklimit = 0
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RUN = HERE / "run"
OFF = dict(
    growtime=0.0, growfreq=0.0, growaround=False,
    flagneartime=False, flagnearfreq=False, extendpols=False,
)
NEAR = dict(flagneartime=True, flagnearfreq=True)
E0 = dict(
    ntime="60s", combinescans=True, growtime=80.0, growfreq=80.0,
    growaround=True, **NEAR,
)
COLUMNS = (
    "FLAG", "FLAG_ROW", "FIELD_ID", "SCAN_NUMBER", "DATA", "SIGMA", "WEIGHT",
    "TIME", "ANTENNA1", "ANTENNA2", "DATA_DESC_ID", "ARRAY_ID", "OBSERVATION_ID",
)


def error(exc):
    lines = str(exc).splitlines()
    return type(exc).__name__ + " " + (lines[0] if lines else "")


def probes(np):
    # Rows are (seconds from T0, antenna1, antenna2, scan, field, DDID).
    def item(name, rows, mask, calls, direct=None, row_flags=()):
        n, m, p = mask.shape
        assert len(rows) == n and p == 4 and n and m
        fr = np.zeros(n, bool)
        fr[list(row_flags)] = True
        manifest = {
            "name": name, "calls": [dict(mode="extend", flagbackup=False, **call)
                                     for call in calls],
            "direct": direct or {}, "shape": list(mask.shape),
            "input_flags": int(mask.sum()),
        }
        return manifest, np.array(rows, float), mask, fr

    def grid(name, seeds, options, n=5, m=5, row_flags=(), times=None, scans=None):
        rows = [(8 * i if times is None else times[i], 0, 1,
                 1 if scans is None else scans[i], 0, 0) for i in range(n)]
        flag = np.zeros((n, m, 4), bool)
        for pos in seeds:
            flag[pos if len(pos) == 3 else (*pos, 0)] = True
        return item(name, rows, flag, [options], row_flags=row_flags)

    dot = [(2, 2)]
    ring = [(1, 1), (1, 2), (1, 3), (2, 1), (2, 3), (3, 1), (3, 2), (3, 3)]
    yield grid("defaults", [(0, 0), (0, 1), (0, 2), (3, 4, 2)], {})
    yield grid("none", dot, OFF)
    yield grid("pol_off", [(1, 1), (1, 2, 1)], dict(OFF, growfreq=40.0))
    yield grid("blank", [], E0)
    yield grid("full", list(np.ndindex(5, 5, 4)), E0)
    yield grid("singleton", [(0, 0)], E0, 1, 1)
    yield grid("one_row", [(0, 0)], dict(OFF, **NEAR), 1, 5)
    yield grid("one_chan", [(0, 0)], dict(OFF, **NEAR), 5, 1)
    yield grid("time", dot, dict(OFF, flagneartime=True))
    yield grid("freq", dot, dict(OFF, flagnearfreq=True))
    yield grid("cross", dot, dict(OFF, **NEAR))
    yield grid("corners", [(0, 0), (4, 4)], dict(OFF, **NEAR))
    yield grid("near_before", dot, dict(OFF, **NEAR, growtime=60.0, growfreq=60.0))
    yield grid("three", [(0, 1), (0, 2), (1, 0), (1, 2), (2, 0)],
               dict(OFF, **NEAR, growaround=True))
    for k in (4, 5, 8):
        yield grid(f"ring{k}", ring[:k], dict(OFF, growaround=True))
    yield grid("diags5", [ring[i] for i in (0, 2, 5, 7, 6)], dict(OFF, growaround=True))
    yield grid("edge5", [(0, 1), (0, 3), (1, 1), (1, 2), (1, 3)],
               dict(OFF, growaround=True))
    yield grid("cascade", [(1, 1), (1, 2), (1, 3), (2, 1), (3, 2), (3, 3)],
               dict(OFF, growaround=True))
    yield grid("around_before", ring[:5], dict(OFF, growaround=True, growfreq=60.0))
    for label, rate in (("zero", 0.0), ("low", 0.01), ("below", 39.99),
                        ("eq", 40.0), ("above", 40.01), ("max", 100.0)):
        yield grid("time_" + label, [(0, 0), (1, 0)], dict(OFF, growtime=rate))
        yield grid("freq_" + label, [(0, 0), (0, 1)], dict(OFF, growfreq=rate))
    for label, rate in (("third", 100.0 / 3), ("next", 33.33333333333334)):
        yield grid(label, [(0, 0)], dict(OFF, growfreq=rate, growtime=rate), 3, 3)
    grow = dict(OFF, growfreq=40.0, growtime=40.0)
    yield grid("joint", [(0, 0), (0, 1), (1, 2), (2, 2)], grow)
    yield grid("row_feedback", [(0, 0), (0, 1), (1, 2)], grow)
    yield grid("col_feedback", [(0, 0), (1, 0), (2, 1)], grow)
    yield grid("split_pol", [(1, 1), (1, 2, 1)], dict(grow, extendpols=True))
    yield grid("same_pol", [(1, 1), (1, 2)], dict(grow, extendpols=True))
    yield grid("pol_union", [(1, 1), (1, 1, 2), (4, 3, 3)], dict(OFF, extendpols=True))
    yield grid("corr", [(0, 1), (1, 2, 1), (2, 3, 3)],
               dict(OFF, extendpols=True, correlation="XX,XY,YX"))
    yield grid("channels", [(1, 2), (3, 3)], dict(OFF, flagnearfreq=True, spw="0:0;2;4"))
    yield grid("selected_rate", [(0, 1), (1, 0), (1, 1)],
               dict(OFF, growfreq=50.0, spw="0:1~2"))
    yield grid("row_true", dot, dict(OFF, **NEAR, extendpols=True), row_flags=(0, 2))
    yield grid("row_fills", [(0, 0), (0, 1)], dict(grow, extendpols=True))
    yield grid("unsorted", dot, dict(OFF, flagneartime=True), times=[2, 3, 5, 0, 1])
    yield grid("tied", dot, dict(OFF, flagneartime=True), times=[0, 1, 1, 1, 2])
    for label, seconds in (("early", 59.985), ("late", 59.995), ("exact", 60.0)):
        yield grid("boundary_" + label, [(0, 2)], dict(OFF, flagneartime=True, ntime="60s"),
                   n=3, times=[0, seconds, 65])
    yield grid("rebase", [(1, 1), (4, 3)], dict(OFF, flagneartime=True, ntime="60s"),
               n=6, times=[0, 95, 121, 130, 154.98, 154.995])
    for label, opts in [("scan", {}), ("separate", {"ntime": "60s"}),
                        ("combine", {"ntime": "60s", "combinescans": True}),
                        ("restrict", {"scan": "1,3", "ntime": 60.0, "combinescans": True}),
                        ("scan_combine", {"combinescans": True})]:
        yield grid(label, [(1, 2)], dict(OFF, flagneartime=True, **opts),
                   scans=[1, 1, 2, 2, 3])

    # Several pairs share antenna 0. Include an auto, a reversed pair, an
    # unrelated pair and two holes on pair 0-1. Seeds differ per pair.
    pairs = [(0, 1), (0, 2), (0, 0), (1, 0), (2, 3)]
    rows = [(8 * t, a, b, 1, 0, 0) for t in range(5) for a, b in pairs
            if (a, b) != (0, 1) or t not in (1, 3)]
    for label, sel in [("baselines", ""), ("one_ant", "m000"),
                       ("one_pair", "m000&m001"), ("autos", "m000&&&"),
                       ("sparse", ""), ("all_incident", "")]:
        flag = np.zeros((len(rows), 6, 4), bool)
        for r, (s, a, b, *_) in enumerate(rows):
            if s == 16 and (a, b) == (0, 1):
                flag[r, 1, 0] = True
            if label == "all_incident" and s == 16 and 0 in (a, b):
                flag[r] = True
            if label in ("one_ant", "one_pair", "autos") and s == 16:
                flag[r, pairs.index((a, b)), 1] = True
        opts = dict(OFF, antenna=sel, flagneartime=True, extendpols=True)
        if label == "sparse":
            opts = dict(OFF, growtime=30.0)
        yield item(label, rows, flag, [opts])

    for label, opts in [("ddids", {}), ("mixed_spw", {"spw": "0:1~2,1:3~4"})]:
        rows = [(8 * t, 0, 1, 1, 0, d) for t in range(5) for d in (0, 1)]
        flag = np.zeros((len(rows), 6, 4), bool)
        flag[2, 2, 0] = flag[7, 3, 1] = True
        yield item(label, rows, flag, [dict(OFF, **NEAR, **opts)])

    # Small gate-2 analogues, without any archived observation.
    pairs = [(a, b) for a in range(5) for b in range(a + 1, 5)]
    for k in range(1, 7):
        rng = np.random.default_rng(2026122800 + k)
        fields = [0] if k == 1 else [0, 1]
        scans = [8, 14, 22, 23] if k == 3 else None
        rows = []
        for j, scan in enumerate([8, 9, 14, 22, 23] if k == 3 else [4, 6, 7]):
            f = ([0, 0, 1] if k == 4 else [0, 1, 0, 1, 0])[j]
            for i in range(8):
                s = 600 * j + 8 * i
                sc = scan
                if k == 4 and scan == 4 and i >= 4:
                    sc = 99
                if k == 4 and scan in (4, 6) and i == 7:
                    s = 600 * j + (59.985 if scan == 4 else 59.995)
                for a, b in pairs:
                    if k == 4 and scan == 4 and (a, b) == (0, 4) and i in (1, 2):
                        continue
                    rows.append((s, a, b, sc, f, 0))
        m = 128 if k == 3 else 16
        flag = np.zeros((len(rows), m, 4), bool)
        if k == 6:
            flag[30:50, 3:10, 0] = True
        else:
            flag[:] = rng.random(flag.shape) < (0.015 if k != 5 else 0.035)
            flag[10:15, : (4 * m + 4) // 5, 1] = True
        if k == 4:
            flag[0, 5, 0] = flag[78, 7, 0] = True
        calls = [dict(E0, field=str(f)) for f in fields]
        if scans:
            for call in calls:
                call["scan"] = ",".join(map(str, scans))
        direct = {"whole": dict(fields=fields, scans=scans, stage="e0",
                                flag_backup="e0_before_extend"),
                  "blocks": dict(fields=fields, scans=scans, stage="e0",
                                 flag_backup="e0_before_extend", chunk_rows=50, batch_rows=5)}
        if k == 1:
            direct.update(
                defaults=dict(fields=fields), empty=dict(fields=[]),
                absent=dict(fields=[99]), no_scans=dict(fields=fields, scans=[]),
                settings=dict(fields=fields, settings=OFF),
                partial=dict(fields=fields, settings={"extendpols": False}),
                interval=dict(fields=fields, settings={"ntime": 16.0}),
            )
        yield item(f"x{k}", rows, flag, calls, direct, row_flags=(3, 70))


def memory(np, spec, rows, flag, fr, step):
    # In-memory column fixture for the public prepare/apply pair. No MS access.
    from snel import flagdata as fd

    n, m, nc = flag.shape
    t, a, b, scan, field, ddid = rows.T
    ids = np.arange(int(ddid.max()) + 1)
    cols = dict(
        TIME=t + 61041.0 * 86400.0, ANTENNA1=a.astype(int), ANTENNA2=b.astype(int),
        SCAN_NUMBER=scan.astype(int), FIELD_ID=field.astype(int),
        DATA_DESC_ID=ddid.astype(int), ARRAY_ID=np.zeros(n, int),
        OBSERVATION_ID=np.zeros(n, int), FLAG=flag.copy(), FLAG_ROW=fr.copy(),
    )
    meta = fd.Meta(
        path=HERE, main=cols, ant_names=[f"m{i:03d}" for i in range(6)],
        ant_pos=np.zeros((6, 3)), ant_diam=np.full(6, 13.5),
        field_names=["M20-A", "M20-B"], field_dir=np.zeros((2, 2)),
        spw_freq=[1.1e9 + 2e8 * i + np.arange(m) * 1e6 for i in ids],
        spw_width=[np.full(m, 1e6) for i in ids], spw_names=[f"spw{i}" for i in ids],
        dd_spw=ids, dd_pol=np.zeros(len(ids), int), pol_corr=[[9, 10, 11, 12]],
        processor_type=["CORRELATOR"], nchan=m, ncorr=nc,
    )

    class Columns:
        def chunks(self):
            return [(i, min(step, n - i)) for i in range(0, n, step)]

        def chunk_rows(self):
            return step

        def read(self, name, start, count):
            return cols[name][start:start + count].copy()

        def read_rows(self, name, positions):
            return cols[name][positions].copy()

        def write_flags(self, start, values, flag_row=None):
            cols["FLAG"][start:start + len(values)] = values
            if flag_row is not None:
                cols["FLAG_ROW"][start:start + len(flag_row)] = flag_row

    replies = []
    for call in spec["calls"]:
        params = call.copy()
        del params["mode"], params["flagbackup"]
        selection = {k: params.pop(k) for k in ("antenna", "correlation", "spw", "scan", "field")
                     if k in params}
        plan = fd.prepare(HERE, "extend", selection, params, meta=meta)
        replies.append(fd.apply(Columns(), plan).as_dict())
    return cols["FLAG"], cols["FLAG_ROW"], replies


def in_memory(np):
    ok = []
    rejected = []
    for spec, rows, flag, fr in probes(np):
        name = spec["name"]
        try:
            wide, wr, result = memory(np, spec, rows, flag, fr, len(rows))
            small, sr, other = memory(np, spec, rows, flag, fr, 5)
            same = (wide.tobytes() == small.tobytes() and wr.tobytes() == sr.tobytes()
                    and result == other)
            changed = np.argwhere(wide != flag)
            print(name, "same" if same else "DIFF", len(changed),
                  changed[:8].tolist(), "row", int(np.sum(wr != fr)),
                  "counts", [list(r["extra"]["added"].values()) for r in result])
            if name.startswith("x"):
                print(name, "full FLAG digest", result[-1]["flag_sha256"])
            ok.append(same)
            if not same:
                print(name, "wide vs five", np.argwhere(wide != small).tolist(),
                      "wide", result, "five", other)
                for width in (1, 3, 6, 9, 10, 11, 50):
                    xx, _, _ = memory(np, spec, rows, flag, fr, width)
                    print(name, width, "added", np.argwhere(xx != flag).tolist())
        except BaseException as exc:
            rejected.append(name)
            print(name, error(exc))
    print("matched", sum(ok), "differed", len(ok) - sum(ok), "exceptions", rejected)
    return int(not all(ok) or rejected != ["scan_combine"])


def create(np, fixture, path, rows, mask, fr):
    from snel import core_ms_write

    n, m, _ = mask.shape
    t, a, b, scan, field, ddid = rows.T
    # Reuse the export's synthetic MS fixture writers. No astrometry or downloads.
    xyz = np.array([5109360.0, 2006852.0, -3238948.0]) + np.array(fixture["ENU"])
    with fixture["_ms"](path, n, m) as table:
        fixture["_main_rows"](table, fixture["T0"] + t, a, b, scan, ddid,
                              xyz[a.astype(int)] - xyz[b.astype(int)])
        table.putcol("FIELD_ID", field.astype(np.int32))
        table.putcol("FLAG", mask)
        table.putcol("FLAG_ROW", fr)
        table.putcol("DATA", np.ones(mask.shape, np.complex64))
    bands = [(1.1e9 + i * 2.0e8, 1.0e6, m) for i in range(int(ddid.max()) + 1)]
    fixture["_subtables"](path, xyz, ("M20-A", 1.2, -0.5), bands, "M20")
    if field.max() > 0:
        with core_ms_write.open_table(path / "FIELD", readonly=False) as table:
            table.addrows(1)
            table.putcell("NAME", 1, "M20-B")
            table.putcell("CODE", 1, "T")
            table.putcell("NUM_POLY", 1, np.int32(0))
            table.putcell("TIME", 1, fixture["T0"])
            for key in ("PHASE_DIR", "DELAY_DIR", "REFERENCE_DIR"):
                table.putcell(key, 1, np.array([[1.5, -0.5]]))


def snap(np, ms, engine):
    if engine == "casa":
        from casatools import table

        tb = table()
        tb.open(str(ms), nomodify=True)
        try:
            return {k: np.ascontiguousarray(tb.getcol(k).T) for k in COLUMNS}
        finally:
            tb.close()
    from snel import core_ms

    with core_ms.open_table(ms) as tb:
        return {k: np.ascontiguousarray(tb.getcol(k)) for k in COLUMNS}


def perform(np, engine, name, spec, arm, folder):
    src = RUN / "inputs" / (name + ".ms")
    ms = folder / (arm + ".ms")
    shutil.copytree(src, ms)
    before = snap(np, ms, engine)
    if list(before["FLAG"].shape) != spec["shape"]:
        raise ValueError("unexpected FLAG axes")
    if int(before["FLAG"].sum()) != spec["input_flags"]:
        raise ValueError("initial FLAG count changed")
    np.savez_compressed(folder / (arm + "-before.npz"), **before)
    replies = []
    failure = None
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            if arm == "task":
                if engine == "casa":
                    from casatasks import flagdata
                else:
                    from snel.tasks import flagdata
                for call in spec["calls"]:
                    replies.append(flagdata(vis=str(ms), **call))
            else:
                from snel.flag_extend import extend_ms

                kw = spec["direct"][arm].copy()
                replies.append(extend_ms(ms, kw.pop("fields"), **kw))
    except BaseException as exc:
        failure = error(exc)
    after = snap(np, ms, engine)
    np.savez_compressed(folder / (arm + "-after.npz"), **after)
    changes = np.argwhere(after["FLAG"] != before["FLAG"])
    result = {
        "name": name, "arm": arm, "error": failure, "replies": replies,
        "changed": len(changes), "first": changes[:16].tolist(),
        "row_changes": np.flatnonzero(before["FLAG_ROW"] != after["FLAG_ROW"]).tolist(),
        "other_changes": [k for k in COLUMNS[2:] if not np.array_equal(before[k], after[k])],
    }
    (folder / (arm + ".json")).write_text(json.dumps(result, default=str, indent=2))
    print(name, arm, failure or len(changes), "changed", result["first"][:4])
    return failure is None


def main(mode):
    import numpy as np

    if mode == "memory":
        return in_memory(np)

    if mode in ("plan", "prepare"):
        import runpy

        fixture = runpy.run_path(str(ROOT / "tools/oracles/casa/v8b_cases.py"))
        for func in ("_ms", "_subtables", "_main_rows"):
            assert callable(fixture[func])
        specs = {}
        if mode == "prepare":
            (RUN / "inputs").mkdir(parents=True, exist_ok=False)
        for spec, rows, mask, fr in probes(np):
            name = spec["name"]
            assert name not in specs
            specs[name] = spec
            if mode == "prepare":
                create(np, fixture, RUN / "inputs" / (name + ".ms"), rows, mask, fr)
        manifest = json.dumps(specs, indent=2)
        print(len(specs), "MS cases", sum(len(s["calls"]) for s in specs.values()),
              "task calls per engine", sum(len(s["direct"]) for s in specs.values()),
              "direct calls")
        print(" ".join(specs))
        if mode == "prepare":
            (RUN / "plan.json").write_text(manifest)
        return 0

    if mode not in ("snel", "casa"):
        raise ValueError("choose plan, memory, prepare, snel or casa")
    specs = json.loads((RUN / "plan.json").read_text())
    out = RUN / mode
    out.mkdir(exist_ok=False)
    if mode == "casa":
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            import casatasks
            import casatools

            versions = {}
            for module in (casatasks, casatools):
                try:
                    versions[module.__name__] = module.version()
                except BaseException as exc:
                    versions[module.__name__] = error(exc)
    else:
        from snel import __version__

        versions = dict(snelkat=__version__)
    versions["numpy"] = np.__version__
    print(versions)
    (out / "version.json").write_text(json.dumps(versions, default=str))
    failures = []
    for name, spec in specs.items():
        folder = out / name
        folder.mkdir()
        for arm in ["task"] + (list(spec["direct"]) if mode == "snel" else []):
            try:
                ok = perform(np, mode, name, spec, arm, folder)
            except BaseException as exc:
                ok = False
                print(name, arm, error(exc))
                (folder / (arm + "-failure.json")).write_text(
                    json.dumps({"error": error(exc)}))
            if not ok:
                failures.append([name, arm])
    print("failed calls (retain for diagnosis)", failures)
    return int(bool(failures))


if __name__ == "__main__":
    try:
        status = main(*sys.argv[1:])
    except BaseException as exc:
        print(error(exc))
        status = 1
    sys.exit(status)
