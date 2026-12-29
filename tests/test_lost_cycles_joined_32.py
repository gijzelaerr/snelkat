# SPDX-License-Identifier: MIT
"""Issues #32, #157: joined runs in which `-repeat-lost-cycles` (#678) takes
major cycles back, for Stokes I and IQUV.

The tests compare `-reorder` with `-no-reorder`. To compare two builds of
snelclean on the same cases (FITS files and masks byte for byte, and the kept
and rejected cycles of the report):

    python tests/test_lost_cycles_joined_32.py OLD_SNELCLEAN NEW_SNELCLEAN DIR

DIR must not exist. The simulation is `write_case`; the exact command of each
run is printed. It takes under a minute."""

import importlib.util
import json
import shlex
import sys
from pathlib import Path

import numpy as np
import pytest
from snel import core_ms_write

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("g8", HERE / "test_g8_snelclean.py")
g8 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(g8)

CELL = 20  # arcsec
# Offset (pixels) from the centre of the 128-pixel image and I, Q, U, V in Jy.
# Far out, the PSF differs from the centre's, which the minor loop subtracts:
# a deep cycle then cleans its own error and is taken back.
SOURCES = [
    ((-44.8, 38.4), (1.0, 0.2, -0.1, 0.05)),
    ((38.4, -48.64), (0.6, -0.1, 0.15, 0.0)),
    ((12.8, 51.2), (0.4, 0.05, 0.05, -0.02)),
]
COMMON = (
    f"-size 128 128 -scale {CELL}asec -weight briggs 0 -niter 4000 -mgain 0.95 "
    "-abs-threshold 0.005 -nmiter 100 -channels-out 2 -join-channels "
    "-no-update-model-required -j 2 -repeat-lost-cycles"
)
# -save-masks takes one polarisation and an automatic mask.
POLS = {"I": "-pol I", "IQUV": "-pol I,Q,U,V -join-polarizations"}
MASKS = {"no mask": "", "automatic mask": "-abs-auto-mask 0.1"}
CASES = [(p, m) for p in POLS for m in MASKS]


def write_case(ms):
    """`g8.tiny_ms` (8 antennas, 10 % flagged) with the visibilities of
    `SOURCES`, w-term included, no noise."""
    g8.tiny_ms(ms)
    with core_ms_write.open_table(ms / "SPECTRAL_WINDOW") as t:
        freq = t.getcol("CHAN_FREQ")[0]
    with core_ms_write.open_table(ms, readonly=False) as t:
        u, v, w = t.getcol("UVW").T
        data = np.zeros_like(t.getcol("DATA"))
        for offset, (i, q, su, sv) in SOURCES:
            x, y = np.deg2rad(np.array(offset) * CELL / 3600)
            path = u * x - v * y - w * (np.sqrt(1 - x * x - y * y) - 1)
            wave = np.exp(-2j * np.pi * path[:, None] * freq / 299792458)
            brightness = np.array([i + q, su + 1j * sv, su - 1j * sv, i - q])
            data += (wave[..., None] * brightness).astype(data.dtype)
        t.putcol("DATA", data)
    return ms


def argv(snelclean, out, ms, pols, mask, extra=""):
    save = "-save-masks" if pols == "I" and MASKS[mask] else ""
    words = [COMMON, POLS[pols], MASKS[mask], save, extra]
    options = [w for x in words for w in x.split()]
    return [str(snelclean), "-name", str(out / "g"), *options, str(ms)]


def result(command, out):
    """The bytes of every FITS file, and the joined clean's report."""
    out.mkdir(parents=True)
    done = g8.run(command)
    assert done.returncode == 0, done.stdout + done.stderr
    files = {p.name: p.read_bytes() for p in sorted(out.glob("*.fits"))}
    report = json.loads((out / "g-report.json").read_text(encoding="utf-8"))
    return files, (report.get("runs") or [report["run"]])[0]


def cycles(run):
    """What the two loops must agree on, without times and work counts."""
    keys = ("components", "lost_share")
    pick = [[c[k] for k in keys] for c in run["cycles"]]
    back = [[c[k] for k in keys] for c in run["rejected"]["cycles"]]
    return pick, back, run["stop"], run["q_final_over_q0"]


@pytest.fixture(scope="module")
def case_ms(tmp_path_factory):
    return write_case(tmp_path_factory.mktemp("lost") / "case.ms")


@pytest.mark.parametrize("pols, mask", CASES)
def test_cycles_taken_back_leave_the_same_files_with_reorder(
    tmp_path, case_ms, pols, mask
):
    memory, a = result(
        argv(g8.script(), tmp_path / "a", case_ms, pols, mask, "-no-reorder"),
        tmp_path / "a",
    )
    disk, b = result(
        argv(g8.script(), tmp_path / "b", case_ms, pols, mask, "-reorder"),
        tmp_path / "b",
    )
    assert a["rejected"]["major_cycles"] >= 1, "no cycle was taken back"
    assert a["major_cycles"] >= 2 and a["stop"] == "Threshold"
    assert cycles(a) == cycles(b)
    assert memory.keys() == disk.keys() and memory == disk
    assert len(memory) >= 10 * len(pols)
    assert not [p for p in (tmp_path / "b").iterdir() if p.suffix in (".tmp", ".spill")]


def compare(old, new, root):
    root = Path(root)
    root.mkdir(parents=True)
    ms, bad = write_case(root / "case.ms"), 0
    for pols, mask in CASES:
        for extra in ("-no-reorder", "-reorder"):
            got = []
            for tag, binary in (("old", old), ("new", new)):
                name = f"{pols}{mask}{extra}".replace(" ", "-")
                command = argv(binary, root / tag / name, ms, pols, mask, extra)
                print("$", shlex.join(command))
                got.append(result(command, root / tag / name))
            (f, r), (g, s) = got
            taken = r["rejected"]["major_cycles"]
            same = f.keys() == g.keys() and f == g and cycles(r) == cycles(s)
            bad += not same or not taken
            print(
                f"{pols}, {mask}, {extra}: {taken} taken back, "
                f"{r['major_cycles']} kept, {len(f)} FITS files",
                "same" if same else "DIFFERENT",
            )
    return bad


if __name__ == "__main__":
    sys.exit(compare(*sys.argv[1:]) != 0)
