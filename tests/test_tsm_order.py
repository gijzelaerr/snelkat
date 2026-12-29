# SPDX-License-Identifier: MIT
"""Shared tiles (#747, #748), checked against python-casacore 3.8.1.

See tools/oracles/tsm-order/fixture.py. The writer and reader can agree
while both swap columns, so check the actual tile bytes independently.
"""

import json
import shutil
from pathlib import Path

import numpy as np
import pytest
from snel import applycal, core_ms, core_writeback
from snel import core_ms_write as w

ROOT = Path(__file__).parent / "data" / "tsm-order"
MANIFEST = json.loads((ROOT / "tables/manifest.json").read_text(encoding="utf-8"))
MANAGERS = ["TiledColumnStMan", "TiledShapeStMan"]
CASES = {
    f"tables/{name}": (entry["columns"], entry["dminfo"][0], None)
    for name, entry in MANIFEST["tables"].items()
}
for tag, order in [("same", "PQR"), ("reversed", "RQP"), ("rotated", "QRP")]:
    CASES[f"tables2/dm_{tag}.tab"] = (
        [(name, "float") for name in "PQR"],
        "TiledColumnStMan",
        list(order),
    )


def values(index, kind):
    """Each element encodes its table-description index, row and cell position."""
    row = np.arange(6)[:, None, None]
    pixel = np.arange(6).reshape(3, 2)
    if kind == "bool":
        return (pixel + row + index) % 3 == 0
    base = 10000 * (index + 1) + 100 * row + pixel
    if kind == "complex":
        return (base - 1j * base).astype(np.complex64)
    return base.astype(
        {"float": np.float32, "double": np.float64, "int": np.int32}[kind]
    )


def tiles(path):
    (file,) = path.glob("table.f*_TSM*")
    return file.read_bytes()


def make_vectors(path, manager, coord, *, multifile=False):
    """A two-axis hypercolumn. The row axis has no coordinate column."""
    names = ["DATA", "POL"] if coord else ["POL"]
    desc = w.maketabdesc(
        [w.makearrcoldesc(n, 0.0, shape=[2], valuetype="float") for n in names]
    )
    w.tabledefinehypercolumn(desc, "Vectors", 2, names[:1], [coord, ""])
    dm = {
        "TYPE": manager,
        "NAME": "Vectors",
        "COLUMNS": names,
        "SPEC": {"DEFAULTTILESHAPE": [2, 2]},
    }
    data = np.arange(400, dtype=np.float32).reshape(200, 2)
    with w.create_table(path, desc, len(data), {"*1": dm}, multifile=multifile) as t:
        t.putcol(names[0], data)
    return data


@pytest.mark.parametrize("manager", MANAGERS)
def test_empty_coordinate_slots_are_data_only(tmp_path, manager):
    path = tmp_path / "ordinary.tab"
    data = make_vectors(path, manager, "")
    assert tiles(path) == data.tobytes()
    with core_ms.open_table(path) as t:
        assert t.getcol("POL").tobytes() == data.tobytes()
        assert t.getcol("POL", 0, 5).tobytes() == data[:5].tobytes()
    assert np.stack(w.read_cells(path, "POL", 0, 5)).tobytes() == data[:5].tobytes()


@pytest.fixture(params=["synthetic", "casacore"])
def coordinates(request, manager, tmp_path):
    path = tmp_path / "coordinates.tab"
    if request.param == "casacore":
        source = ROOT / "coords" / f"{manager}.tab"
        if not source.exists():
            pytest.skip("run tools/oracles/tsm-order/coordinates.py")
        shutil.copytree(source, path)
        return path, "Visibility", "POL, CHAN, ROW"
    # Exercise the real metadata parser even without python-casacore. The
    # local creator allocates tiles for both vectors. Supply only DATA, as
    # on disk when POL is a coordinate. The old reader skipped every other
    # tile and ran off the end only on a longer read.
    data = make_vectors(path, manager, "POL")
    (file,) = path.glob("table.f*_TSM*")
    file.write_bytes(data.tobytes())
    return path, "Vectors", "POL"


@pytest.mark.parametrize("manager", MANAGERS)
@pytest.mark.parametrize("access", ["partial", "whole", "cells", "writer"])
def test_refuse_tiled_coordinates(coordinates, manager, access):
    path, name, columns = coordinates
    before = {f: f.read_bytes() for f in path.iterdir()}
    with pytest.raises(OSError) as error:
        if access == "writer":
            with w.open_table(path, readonly=False):
                pass
        elif access == "cells":
            w.read_cells(path, "DATA", 0, 5)
        else:
            with core_ms.open_table(path) as t:
                t.getcol("DATA", 0, 5 if access == "partial" else None)
    for detail in (str(path), manager, name, f"coordinate columns {columns}"):
        assert detail in str(error.value)
    assert {f: f.read_bytes() for f in path.iterdir()} == before


@pytest.mark.parametrize("manager", MANAGERS)
def test_multifile_coordinate_error_names_original_table(tmp_path, manager):
    path = tmp_path / "packed.tab"
    make_vectors(path, manager, "POL", multifile=True)
    with (
        pytest.raises(OSError, match="coordinate columns POL") as error,
        w.open_table(path, readonly=False),
    ):
        pass
    assert str(path) in str(error.value)
    with pytest.raises(OSError, match="coordinate columns POL") as error:
        w.read_cells(path, "DATA", 0, 5)
    assert str(path) in str(error.value)


@pytest.mark.parametrize("case", CASES)
def test_read_casacore_tiles(case):
    columns, _, _ = CASES[case]
    path = ROOT / case
    with core_ms.open_table(path) as t:
        for i, (name, kind) in enumerate(columns):
            want = values(i, kind)
            got = t.getcol(name)
            assert got.shape == want.shape and got.dtype == want.dtype
            assert got.tobytes() == want.tobytes(), name
            # Unsorted rows use the tile cache. read_cells uses the writer's reader.
            rows = [5, 0, 3]
            cut = t.getcol_rows(name, rows, chans=slice(1, 3))
            assert cut.tobytes() == want[rows, 1:].tobytes(), name
            assert (
                np.stack(w.read_cells(path, name, 0, 6)).tobytes() == want.tobytes()
            ), name


@pytest.mark.parametrize("case", CASES)
def test_create_matches_casacore_tiles(tmp_path, case):
    columns, manager, order = CASES[case]
    desc = [w.makearrcoldesc(n, 0, shape=[3, 2], valuetype=k) for n, k in columns]
    dm = {
        "TYPE": manager,
        "NAME": "G",
        "COLUMNS": order or [n for n, _ in columns],
        "SPEC": {"DEFAULTTILESHAPE": MANIFEST["tile"]},
    }
    path = tmp_path / "new.tab"
    with w.create_table(path, desc, 6, {"*1": dm}) as t:
        for i, (name, kind) in enumerate(columns):
            t.putcol(name, values(i, kind))
    assert tiles(path) == tiles(ROOT / case)


@pytest.mark.parametrize("manager", MANAGERS)
def test_two_equal_columns_large_put(tmp_path, manager):
    # Whole-cell tiles. Each column reaches the 1 MiB put_tiles threshold.
    names = ["DATA", "MODEL_DATA"]
    desc = [w.makearrcoldesc(n, 0j, shape=[256, 4], valuetype="complex") for n in names]
    dm = {
        "TYPE": manager,
        "NAME": "G",
        "COLUMNS": names[::-1],
        "SPEC": {"DEFAULTTILESHAPE": [4, 256, 64]},
    }
    path = tmp_path / "large.tab"
    data = np.full((128, 256, 4), 1 + 2j, np.complex64)
    model = np.full_like(data, 3 - 4j)
    with w.create_table(path, desc, len(data), {"*1": dm}) as t:
        t.putcol("DATA", data)
    with w.open_table(path, readonly=False) as t:
        t.putcol("MODEL_DATA", model)
    assert tiles(path) == (model[:64].tobytes() + data[:64].tobytes()) * 2


@pytest.fixture(params=MANAGERS)
def ms(request, tmp_path):
    """Give the casacore table the metadata and flags WriteBack needs.

    Keep the original manager, its three complex columns and its tile files.
    """
    source = ROOT / "tables" / f"c_same_complex-{request.param}.tab"
    path = tmp_path / "x.ms"
    shutil.copytree(source, path)
    with w.open_table(path, readonly=False) as t:
        t.addcols(
            w.makescacoldesc("DATA_DESC_ID", 0), {"TYPE": "StandardStMan", "NAME": "S"}
        )
        t.addcols(w.makearrcoldesc("FLAG", False, shape=[3, 2]))
        t.addcols(w.makescacoldesc("FLAG_ROW", False))
        t.putcol("DATA_DESC_ID", np.zeros(6, np.int32))
        t.putcol("FLAG", np.zeros((6, 3, 2), bool))
        t.putcol("FLAG_ROW", np.zeros(6, bool))
    for subtable, cells in [
        ("DATA_DESCRIPTION", {"SPECTRAL_WINDOW_ID": 0, "POLARIZATION_ID": 0}),
        ("SPECTRAL_WINDOW", {"NUM_CHAN": 3}),
        ("POLARIZATION", {"CORR_TYPE": [9, 12]}),
    ]:
        with w.default_ms_subtable(subtable, str(path / subtable)) as t:
            t.addrows(1)
            for name, cell in cells.items():
                t.putcell(name, 0, cell)
    assert tiles(path) == tiles(source)
    return path


def test_existing_manager_writes_only_target_pixels(ms):
    # Locate the target pixels by their unique casacore values. Check the
    # entire file, including DATA, untouched rows, the other column and padding.
    want = np.frombuffer(tiles(ms), "<c8").copy()
    with w.open_table(ms, readonly=False) as t:
        t.putcell("CORRECTED_DATA", 0, np.full((3, 2), -8j))
        t.putcol("MODEL_DATA", np.full((2, 3, 2), -9j), 1)
    want[np.isin(want, values(2, "complex")[0])] = -8j
    want[np.isin(want, values(1, "complex")[1:3])] = -9j
    assert tiles(ms) == want.tobytes()


def test_writeback_keeps_data(ms):
    want = np.frombuffer(tiles(ms), "<c8").copy()
    with core_writeback.WriteBack(ms) as session:
        assert not session.ensure_column("CORRECTED_DATA", init="deferred")
        session.write("CORRECTED_DATA", 1, np.full((4, 3, 2), 7 + 3j))
        session.write("MODEL_DATA", 5, np.full((1, 3, 2), 2 + 4j))
    want[np.isin(want, values(2, "complex")[1:5])] = 7 + 3j
    want[np.isin(want, values(1, "complex")[5])] = 2 + 4j
    assert tiles(ms) == want.tobytes()


def test_large_put_across_partial_tiles(tmp_path):
    # Grow the casacore table past the 1 MiB threshold. Its last two
    # channels per row occupy different tiles, exercising read-modify-write.
    path = tmp_path / "large.tab"
    shutil.copytree(ROOT / "tables/c_same_complex-TiledColumnStMan.tab", path)
    want = np.frombuffer(tiles(path), "<c8").copy()
    with w.open_table(path, readonly=False) as t:
        t.addrows(22000)
        t.putcol("CORRECTED_DATA", np.full((22006, 3, 2), 4 + 5j, np.complex64))
    want[np.isin(want, values(2, "complex"))] = 4 + 5j
    assert tiles(path)[: want.nbytes] == want.tobytes()


def test_two_correlations_and_duplicate_manager_refused_before_writing(ms):
    before = tiles(ms)
    with pytest.raises(applycal.ApplyError, match="apply needs XX, XY, YX, YY"):
        applycal.applycal(ms, [], parang=True)
    with core_ms.open_table(ms) as t:
        manager = t.columns["DATA"]["manager_type"]
    with (
        w.open_table(ms, readonly=False) as t,
        pytest.raises(OSError, match="data manager name G is already used"),
    ):
        t.addcols(
            w.makearrcoldesc("MORE", 0j, shape=[3, 2], valuetype="complex"),
            {"TYPE": manager, "NAME": "G", "SPEC": {"DEFAULTTILESHAPE": [2, 2, 2]}},
        )
    assert tiles(ms) == before
