"""M3 black-box probes. On Windows pass --glacier to include the WSL step.

Only temporary empty tables in this script's directory. JSON lines on stdout.
No stored comments are returned. wire() reads data products only, using the
generic table format in the export's core/src/{ms_desc,aipsio}.rs.
"""

import json
import os
import struct
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent
os.environ.update(OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", RAYON_NUM_THREADS="4")
SEEN = {}
ERRORS = []


def report(label, **result):
    print(json.dumps(dict(probe=label, **result), separators=(",", ":")), flush=True)


def evidence(label, value):
    # Preserve order even when two dictionaries have the same keys.
    signature = json.dumps(value)
    if signature in SEEN:
        report(label, same_as=SEEN[signature])
    else:
        SEEN[signature] = label
        report(label, result=value)


def failed(label, exc):
    ERRORS.append(label)
    report(label, error=type(exc).__name__, message=str(exc))


def wire(file):
    """Extract the typed fields a reader might coerce. Reject unfamiliar encodings."""
    data = memoryview(file.read_bytes())
    pos = 4  # Skip outer marker.

    def take(n):
        nonlocal pos
        if not 0 <= n <= len(data) - pos:
            raise ValueError(("bad length", pos, n))
        pos += n
        return data[pos - n : pos]

    def number(fmt="i"):
        return struct.unpack(">" + fmt, take(struct.calcsize(">" + fmt)))[0]

    def string():
        return bytes(take(number("I"))).decode("utf-8")

    @contextmanager
    def block(*expected):
        end = pos + number("I")
        name, version = string(), number()
        if expected and name not in expected:
            raise ValueError((pos, name, expected))
        yield version
        if pos != end:
            raise ValueError((name, pos, end))

    def sizes(fmt="i"):
        return [number(fmt) for _ in range(number("I"))]

    def shape():
        with block("IPosition") as v:
            return sizes({1: "i", 2: "q"}[v])

    def fields():
        result = []
        with block("RecordDesc") as v:
            for _ in range(number()):
                name, code = string(), number()
                extra = None
                if code == 25:
                    extra = fields()
                elif 13 <= code <= 24:
                    extra = shape()
                elif code == 12:
                    extra = string()
                if v >= 2:
                    string()
                result.append((name, code, extra))
        return result

    def scalar(code):
        if code in (11, 12):
            return string()
        if code in (9, 10):
            return [scalar(code - 2), scalar(code - 2)]
        return number({0: "?", 1: "b", 2: "B", 3: "h", 4: "H", 5: "i",
                       6: "I", 7: "f", 8: "d", 29: "q"}[code])

    def values(desc):
        out = []
        for key, code, extra in desc:
            if code == 25:
                value = values(extra) if extra else record()
            elif 14 <= code <= 24:
                with block() as version:
                    if version != 3:
                        raise ValueError(("array version", key, version))
                    value = [sizes(), [scalar(code - 13) for _ in range(number("I"))]]
            else:
                value = scalar(code)
            out.append([key, code, value])
        return out

    def record():
        with block("TableRecord", "Record"):
            desc = fields()
            number()  # record kind
            return values(desc)

    def column():
        if number() != 1:
            raise ValueError(("column", pos))
        kind = string()
        if number() != 1:
            raise ValueError(("base", pos))
        name = string()
        string()  # comment
        manager, group = string(), string()
        code, option, rank = number(), number(), number()
        array = kind.startswith("ArrayColumnDesc")
        dims = shape() if array else None
        limit, keys = number("I"), record()
        if number() != 1:
            raise ValueError(("derived", pos))
        default = scalar(0 if array else code)
        return [name, code, rank, dims, option, manager, group, limit, keys, default]

    number("I")
    if string() != "Table":
        raise ValueError("unexpected envelope")
    rows = number({2: "I", 3: "Q"}[number()])
    number()  # payload endian flag
    if string() != "PlainTable":
        raise ValueError("expected plain table")
    with block("TableDesc") as version:
        name, revision = string(), string()
        string()  # comment
        keys, private = record(), record()
        columns = [column() for _ in range(number("I"))]
    return dict(version=version, name=name, revision=revision, rows=rows,
                keys=keys, private=private, columns=columns)


def tables(root):
    # Only tables generated by this run. Never traverse installation directories.
    for top in sorted(root.iterdir()):
        if (top / "table.dat").is_file():
            yield top
            for sub in sorted(top.iterdir()):
                if (sub / "table.dat").is_file():
                    yield sub


def observe(root, reader):
    names = []
    for path in tables(root):
        name = path.relative_to(root).as_posix()
        names.append(name)
        decoded = None
        try:
            decoded = wire(path / "table.dat")
            evidence("wire/" + name, decoded)
        except Exception as exc:
            failed("wire/" + name, exc)
        try:
            reader(name, path, decoded)
        except Exception as exc:
            failed("open/" + name, exc)
    report("inventory", tables=names, errors=ERRORS)


def windows(root, include_casa):
    import snel
    from snel import core_ms_write as w

    report("snelkat", version=snel.__version__, creator=w.has_creator(),
           types=w.VALUETYPES)
    with w.default_ms(root / "default.ms"):
        pass
    for sub in ("MAIN", "SOURCE", "POINTING"):
        with w.default_ms_subtable(sub, root / ("single-" + sub)):
            pass
    for vis, real in [("G Jones", False), ("K Jones", True)]:
        w.create_caltable(root / vis[0], vis, {}, {}, "default.ms", float_param=real)

    def check(name, path, desc):
        rows, cols = w.describe(path)
        typed = [[n, int(t), bool(a)] for n, (t, a) in cols.items()]
        if desc is None:
            report("snel/" + name, rows=rows, columns=typed)
        elif rows != desc["rows"] or typed != [
            [c[0], c[1], c[3] is not None] for c in desc["columns"]
        ]:
            raise ValueError(("snel.describe differs from wire", rows, typed))
        else:
            report("snel/" + name, rows=rows, checked_columns=len(typed))

    observe(root, check)
    if ERRORS:
        raise RuntimeError("Windows table validation failed")
    if include_casa:
        script = "/mnt/d/" + HERE.joinpath("casa.py").as_posix().split(":/", 1)[1]
        # glacier: CASA 6.7.6 lives in the docker image rang-o-casa under WSL, not in /opt of WSL itself.
        d = "/mnt/d/rang/tmp/m3-spec/src"
        cmd = ["wsl", "-d", "Ubuntu", "--", "docker", "run", "--rm", "--network", "none", "-e", "HOME=/tmp",
               "-v", f"{d}:{d}", "--entrypoint", "/opt/casa/bin/python", "rang-o-casa:6.7.6.14", "-I", script,
               root.name]
        subprocess.run(cmd, check=True)


def native(value):
    if isinstance(value, dict):
        return {k: native(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [native(x) for x in value]
    if hasattr(value, "tolist"):
        return dict(dtype=str(value.dtype), shape=list(value.shape), data=native(value.tolist()))
    if isinstance(value, complex):
        return [value.real, value.imag]
    return value


def casa(root):
    import casatools as ct

    report("CASA", version=ct.version_string() if hasattr(ct, "version_string") else ct.version())
    for tool in ("simulator", "ms", "table", "calibrater"):
        try:
            obj = getattr(ct, tool)()
            methods = [x for x in dir(obj) if x.startswith(("create", "open", "getdesc"))]
            report(tool, api=methods)
            if hasattr(obj, "done"):
                obj.done()
        except Exception as exc:
            failed("api/" + tool, exc)

    def read(name, path, desc):
        tb = ct.table()
        try:
            if tb.open(str(path), nomodify=True) is False:
                raise RuntimeError("table.open returned false")
            names = list(tb.colnames())
            result = []
            for col in names:
                d = tb.getcoldesc(col)
                scalar = bool(tb.isscalarcol(col)) if hasattr(tb, "isscalarcol") else None
                result.append([col, d["valueType"], scalar,
                               d.get("ndim"), d.get("shape"), d.get("option"),
                               d.get("dataManagerType"), d.get("dataManagerGroup"),
                               tb.getcolkeywords(col)])
            info = tb.info()
            evidence("casa/" + name, native(dict(
                rows=tb.nrows(), table_type=info.get("type"), subtype=info.get("subType"),
                keys=tb.getkeywords(), columns=result)))
            if desc and names != [c[0] for c in desc["columns"]]:
                raise ValueError("colnames differ from stored order")
        finally:
            tb.done()

    if root is not None:
        # The Windows side already emitted the wire records.
        for path in tables(root):
            name = path.relative_to(root).as_posix()
            try:
                read("snel/" + name, path, None)
            except Exception as exc:
                failed("casa/snel/" + name, exc)

    # Schema-only creation. No observing, predicting, calibration or solving.
    products = Path.cwd() / "products"
    products.mkdir()
    ms = products / "empty.ms"
    sim = ct.simulator()
    try:
        report("simulator.open", result=native(sim.open(str(ms))))
    except Exception as exc:
        failed("simulator.open", exc)
    finally:
        try:
            if hasattr(sim, "close"):
                sim.close()
            else:
                sim.done()
        except Exception as exc:
            failed("simulator.close", exc)

    for kind, mode in [("G", "Complex"), ("K", "Float")]:
        for attach in (False, True):
            label = kind + ("-attached" if attach else "-standalone")
            path = products / label
            cb = ct.calibrater()
            try:
                if attach:
                    if not (ms / "table.dat").is_file():
                        break
                    cb.open(str(ms), addcorr=False, addmodel=False)
                ok = cb.createcaltable(str(path), mode, kind, True)
                report(label, partype=mode, caltype=kind, singlechan=True, result=native(ok))
            except Exception as exc:
                failed(label, exc)
            finally:
                try:
                    cb.done()
                except Exception as exc:
                    failed(label + "/done", exc)
            if (path / "table.dat").is_file():
                break
        if not (path / "table.dat").is_file():
            failed("missing/" + kind, RuntimeError("no calibration table created"))
    if not (ms / "table.dat").is_file():
        failed("missing/MS", RuntimeError("no MS created"))
    observe(products, read)


def main():
    args = sys.argv[1:]
    source = None
    if os.name == "nt":
        if args not in (["--windows-only"], ["--glacier"]):
            raise SystemExit("Choose --windows-only or --glacier")
    elif args:
        source = (HERE / args[0]).resolve(strict=True)
        if len(args) != 1 or source.parent != HERE or not source.name.startswith("m3-"):
            raise SystemExit("Expected a run directory beside this probe")
    report("wire-format", column="name,type,ndim,shape(null=scalar),option,dm,group,"
           "max_length,keywords,default_or_array_flag",
           keyword="name,type,value (arrays=[shape,items], records=[keywords])")
    report("casa-format", column="name,valueType,scalar,ndim,shape,option,dm,group,keywords")
    with tempfile.TemporaryDirectory(prefix="m3-", dir=HERE) as scratch:
        os.chdir(scratch)
        try:
            if os.name == "nt":
                windows(Path(scratch), args == ["--glacier"])
            else:
                casa(source)
        finally:
            os.chdir(HERE)


if __name__ == "__main__":
    main()
