# SPDX-License-Identifier: MIT
"""In-memory neighbours for the supplied probe drivers. No disk format.

This models only the requests in S and review 3. It lets us exercise the Rust
catalogue in context. It cannot establish how the real constructors, binding
or readers will behave after integration.
"""

import struct
from contextlib import ExitStack
from pathlib import Path

FLOAT = 7  # B035
TYPES = {
    0: "boolean",
    5: "int",
    FLOAT: "float",
    8: "double",
    9: "complex",
    11: "string",
}


def keywords(record):
    """Project typed Rust fields without changing iteration order."""
    result = {}
    for name, (kind, value) in record:
        assert name not in result
        if kind == "Record":
            value = keywords(value)
        elif kind == "Table":
            value = {"link": value}
        elif kind == "Float":
            value = struct.unpack(">f", struct.pack(">I", value))[0]
        elif kind in ("String[]", "uInt[]"):
            value = {"dtype": kind, "shape": [len(value)], "data": value}
        else:
            assert kind == "String"
        result[name] = value
    return result


def descriptor(col):
    desc = {
        "valueType": TYPES[col["dtype"]],
        "dataManagerGroup": col["group"],
        "dataManagerType": col["dm"],
        "maxlen": 0,
        "option": col["option"],
        "keywords": keywords(col["keys"]),
    }
    if col["array"]:
        desc["ndim"] = col["ndim"]
    if shape := col["shape"]:
        desc["shape"] = {"dtype": "int64", "shape": [len(shape)], "data": shape}
    return desc


class Tables:
    """Probe-only construction, using the exported templates and named sets."""

    def __init__(self, header, catalog):
        self.header = header
        self.catalog = catalog
        self.tables = {}

    def rglob(self, pattern):
        # The S driver walks table.dat paths. Supply only the virtual inventory.
        assert pattern == "table.dat"
        return [Path(label) / pattern for label in self.tables]

    def store(self, path, desc_header, columns, keys, rows=0, kind="", subtype=""):
        assert path not in self.tables
        self.tables[path] = {
            "desc_header": desc_header,
            "columns": columns,
            "keys": keys,
            "rows": rows,
            "info": {"type": kind, "subType": subtype},
        }
        return ExitStack()

    def ms_describe(self, path):
        table = self.tables[path]
        return table["rows"], [
            [c["name"], c["dtype"], c["array"]] for c in table["columns"]
        ]

    def ms_default_ms_subtable(self, name, path, columns, managers):
        assert not managers
        if name not in ("", "MAIN", "SOURCE", *self.header["ms"]):
            raise OSError(f"MS subtable {name} is not described (E5)")
        base = self.catalog[name or "MAIN"]
        merged = {c["name"]: c for c in base["columns"]}
        for col in columns:
            merged.pop(col["name"], None)
            merged[col["name"]] = col
        kind = "Measurement Set" if name in ("", "MAIN") else ""
        return self.store(
            path,
            base["desc_header"],
            list(merged.values()),
            keywords(base["keys"]),
            kind=kind,
        )

    def ms_default_ms(self, path, columns, managers):
        handle = self.ms_default_ms_subtable("MAIN", path, columns, managers)
        for child in self.header["ms"]:
            self.ms_default_ms_subtable(child, f"{path}/{child}", [], [])
            self.tables[path]["keys"][child] = {"link": child}
        return handle

    def ms_caltable_subtable(self, path, name, nrows):
        if name not in self.header["cal"]:
            raise ValueError(f"{name} is not a calibration subtable")
        base = self.catalog[name]
        cols = [dict(c, group=self.header["group"]) for c in base["columns"]]
        return self.store(
            path, base["desc_header"], cols, keywords(base["keys"]), nrows
        )

    def ms_caltable_main(
        self, path, vis_cal, float_param, ms_name, pol_basis, casa_version, nrows
    ):
        if not vis_cal:
            raise ValueError("a calibration table needs a VisCal name")
        base = self.catalog["CT_MAIN"]
        _, version, comment = base["desc_header"]
        columns = base["columns"].copy()
        if float_param:
            for i, col in enumerate(columns):
                if col["name"] == "CPARAM":
                    columns[i] = dict(col, name="FPARAM", dtype=FLOAT)
                    break
            else:
                raise ValueError("CPARAM missing from the schema")
        keys = keywords(base["keys"])
        keys.update(
            ParType="Float" if float_param else "Complex",
            MSName=ms_name,
            VisCal=vis_cal,
            PolBasis=pol_basis,
            CASA_Version=casa_version,
        )
        return self.store(
            path,
            [vis_cal, version, comment],
            columns,
            keys,
            nrows,
            "Calibration",
            vis_cal,
        )

    # Only the empty-manager and empty-column-vector Python calls from S.
    def default_ms(self, path, desc=(), dminfo=None):
        return self.ms_default_ms(path, desc, dminfo)

    def default_ms_subtable(self, name, path, tabdesc=()):
        return self.ms_default_ms_subtable(name.upper(), path, tabdesc, [])

    def create_caltable(self, path, vis, main, subtables, ms, basis, version, floating):
        assert not subtables and not any(main.values())
        self.ms_caltable_main(path, vis, floating, ms, basis, version, 0)
        assert set(main) == {c["name"] for c in self.tables[path]["columns"]}
        for child in self.header["cal"]:
            self.ms_caltable_subtable(f"{path}/{child}", child, 0)

    @staticmethod
    def makescacoldesc(name, _value, *, valuetype):
        code = next(t for t, label in TYPES.items() if label == valuetype)
        return {
            "name": name,
            "dtype": code,
            "array": False,
            "keys": [],
            "shape": [],
            "option": 0,
            "dm": "StandardStMan",
            "group": "StandardStMan",
        }

    def makearrcoldesc(self, name, value, *, ndim, valuetype):
        return dict(
            self.makescacoldesc(name, value, valuetype=valuetype), array=True, ndim=ndim
        )

    def table(self):
        return Reader(self.tables)


class Reader:
    """Feed projected data to casa_probe.read_table without a CASA runtime."""

    def __init__(self, tables):
        self.tables = tables

    def open(self, path, *, nomodify):
        assert nomodify
        self.current = self.tables[path]
        self.desc = {c["name"]: descriptor(c) for c in self.current["columns"]}

    def info(self):
        return self.current["info"]

    def getdesc(self):
        return dict(self.desc, _define_hypercolumn_={}, _private_keywords_={})

    def getkeywords(self):
        return self.current["keys"]

    def colnames(self):
        return list(self.desc)

    def isscalarcol(self, name):
        return "ndim" not in self.desc[name]

    def getcolkeywords(self, name):
        return self.desc[name]["keywords"]

    def nrows(self):
        return self.current["rows"]

    def close(self):
        self.current = None
