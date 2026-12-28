# SPDX-License-Identifier: MIT
"""Observe public gain-reference outputs of the installed wheel. Angles in degrees."""

import numpy as np
from snel import _core


def trial(label, missing, refs=(0,), strict=False, hands=1, channels=1,
          xyz=(0, 10, 20, 30, 40), cells=(), replace=(), detail=False):
    nt, na = len(missing), len(xyz)
    t, a, h, c = np.indices((nt, na, hands, channels))
    angle = 10 + 20 * a + (7 + a * 3) * t + 11 * h + 13 * c
    g = (2 + a + h + c + t) * np.exp(1j * np.deg2rad(angle))
    flags = np.zeros(g.shape, np.uint8)
    for i, ants in enumerate(missing):
        for ant in ants:
            flags[i, int(ant)] = 1
    for cell in cells:
        flags[cell] = 1
    for cell, value in replace:
        g[cell] = value
    pos = np.array(xyz, np.float64)
    if pos.ndim == 1:
        pos = np.column_stack([pos, np.zeros((na, 2))])
    used = np.full(nt, -9, np.int32)
    try:
        alt = _core.cal_gain_apply_refant(
            nt, na, hands, channels, g.view(np.float64), flags, pos, refs, strict, used
        )
    except ValueError as e:
        print(label, "error", str(e))
        return
    print(label, used.tolist(), int(alt), "bad", flags.sum(axis=(1, 2, 3)).tolist())
    if detail:
        for i in range(nt):
            print(" ", i, " ".join(
                ",".join(("*" if f else "") + f"{abs(z):g}@{np.angle(z, deg=True):.0f}"
                         for f, z in zip(fa.flat, ga.flat))
                for fa, ga in zip(flags[i], g[i])
            ))


def extras():
    trial("previous_only", ["0", "1", "", ""], (0,), detail=True)
    trial("all_weak", ["", ""], replace=[((0, slice(None)), 0)], detail=True)
    trial("before", ["", "0", "01", "012", "0"], (0, 3, 1), xyz=(0, 5, 7, -6, 11))
    trial("after", ["", "0", "01", "013", "0"], (0, 3, 1), xyz=(0, 5, 7, -6, 11))
    trial("nonzero", ["14", "14", "14"], (4, 1), xyz=(0, 5, 7, -6, 11))
    trial("alt_then_gap", ["0", "01234"], (0,))
    trial("anchorList", ["", "014"], (0, 4, 1), xyz=(0, 100, 101, 3, 500))
    trial("anchorList2", ["", "014"], (0, 1, 4), xyz=(0, 100, 101, 3, 500))
    trial("anchorList3", ["", "014"], (0, 4, 1), xyz=(0, 100, 101, 495, 500))
    trial("anchorList4", ["", "014"], (0, 1, 4), xyz=(0, 100, 101, 495, 500))
    trial("gapcarry", ["", "0", "01234", "0", ""], detail=True)
    trial("gapstart", ["0", "01234", "", ""], detail=True)
    trial("invalidated", ["", "0", "0", "0", ""], (0, 4),
          cells=[(1, 4, 0, 0), (1, 4, 1, 1)], hands=2, channels=2, detail=True)
    trial("greedy", ["", "0", "0", "", ""], (0, 4, 1),
          cells=[(0, 4, 0, 0), (1, 4, 0, 1)], hands=2, channels=2, detail=True)
    trial("strictpartial", ["", "", ""], strict=True, hands=2, channels=2,
          cells=[(1, 0, 0, slice(None))], detail=True)
    trial("flexpartial", ["", "", ""], hands=2, channels=2,
          cells=[(1, 0, 0, slice(None))], detail=True)
    trial("anchorSingle", ["0", "01", "012", ""], xyz=(0, 10, -11, -12, 19))
    trial("rank", ["", "02", "0", "0", "04", "0", "0"], (0, 2, 4))
    trial("rank2", ["", "0", "04", "0", "0", "0"], (0, 4, 3))
    trial("rank3", ["", "04", "0", "0", "0"], (0, 4))
    trial("rank4", ["", "04", "0", "0", "0"], (0,))
    trial("rank5", ["", "0", "1", "1", "1"], (0, 4, 2))
    trial("last", ["", "0", "1", "", ""], (0, 4), detail=True)
    trial("anchor", ["", "04", "04", ""], (0, 4), xyz=(0, 2, 3, 15, 17))
    trial("anchor2", ["", "0", "01", ""], (0,), xyz=(0, 5, -6, 7, 11))
    trial("anchor3", ["", "0", "01", ""], (0,), xyz=(0, 5, 7, -6, 11))
    trial("last2", ["", "0", "0", "0", ""], (0, 2), detail=True)
    trial("sticky", ["", "01", "0", "0", "0", "0"], (0,))
    trial("firstother", ["0", "1", "", ""], (0, 1, 4), detail=True)
    trial("sticky2", ["", "0", "01", "0", "0", "0"], (0, 1))
    trial("switch3", ["", "0", "01", "0", "0", "0"], (0, 1, 2))
    trial("zeroprev", ["", "0", "0"], replace=[((0, 1), 0)], detail=True)
    trial("zeroalt", ["", "0", "0"], replace=[((1, 1), 0)], detail=True)
    trial("zeronext", ["", "0", "0", "0"], replace=[((2, 1), 0)], detail=True)
    trial("nohand", [""], hands=2, channels=2, cells=[(0, 0, 1)])
    trial("cross", [""], hands=2, channels=2, cells=[(0, 0, 1, 0), (0, 0, 0, 1)])
    trial("st_prev", ["", "0", ""], strict=True, hands=2, channels=2)
    trial("badstrict", [""], (0, 9), strict=True)
    trial("fromgap", ["01234", "0", "0", ""], detail=True)
    trial("listorder", ["0"], (0, 4, 2))
    trial("3d2", ["0"], xyz=((0, 0, 0), (3, 3, 0), (0, 4, 0), (0, 0, 6), (0, 4, 2)))
    trial("3d3", ["0"], xyz=((0, 0, 0), (3, 3, 0), (0, 5, 0), (0, 0, 6), (0, 4, 4)))
    trial("swapped", ["", "012", "01", "01", "1"], (1, 0, 2))
    trial("reordered", ["", "013", "01", "01", "1"], (1, 3, 0))
    for refs in [(0,), (0, 1), (0, 2), (0, 3), (0, 4), (0, 4, 3), (0, 3, 4)]:
        gone = "".join(map(str, refs))
        trial("list" + gone, ["", gone, gone], refs)
    for refs in [(0, 4), (0, 2, 4), (0,), (4, 0), (4, 3, 0)]:
        trial("priority" + str(refs), ["", "02", "0", "0", "", ""], refs, xyz=(0, 1, 3, 6, 8))
    trial("shape", ["", "0", "01", "012"], xyz=(0, 10, 11, -12, 19))
    trial("near", ["", "0", "01", "012"], xyz=(0, 10, -11, -12, 19))
    trial("3d", ["0"], xyz=((1, 1, 1), (1, 1, 5), (1, 4, 1), (3, 1, 1), (1, 1, 8)))
    trial("coincident", ["0"], xyz=(0, 0, 0, 0, 0))
    trial("almost", ["0"], xyz=(0, 1 + 2.0**-30, 1))
    # Squared distances are 1+2^-52 and 1, their rounded square roots tie.
    trial("root_tie", ["0"], xyz=((0, 0, 0), (1, 2.0**-26, 0), (1, 0, 0)))
    trial("root_next", ["0"], xyz=((0, 0, 0), (1, 2.0**-25, 0), (1, 0, 0)))
    # Each small term rounds away alone but the two together exceed half an ulp.
    eps = 1.25 * 2.0**-27
    for axis in range(3):
        pos = np.full((3, 3), eps)
        pos[0] = 0
        pos[1, axis] = 1
        pos[2] = (1, 0, 0)
        trial("sum" + str(axis), ["0"], xyz=pos)
    trial("nonzero_tie", ["2"], (2,), xyz=(1, -1, 0, 1, 1))
    trial("third_hand", [""], hands=3, channels=2, cells=[(0, 0, 2)])
    trial("no_hands", [""], hands=0)
    trial("no_channels", [""], channels=0)
    trial("no_times", [])
    trial("no_antennas", [""], xyz=())
    trial("both_invalid", [""], (), channels=0)
    trial("singleton", ["", "0", ""], xyz=(0,), detail=True)
    trial("bridge", ["", "0", "01234", "1", "1", ""], detail=True)
    trial("never", ["01234", "01234"])
    trial("lost", ["", "0", "01", "0", "0", ""], detail=True)
    for nc in [2, 3, 4, 5, 8, 16, 32]:
        for good in (0, 1, nc):
            trial(f"good{good}/{nc}", [""], hands=2, channels=nc,
                  cells=[(0, 0, 0, slice(good, None))])
    trial("disjoint", ["", ""], channels=4, cells=[(0, 0, 0, slice(2)), (1, 0, 0, slice(2, 4))], detail=True)
    trial("one_overlap", ["", ""], channels=4, cells=[(0, 0, 0, 0), (1, 0, 0, 1)], detail=True)
    trial("phasegap", ["", "0", "0", "0"], channels=3, cells=[(2, 1, 0, 0)], detail=True)
    trial("carry", ["", "0", "0", "0"], channels=3, cells=[(0, 1, 0, 0)], detail=True)
    trial("allpartial", [""], hands=2, cells=[(0, slice(None), 0, 0)], detail=True)


def main():
    extras()
    trial("full", ["", "", ""], detail=True)
    trial("segmented", ["", "", "0", "", "", ""], channels=2, hands=2, detail=True,
          replace=[((1, 1, 1, 0), 1j), ((1, 1, 0, 1), -1j), ((2, 1, 0, 0), 1j)])
    trial("switch", ["", "", "0", "", "", ""], detail=True)
    trial("start", ["0", "", "", ""], detail=True)
    trial("ordered", ["", "0", "0", "", ""], (0, 3, 2), detail=True)
    trial("exhaust", ["", "03", "", ""], (0, 3))
    trial("strict", ["", "0", "", ""], (0, 3), True, detail=True)
    trial("strict_start", ["0", "0", ""], (0, 3), True, detail=True)
    trial("gap", ["", "01234", "", ""], detail=True)
    trial("firstgap", ["01234", "", ""], detail=True)
    trial("separate", ["234", "01", "01", "", ""], detail=True)
    trial("overlap", ["234", "0", "0", ""], (0, 3), detail=True)
    trial("far", ["", "0", "01", "012", ""], xyz=(0, 10, -11, 12, 19))
    trial("tie", ["", "0", "0"], xyz=(0, -2, 2, 4, 5))
    trial("origin", ["0"], xyz=(0, 5, 3, 2, 8))
    trial("badref", [""], (5,))
    trial("badextra", [""], (0, 5))
    trial("empty", ["", ""], (), detail=True)
    trial("dups", ["0", ""], (0, 0, 4))
    for st in (False, True):
        for t in (0, 1):
            for h, c in [(2, 1), (1, 3), (2, 3)]:
                trial(f"partial{int(st)}-{t}-{h}x{c}", ["", "", ""], strict=st,
                      hands=h, channels=c, cells=[(t, 0, 0, 0)], detail=(h == 1 and t == 1 and not st))
    for st in (False, True):
        trial("zero" + str(st), ["", "", ""], strict=st,
              replace=[((1, 0), 0)], detail=True)


if __name__ == "__main__":
    main()
