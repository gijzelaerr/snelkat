"""M20. Observe only public calls on in-memory inputs. Print deltas, never traces."""

import sys

sys.tracebacklimit = 0


def error(exc):
    lines = str(exc).splitlines()
    return type(exc).__name__ + " " + (lines[0] if lines else "")


def report(name, call):
    try:
        print(name, call())
    except BaseException as exc:
        print(name, error(exc))


def main():
    import numpy as np
    from snel import core
    from snel import flag_extend as fe

    off = dict(
        growtime=0.0, growfreq=0.0, growaround=False, flagneartime=False,
        flagnearfreq=False, extendpols=False,
    )
    near = dict(flagneartime=True, flagnearfreq=True)
    grow = dict(growtime=40.0, growfreq=40.0)
    keys = "neartime nearfreq growaround grown growfreq growtime extendpols".split()
    print("numpy", np.__version__, "counts", *keys)
    omitted = object()

    def case(name, seeds=(), shape=(5, 5, 1), *, opts=omitted, rows=None,
             dtype=np.uint8, stride=1, value=1, readonly=False, **params):
        def run():
            n, m, *rest = shape
            buf = np.zeros((n, m * stride, *rest), dtype)
            x = buf[:, ::stride]
            for coord in seeds:
                x[coord] = value
            if readonly:
                x.flags.writeable = False
            before = x.copy()
            meta = [np.zeros(n, int), np.ones(n, int), np.arange(n, dtype=float),
                    np.zeros(n, int)]
            for i, col in (rows or {}).items():
                meta[i] = np.asarray(col)
            if opts is omitted:
                result = fe.extend_flags(x, *meta, dict(off, **params))
            elif opts == "omit":
                result = fe.extend_flags(x, *meta)
            else:
                result = fe.extend_flags(x, *meta, settings=opts)
            delta = ["".join(map(str, ijk)) + ("!" if before[tuple(ijk)] else "")
                     for ijk in np.argwhere(before != x)]
            if list(result) != keys or any(type(v) is not int for v in result.values()):
                return result, delta
            return " ".join(str(result[k]) for k in keys) + " / " + " ".join(delta)
        report(name, run)

    mid = [(2, 2)]
    dot = [(2, 2, 0)]
    ring = [(1, 1), (1, 2), (1, 3), (2, 1), (2, 3), (3, 1), (3, 2), (3, 3)]
    case("noop", mid)
    case("blank", opts="omit")
    case("full", list(np.ndindex(5, 5)), opts="omit")
    case("time", mid, flagneartime=True)
    case("freq", mid, flagnearfreq=True)
    case("cross", mid, **near)
    case("corners", [(0, 0), (4, 4)], **near)
    case("single", [(0, 0, 0)], (1, 1, 2), opts="omit")
    case("one-row", [(0, 0)], (1, 5, 1), **near)
    case("one-chan", [(0, 0)], (5, 1, 1), **near)
    case("diagonal", [(1, 1), (2, 2)], **near)
    case("sandwich", [(1, 1), (1, 3)], **near)
    case("touching", [(1, 1), (1, 2)], **near)
    for n in (4, 5, 8):
        case(f"ring{n}", ring[:n], growaround=True)
    case("diags4", [ring[i] for i in (0, 2, 5, 7)], growaround=True)
    case("diags5", [ring[i] for i in (0, 2, 5, 7, 6)], growaround=True)
    case("edge5", [(0, 1), (0, 3), (1, 1), (1, 2), (1, 3)], growaround=True)
    edge = [(0, 1), (0, 2), (1, 0), (1, 2), (2, 0)]
    case("three", edge, **near, growaround=True)
    case("cascade", [(1, 1), (1, 2), (1, 3), (2, 1), (3, 2), (3, 3)],
         growaround=True)
    case("near-before", mid, **near, growtime=60, growfreq=60)
    case("around-before", ring[:5], growaround=True, growfreq=60)
    case("joint", [(0, 0), (0, 1), (1, 2), (2, 2)], **grow)
    case("row-feedback", [(0, 0), (0, 1), (1, 2)], **grow)
    case("col-feedback", [(0, 0), (1, 0), (2, 1)], **grow)
    case("split-pol", [(1, 1, 0), (1, 2, 1)], (5, 5, 3), **grow, extendpols=True)
    case("same-pol", [(1, 1, 0), (1, 2, 0)], (5, 5, 3), **grow, extendpols=True)
    case("pol-union", [(1, 1, 0), (1, 1, 2)], (5, 5, 3), extendpols=True)
    for v in (-1, 0, 0.01, 39.99, 40, 40.01, 100, 101, float("nan")):
        case(f"time-{v}", [(0, 0), (1, 0)], growtime=v)
        case(f"freq-{v}", [(0, 0), (0, 1)], growfreq=v)
    for n, m in [(1, 3), (3, 7), (5, 6)]:
        for q in [100.0 * n / m, float(np.nextafter(100.0 * n / m, np.inf))]:
            case(f"t-{n}/{m}@{q}", [(i, 0) for i in range(n)], (m, 1, 1), growtime=q)
            case(f"f-{n}/{m}@{q}", [(0, i) for i in range(n)], (1, m, 1), growfreq=q)
    for key, vals in {
        "skip": {3: [0, -1, 0, 0, 0]}, "all-skip": {3: [-1] * 5},
        "chunks": {3: [1, 0, 1, 0, 1]}, "autos": {0: [1] * 5},
        "reverse": {0: [0, 0, 1, 0, 0], 1: [1, 1, 0, 1, 1]},
        "shared": {1: [1, 2, 1, 2, 1]}, "gap": {2: [0, 1, 1000, 10000, 100000]},
        "permute": {2: [2, 3, 5, 0, 1]}, "ties": {2: [1] * 5},
    }.items():
        case(key, mid, rows=vals, **near)
    case("sparse", mid, rows={1: [1, 2, 1, 2, 1]}, growtime=30)
    for label, arg in [("omitted", "omit"), ("none", None), ("empty", {}),
                       ("extra", {"unknown": 7}), ("partial", {"extendpols": False})]:
        case(label, dot, (5, 5, 2), opts=arg)
    case("default-ring", edge, opts="omit")
    for axis in (0, 1):
        for n in (79, 80):
            v = [(i, 0) if axis == 0 else (0, i) for i in range(n)]
            case(f"default-{axis}-{n}", v, (100, 1, 1) if axis == 0 else (1, 100, 1),
                 opts=dict(flagneartime=False, flagnearfreq=False))
    case("coerce", mid, growfreq="20", flagneartime="False")
    case("none-rate", mid, growfreq=None)
    for tp in (np.uint8, np.bool_, np.int32):
        case(tp.__name__, mid, dtype=tp, stride=2, **near)
        case("ro-" + tp.__name__, mid, dtype=tp, readonly=True, **near)
    case("nonbinary", mid, value=2, growtime=40)
    case("nonbinary-near", mid, value=2, **near)
    case("nonbinary-pol", dot, (5, 5, 2), value=2, extendpols=True)
    case("nonbinary-around", [(1, 1)], value=5, growaround=True)
    case("negative", mid, rows={3: [-2] * 5}, **near)
    case("all-skip-zero", shape=(1, 0, 1), rows={3: [-1]})
    case("float-time", mid, rows={2: [0.4, 0.7, 0.2, 0.1, 0.3]}, **near)
    case("short-meta", mid, rows={0: [0, 0]}, **near)
    case("short-chunk", mid, rows={3: [0, 0]}, **near)
    for shp in [(0, 5, 1), (1, 0, 1), (1, 1, 0), (5, 5), (5, 5, 1, 1)]:
        case(str(shp), shape=shp, **near)
    report("api-chunk", fe.casa_chunks)
    report("api-flags", fe.extend_flags)
    report("api-ms", fe.extend_ms)
    report("ms-positional", lambda: fe.extend_ms(None, [0], None))
    report("ms-options", lambda: fe.extend_ms(
        None, [0], scans=None, settings={}, stage="e0", flag_backup="e0_before_extend",
        chunk_rows=50, batch_rows=5))
    report("ms-ntime", lambda: fe.extend_ms(None, [0], ntime=60))

    def chunks(label, times, seconds=None, base=0.0, **ids):
        def run():
            t = np.array(times, float) + base
            args = [np.array(ids.get(k, np.zeros(len(t), int))) for k in "oafd"]
            kw = {} if seconds is None else dict(ntime=seconds)
            out = fe.casa_chunks(*args, t, **kw)
            return str(out.dtype) + " " + str(out.tolist())
        report("chunk-" + label, run)

    chunks("empty", [])
    chunks("small", [0, 0.0001, 0.0049, 0.0051, 0.0099, 0.0101, 0.0151, 0.0201], 0.01)
    chunks("small61", [0, 0.0001, 0.0049, 0.0051, 0.0099, 0.0101, 0.0151, 0.0201],
           0.01, 61)
    chunks("exact", [0, 59.98, 59.99, 59.995, 60, 119.98, 119.99, 120])
    chunks("nan", [1], float("nan"))
    chunks("default", [60, 59.985, 59.995, 0, 60, 119.98, 119.985, 119.99])
    chunks("epoch", [60, 59.985, 59.995, 0, 60, 119.98, 119.985, 119.99], 60, 5e9)
    chunks("rebase", [0, 95, 121, 130, 154.98, 154.995, 155, 180, 210])
    chunks("boundary", [8, 60, 67.98, 67.99, 68, 120, 127.98, 128])
    chunks("large", [8, 60, 67.98, 67.99, 68, 120, 127.98, 128], 60, 5e9)
    chunks("mixed", [7, 0, 6, 2, 1, 5, 0, 4], 1.0e30,
           o=[1, 0, 0, 0, 0, 0, 0, 0], a=[0, 1, 0, 0, 0, 0, 0, 0],
           f=[0, 0, 1, 0, 0, 0, 0, 0], d=[0, 0, 0, 1, 0, 0, 0, 1])
    for col in "oafd":
        chunks(col, [41, 90, 101, 0, 50, 61, 7, 63, 70],
               **{col: [1, 1, 1, 0, 0, 0, 2, 2, 2]})
    for s in (0.0, -1.0, 0.007, 0.01, 1.0, 60.0, 1e30, "scan"):
        chunks(str(s), [0, 0.003, 0.005, 0.01, 0.99, 1, 1.98, 60, 61], s)

    def raw(order, starts, channels=3, size=15):
        x = np.zeros(size, np.uint8)
        x[7] = 1
        result = core.extension().flag_extend(
            x, channels, 1, np.array(order, np.uint64), np.array(starts, np.uint64),
            0.0, 0.0, False, True, False, False,
        )
        return result, np.flatnonzero(x).tolist()

    for args in [([0, 1, 2, 3, 4], [0, 2, 5]), ([4, 2, 0], [0, 3]),
                 ([2, 4, 0], [0, 3]), ([4, 1, 0], [0, 3]),
                 ([], [0]), ([], []), ([2], [0]), ([2], [0, 0, 1]),
                 ([1, 2, 3], [0, 2, 1, 3]), ([2, 2], [0, 2]), ([2, 2], [0, 1, 2]),
                 ([5], [0, 1]), ([2], [0, 1], 0), ([2], [0, 1], 3, 14)]:
        report("native " + str(args), lambda args=args: raw(*args))


if __name__ == "__main__":
    try:
        main()
    except BaseException as exc:
        print(error(exc))
        sys.exit(1)
