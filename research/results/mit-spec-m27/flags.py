# SPDX-License-Identifier: MIT
"""M27 in-memory public API probes, no pipeline runs or MS writes."""

import hashlib
import sys
from importlib.metadata import version


def attempt(fn, *args):
    try:
        print(fn(*args))
    except Exception as exc:
        print(type(exc).__name__, str(exc))


def digest(*arrays):
    return hashlib.sha256(b"".join(a.tobytes("C") for a in arrays)).hexdigest()


def cases():
    print("versions", version("snelkat"), np.__version__)
    print("L_BAND_HZ", mk.L_BAND_HZ, "short_m", mk.KNOWN_RFI_L_SHORT_M,
          type(mk.KNOWN_RFI_L_SHORT_M).__name__)
    print("MEERKAT_REFERENCE", mk.MEERKAT_REFERENCE)
    print("band slack", mk.BAND_SLACK_HZ, "band at 855.5 MHz", mk.band([855.5e6]))
    call = mk.known_rfi_l
    print("KNOWN_RFI_L present", hasattr(mk, "KNOWN_RFI_L"))
    for name in ("MeerKAT", " mkAt ", "meerKat", "MK", "KAT-7", "VLA", "MeerKAT+",
                 "MeerKAT Engineering", "meer-kat", b"MeerKAT", None, ""):
        print(repr(name), end=" ")
        attempt(call, name, [900e6], [0])
    attempt(call, "VLA", [], [])
    for f, w in [
        ([855.5, 1712.5], 1), ([855.499999], -1), ([1712.500001], 1),
        ([856, 1712], [-2, 2]), ([856, 1000], [1, -400]), ([855, 1713], 0),
        ([1000], 1), ([900, 1000], 1), ([899, 901], 10), ([916, 924], 10),
        ([1419.799999, 1419.8, 1421.3, 1421.300001], 1),
        ([1419, 1419.79], 10), ([1422, 1423], 15),
        ([1419, 1422], 0), ([1425, 1416, 1417, 1422], 1),
        ([1419, 1419, 1422, 1422], 1), ([1418, 1421, 1418, 1421], 1),
        ([1419, 1422, 1419, 1419, 1422, 1419], 0),
        ([1584, 1611], 1), ([1598, 1602], 1), ([1598, 1612], 1),
        ([1598, 1600, 1612], 1), ([900, 930], [1]),
        ([900], [1, 2]), ([900, 930], []), ([], []), (900, 1), ([[900, 930]], 1),
        ([np.inf], 1), ([1000, np.nan], 1), ([np.nan], 1), ([900, 1690, np.nan], 1),
        ([850, 1000], np.nan),
    ]:
        print(f, w, end=" ")
        try:
            a, s = call(telescope="MKAT", freq=np.asarray(f) * 1e6, width=np.asarray(w) * 1e6)
            print("".join("-sAX"[2 * int(x) + int(y)] for x, y in zip(a, s)))
        except Exception as exc:
            print(type(exc).__name__, str(exc))
    for n in (1024, 4096, 32768):
        df = 856e6 / n
        for offset in (0, 0.5):
            f = 856e6 + (np.arange(n) + offset) * df
            w = np.full(n, df)
            before = digest(f, w)
            out = call("MeerKAT", f, w)
            a, s = out
            if (n, offset) == (1024, 0.5):
                print(type(out).__name__, type(a).__name__, a.shape, s.shape, a.dtype, s.dtype,
                      "share memory", np.shares_memory(a, s))
                print("around 1600 MHz", np.flatnonzero(s & (abs(f - 1600e6) < 1e6)))
            reverse = call("MKAT", f[::-1], -w)
            print(n, offset, a.sum(), s.sum(), (a & s).sum(), digest(a, s),
                  before == digest(f, w), all(x.tobytes() == y[::-1].tobytes()
                                             for x, y in zip(out, reverse)))


def grid_check():
    # Test the proposed interpretation against the API on sparse, unsorted windows.
    import re

    rng = np.random.default_rng(30427)
    mismatches = 0
    for _ in range(200):
        f = rng.choice(856000000, size=int(rng.integers(1, 65)), replace=False) + 856000000
        pair = mk.known_rfi_l("MKAT", f, 0)
        for observed, windows in zip(pair, (mk.KNOWN_RFI_L_ALL, mk.KNOWN_RFI_L_SHORT)):
            expected = set()
            for spec in windows:
                vals = [float(x) * 1e6 for x in re.findall(r"[\d.]+", spec)]
                lo, hi = vals[0], vals[-1]
                hit = set(f[(lo <= f) & (f <= hi)])
                if not hit and f.min() < lo and f.max() > hi:
                    hit = {max(f[f < lo]), min(f[f > hi])}
                expected.update(hit)
            if set(f[observed]) != expected:
                mismatches += 1
    print("seed 30427, 400 masks, different", mismatches)


class Session:
    def __init__(self):
        uvw = np.array([[100, 0, 0], [0, 0, 600], [0, 0, 610], [600, 0, 0],
                        [599.999, 0, 0], [600.001, 0, 0], [400, 400, 400],
                        [0, 0, 0], [0, 0, 0], [np.nan, 0, 0], [90, 0, 0], [500, 0, 0]], float)
        a1 = np.zeros(len(uvw), int)
        a2 = np.ones(len(uvw), int)
        a2[7] = 0
        flag = np.zeros((len(uvw), 4, 2), bool)
        flag[1, 0, 0] = flag[1, 3, 0] = True
        self.cols = dict(FLAG=flag, UVW=uvw, ANTENNA1=a1, ANTENNA2=a2)

    def read(self, name, start, n):
        return self.cols[name][start:start + n].copy()

    def write_flags(self, start, flag):
        self.cols["FLAG"][start:start + len(flag)] = flag


def stage():
    from snel import core_config as config, core_pipeline as cp

    params, errors = config.resolve({"schema": "snel-config", "version": 1,
                                     "flag": {"strategy": "s.yaml"}})
    print("resolve", errors, params["flag"]["known_rfi"])
    hashes = {}
    for mode in ("none", "meerkat_l", None):
        if mode is None:
            del params["flag"]["known_rfi"]
        else:
            params["flag"]["known_rfi"] = mode
        hashes[mode] = {key: config.stage_hash(params, key) for key in config.STAGES}
        print(mode, hashes[mode]["flag"])
    print("stages", config.STAGES, "absent == none", hashes[None] == hashes["none"])
    print("changed", [k for k in config.STAGES if hashes["none"][k] != hashes["meerkat_l"][k]])
    print("off", cp.known_rfi_masks(ms=None, preset="none"))
    masks = np.array([1, 0, 1, 0], bool), np.array([0, 1, 1, 0], bool), 600.0
    apply = cp.known_rfi_pass
    w = Session()
    rows = np.arange(1, 11)
    print(apply(w=w, rows=rows, masks=masks, chunk_rows=3))
    flags = w.cols["FLAG"]
    for k in (0, 1):
        print("corr", k, " ".join("".join(map(str, row)) for row in flags[:, :, k].astype(int)))
    print("repeat", apply(w, rows, masks, 3))
    print("empty", apply(w, [], masks, 1))
    print("override", apply(Session(), [1, 4], masks, 1, "test"))
    edge = Session()
    edge.cols["UVW"][:] = [
        [0, 600, 0], [0, 601, 0], [360, 480, 0], [440, 440, 0],
        [-600, 0, 0], [-610, 0, 0], [359.999, 480, 991], [20, 10, 0],
        [0, np.nan, 0], [1, 1, np.nan], [100, 1, 1], [-300, -300, 0],
    ]
    print("edge", apply(edge, np.arange(12), masks, 4))
    print("short", edge.cols["FLAG"][:, 1, 1].astype(int))
    print("zero chunk", apply(Session(), [1, 4], masks, 0))
    for bad in ([2, 1], [1, 1]):
        attempt(apply, Session(), bad, masks, 2)
    attempt(apply, Session(), rows, None, 2)


if __name__ == "__main__":
    try:
        import numpy as np
        from snel import meerkat as mk

        cases()
        grid_check()
        stage()
    except BaseException as exc:
        print(type(exc).__name__, str(exc))
        sys.exit(1)
