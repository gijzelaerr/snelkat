# SPDX-License-Identifier: MIT
"""M12. Observe the public array binding on a single window."""

import numpy as np
from snel import _core
from math import sqrt, hypot


def digits(b):
    return "".join(map(str, b.ravel()))


def call(z, bad, refs, strict=False, pos=None):
    nt, na, nh, nc = z.shape
    if pos is None:
        pos = np.arange(na)
    xyz = np.zeros((na, 3))
    xyz[:, :np.asarray(pos).size // na] = np.array(pos).reshape(na, -1)
    used = np.full(nt, -9, np.int32)
    alt = _core.cal_gain_apply_refant(
        nt, na, nh, nc, z.view(float).ravel(), bad.ravel(), xyz.ravel(),
        list(refs), strict, used,
    )
    return ",".join(map(str, used)) + ("+" if alt else ".")


def experiment(label, masks, refs=(0,), strict=False, pos=None, *, show=False,
               na=5, nh=1, nc=1, edit=None):
    t, a, h, c = np.indices((len(masks), na, nh, nc))
    deg = 10 + 7 * a + 11 * t + 3 * t * a + 13 * h + 5 * c + t * (h + 2 * c)
    z = (a + 2) * np.exp(1j * np.deg2rad(deg))
    bad = np.zeros(z.shape, np.uint8)
    for i, ants in enumerate(masks):
        for ant in ants:
            if isinstance(ant, tuple):
                bad[(i, *ant)] = 1
            else:
                bad[i, ant] = 1
    if edit:
        edit(z, bad)
    try:
        trace = call(z, bad, refs, strict, pos)
    except ValueError as exc:
        print(label, "ValueError", exc)
        return
    print(label, trace, "/".join(map(digits, bad)))
    if show:
        print("  phase", "/".join(
            ",".join(f"{x:.0f}" for x in b.ravel()) for b in np.angle(z, deg=True)
        ))


def precision():
    # Test scalar identities on individual observed inputs and outputs.
    # The previous gain in each comparison is the wheel's measured value.
    def quotient(x, y):
        a, b, c, d = x.real, x.imag, y.real, y.imag
        return complex((a*c + b*d)/(c*c + d*d), (b*c - a*d)/(c*c + d*d))

    rng = np.random.default_rng(120275)
    shape = (12, 4, 2, 257)
    z = rng.normal(size=shape) + 1j*rng.normal(size=shape)
    bad = np.zeros(shape, np.uint8)
    bad[4:7, 0] = 1
    z[:, 3] = 1
    original = z.copy()
    print("precision", call(z, bad, [0]))
    for label, length in [
        ("hypot", lambda x: hypot(x.real, x.imag)),
        ("sqrt", lambda x: sqrt(x.real*x.real + x.imag*x.imag)),
        ("absolute", abs),
        ("numpy", lambda x: float(np.hypot(x.real, x.imag))),
    ]:
        matches = []
        for t, ref in enumerate([0]*4 + [1]*4 + [0]*4):
            check = []
            for h, c in np.ndindex(2, 257):
                u = complex(original[t, ref, h, c])
                v = complex(z[t-1, ref, h, c]) if t else 1+0j
                g = complex(original[t, 2, h, c])
                p, q = u / length(u), v / length(v)
                check.append([quotient(g, quotient(p, q)), quotient(g, p*q.conjugate()),
                              g * (p.conjugate()*q)])
            want = z[t, 2].ravel().view(np.uint64).reshape(-1, 1, 2)
            bits = np.array(check).view(np.uint64).reshape(-1, 3, 2)
            matches.append((bits == want).all(axis=-1).sum(axis=0))
        print(label, np.sum(matches, axis=0), "of", 12*2*257)
    for strict in (False, True):
        control = original.copy()
        print("unbroken", strict, call(control, np.zeros_like(bad), [0], strict))
        counters = np.zeros(2, int)
        for t, h, c in np.ndindex(12, 2, 257):
            u = complex(original[t, 0, h, c])
            v = complex(control[t-1, 0, h, c]) if t else 1+0j
            g = complex(original[t, 2, h, c])
            p, q = u/abs(u), v/abs(v)
            test = np.array([quotient(g, quotient(p, q)), quotient(g, p)])
            want = control[t, 2, h, c:c+1].view(np.uint64)
            counters += (test.view(np.uint64).reshape(2, 2) == want).all(axis=1)
        print("continuity", strict, counters)
    for x in [0, 1e-40, 1e-7, np.nextafter(2.**-23, 0.), 2.**-23,
              np.nextafter(2.**-23, 1.), 1e-6, 1, 1e180]:
        z = np.ones((3, 2, 1, 1), complex)
        z[1, 0] = 1j*x
        z[2, 0] = -1
        call(z, np.zeros(z.shape, np.uint8), [0])
        print("small", x, z[1, 1, 0, 0], z[2, 1, 0, 0])


if __name__ == "__main__":
    for name, refs in [("default", []), ("invalid", [5]), ("bad2", [0, 5]),
                       ("duplicate", [2, 2, 3]), ("list", [0, 4, 3])]:
        for s in [False, True]:
            experiment(name + str(int(s)), [[], [0, 2], [], []], refs, s, show=True)
    experiment("initial", [[0], [], [], []], show=True)
    experiment("bridge", [[], [0], [], [], [0], [0, 1], [], []], show=True)
    experiment("strict", [[], [0], [], []], strict=True, show=True)
    experiment("startgap", [range(5), [0], [], []], show=True)
    experiment("gap", [[], [0], range(5), [0, 1], [], []], show=True)
    experiment("disjoint", [[2, 3, 4], [0, 1], [0, 1], [], []], show=True)
    experiment("single", [[0, 1, 2, 3], [0, 1, 2, 3], []], show=True)
    experiment("none", [range(5), range(5)], show=True)
    experiment("pref", [[], [0, 4], [0], [0], [], [], [0]], [0, 4, 3])
    experiment("exhaust", [[], [0, 4], [0], [0], [], []], [0, 4])
    experiment("near", [[], [0], [0, 3], [0, 3, 4]], pos=[50, 12, 42, 54, 61])
    experiment("tie", [[0], [0, 1]], pos=[0, -5, 5, -10, 10])
    experiment("flat", [[2], [0, 2], [0, 1, 2]], [2], pos=[0] * 5)
    for refs in [[0, 4], [0, 1], [0, 4, 1], [0, 1, 4]]:
        experiment("origin" + str(refs), [[0, 1, 4]] * 2, refs)
    experiment("hold", [[0], [0], [0, 1], [0], [0]], [0, 1, 4])
    experiment("retry", [[], [0], [0, 1], [0], [0], [], []])
    experiment("prefer", [[], [0, 4], [0], [0], [0, 3], [0, 3]], [0, 4],
               pos=[0, 1, 2, 8, 10])
    experiment("no_overlap", [[(0, 0, 0)], [(0, 0, 1)], [], []],
               na=2, nh=1, nc=2, show=True)
    experiment("partial", [[], [0, (1, 0, 0)], [0], [], []],
               na=3, nh=1, nc=2, show=True)
    experiment("prevbad", [[(1, 0, 0)], [0], [0], []],
               na=3, nh=1, nc=2, show=True)
    experiment("otherhand", [[(a, 0) for a in range(3)], [], []],
               na=3, nh=2, nc=1, show=True)
    experiment("hand3", [[(0, 2)], [], []], na=3, nh=3, show=True)
    experiment("zero_time", [], na=2)
    experiment("zero_hand", [[]], na=2, nh=0)
    experiment("zero_chan", [[]], na=2, nc=0)
    experiment("sticky", [[0], [0, 1], [0], [0], [0]], [0, 1, 4])
    experiment("rank", [[0, 1], [0], [0], [0], []], [0, 1, 4])
    experiment("new", [[0, 1], [0], [0, 4], [0, 4], []], [0, 1, 4])
    experiment("drop", [[0], [], [1], [], []], show=True)
    experiment("strictgap", [[], [0], [0], [], []], strict=True, show=True)
    experiment("altgap", [[], [0], range(5), [], []], show=True)
    experiment("common", [[0, (1, 0, 1)], [0, (1, 0, 0)], [0], []],
               na=3, nc=2, show=True)
    experiment("missing", [[0, (1, 0, 0)], [0], [0], []],
               na=3, nc=2, show=True)
    experiment("strictfirst", [[0], [], []], strict=True, show=True)
    experiment("before", [[1], [0], [0], []], show=True)
    experiment("secondary", [[0, 4, 3], [0], [0], [0, 2]], [0, 4, 3])
    experiment("revive", [[0, 4], [0], [0], [0, 3]], [0, 4, 1])
    experiment("joint", [[(0, 0)], [(0, 1)], []], nh=2, nc=2)
    experiment("gapfirst", [range(5), [], [0]], show=True)
    experiment("multi", [[0], [0, (1, 0, 0)], [0], [], []], na=3, nc=2, show=True)
    experiment("back", [[], [0], [], [(0, 0, 0)], [], []], na=3, nc=2, show=True)
    experiment("blank", [[], [0], [], [], []], na=3, show=True,
               edit=lambda z, b: z.__setitem__((1, 1), 0))
    experiment("strictsecondary", [[], [0], [], []], [0, 4], strict=True)
    experiment("tie2", [[3]], [3], pos=[100, 2, 0, 1, 100])
    experiment("geometry", [[0]], pos=[[0, 0, 0], [0, 0, 5], [0, 4, 0],
                                       [2.5, 2.5, 0], [3, 3, 3]])
    experiment("nomove", [[0], [0, 1], [0, 1, 2]], pos=[0, 2, -3, 4, -5])
    experiment("far", [[0], [0, 4], [0, 3, 4]], [0, 4], pos=[0, 2, 5, 50, 51])
    experiment("last", [[0], [0, 4], [0, 4, 1]], [0, 4], pos=[0, 2, 6, 100, 101])
    experiment("switch", [[], [0], [0, 4], [0, 4, 1]], [0, 4], pos=[0, 2, 6, 100, 101])
    experiment("firstchoice", [[0], [], [1], [], []], [0, 1, 2])
    experiment("norelay", [[1], [0, 2, 3, 4], [0], [], []], show=True)
    experiment("nantenna", [[]], na=1, nh=2)
    experiment("priority", [[], [0], [], [], []], [0, 4, 1], show=True)
    experiment("strictdegen", [[], [(0, 1)], [], []], na=2, nh=2, nc=2, strict=True)
    experiment("two_now", [[(1, 0), (2, 1)], [0], [0], [], []], na=3, nh=2)
    experiment("first_order", [[0], [0, 4]], [0, 4, 1])
    experiment("one_index", [[0], [0, 1], [0], [0], [0]], [0, 4, 1])
    experiment("retain", [[0, 4, 1], [0], [0], [0, 2]], [0, 4, 1])
    experiment("current", [[], [0], [], [1, 2, 3], []], show=True)
    precision()
    experiment("xyz", [[0]], pos=[[0, 0, 0], [0, 0, 6], [0, 4, 0],
                                  [3, 0, 2], [2, 2, 2]])
    for strict in [False, True]:
        for tag, mask in [("one", [(0, 0, 0)]), ("hand", [(0, 1)]),
                          ("channel", [(0, 0, 1), (0, 1, 1)]),
                          ("diag", [(0, 0, 0), (0, 1, 1)]),
                          ("shared", [(a, 1, 0) for a in range(3)])]:
            experiment(tag + str(int(strict)), [[], mask, [], []], [0], strict,
                       show=True, na=3, nh=2, nc=2)
    for val in [0, 1e-40j, complex(np.nan, 1), complex(np.inf, 1)]:
        experiment(str(val), [[], [], []], na=3, show=True,
                   edit=lambda z, b, v=val: z.__setitem__((1, 0), v))
