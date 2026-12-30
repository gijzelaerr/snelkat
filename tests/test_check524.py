# SPDX-License-Identifier: MIT
"""Amendment 1 of #524, with real saved flag tables and small run records."""

import hashlib
import json
import runpy
from pathlib import Path

import numpy as np
import pytest
from snel.formats import flagversions

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "research/results/asec-524/check524.py"
if not SCRIPT.is_file():
    pytest.skip("research scripts absent", allow_module_level=True)
check = runpy.run_path(str(SCRIPT))
bench = runpy.run_path(str(ROOT / "tools/dev_bench.py"))
ORDER = ("main-1", "branch-1", "branch-2", "main-2", "main-3", "branch-3")


def _run(d, *, flip=None, count=7, written="FLAG", table="F"):
    i = ORDER.index(d.name)
    stamp = f"20261227T21{i:02}00Z"
    name = "snel_calibrate_" + stamp
    ms = d / "dev-cal.ms"
    out = d / "run/calibrate"
    out.mkdir(parents=True)
    (d / "rc").write_text("0\n")
    top = flagversions.root(ms)
    for k, (version, comment) in enumerate(
        [
            ("snel_original", "snelkat: flags before the first write"),
            (name, "snelkat: flags before calibrate"),
        ]
    ):
        flag = np.zeros((4, 8, 2), bool)
        flag[1, 2, 0] = flip == k
        flagversions.save(ms, version, comment, flag, np.zeros(4, bool))
        assert np.array_equal(flagversions.load(ms, version)[0], flag)
    journal = {
        "state": "closed",
        "ms": ms.as_posix(),
        "flag_backup": name,
        "stage": "calibrate",
        "pid": 100 + i,
        "host": f"host-{i}",
        "started": stamp,
        "finished": stamp,
        "initialising": [],
        "written": [written],
        "written_before_put": True,
    }
    (top / "snel-writeback.json").write_text(json.dumps(journal))
    summary = {
        "flag_version": name,
        "models_written": {
            "flag_version": name,
            "polcal": [{"receipt": {"ms": ms.as_posix()}}],
        },
        "tables": [{"path": (out / table).as_posix()}],
        "steps": [
            {
                "name": "Asec",
                "applied": {"ms": ms.as_posix(), "cells_flagged_after": count},
                "seconds": {"total": 1.2 + i},
                "io": {"writes": 12 + i},
            },
            {
                "name": "F",
                "path": (out / "F").as_posix(),
                "append_table": (out / "F.append").as_posix(),
            },
        ],
    }
    (out / "summary.json").write_text(json.dumps(summary))
    (out / "F").write_bytes(b"calibration")
    # The original hash command ran on Linux. Use its path separator on Windows too.
    hashes = {Path(p).as_posix(): h for p, h in check["_files"](top).items()}
    digest = hashlib.sha256(b"fixture").hexdigest()
    record = {
        "rows": 4,
        "columns": {"FLAG": f"bool (8, 2) {digest}", "FLAG_ROW": f"bool () {digest}"},
        "ms": {"table.dat": digest},
        "flagversions": hashes,
        "tables": check["_files"](out),
    }
    stage = {
        "rc": 0,
        "flagversions_sha256": bench["flagversion_hashes"](ms, d.as_posix()),
    }
    receipt = {
        "fixture": "dev-cal",
        "config": (d / "dev-cal.yaml").as_posix(),
        "stages": {"calibrate": stage},
    }
    (d / "hash.json").write_text(json.dumps(record))
    (d / "bench.json").write_text(json.dumps(receipt))
    return d


@pytest.fixture(scope="module")
def runs(tmp_path_factory):
    root = tmp_path_factory.mktemp("runs524")
    return [_run(root / name) for name in ORDER]


def test_original_difference_and_amended_controls(runs, capsys):
    assert check["compare"](runs) == 1
    assert len(capsys.readouterr().out.split("DIFFERENT\n")[1].splitlines()) == 50
    mains = [d for d in runs if d.name.startswith("main")]
    assert check["compare"](mains, amended=True) == 0
    assert check["compare"](runs, amended=True) == 0
    assert check["compare"](runs[:-1], amended=True) == 1


@pytest.mark.parametrize(
    "change,diagnostic",
    [
        ({"flip": 0}, "flags.snel_original/table.f0_TSM1"),
        ({"flip": 1}, "flags.snel_calibrate_<time>/table.f0_TSM1"),
        ({"count": 8}, "tables/summary.json"),
        ({"table": "G"}, "tables/summary.json"),
        ({"written": "DATA"}, "flagversions/snel-writeback.json"),
    ],
)
@pytest.mark.parametrize("arm", ["main-2", "branch-1"])
def test_result_changes_fail_even_between_mains(
    runs, tmp_path, capsys, change, diagnostic, arm
):
    changed = _run(tmp_path / arm, **change)
    dirs = [changed if d.name == arm else d for d in runs]
    assert check["compare"](dirs, amended=True) == 1
    assert diagnostic in capsys.readouterr().out


def test_reordered_versions_and_stale_summary_fail(runs, tmp_path, capsys):
    d = _run(tmp_path / "main-1")
    path = d / "hash.json"
    original = path.read_text()
    record = json.loads(original)
    lines = (
        (d / "dev-cal.ms.flagversions/FLAG_VERSION_LIST").read_bytes().splitlines(True)
    )
    record["flagversions"]["FLAG_VERSION_LIST"] = hashlib.sha256(
        b"".join(reversed(lines))
    ).hexdigest()
    path.write_text(json.dumps(record))
    assert check["compare"]([d, *runs[1:]], amended=True) == 1
    assert "FLAG_VERSION_LIST" in capsys.readouterr().out

    path.write_text(original)
    (d / "run/calibrate/summary.json").write_text("{}")
    assert check["compare"]([d, *runs[1:]], amended=True) == 1
    assert "summary.json disagrees with hash.json" in capsys.readouterr().out
