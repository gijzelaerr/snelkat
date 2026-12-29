# SPDX-License-Identifier: MIT
"""Exercise the original S driver and the read_table part of C on the catalogue."""

import hashlib
import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path
from statistics import median
from types import SimpleNamespace
from unittest.mock import patch

from doubles import Tables
from probes import EVIDENCE, ROOT, capture, load_probe, standalone_inputs


def saved(name, digest):
    raw = (EVIDENCE / f"{name}-output-glacier-1.jsonl").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == digest
    return [json.loads(line) for line in raw.splitlines()]


def expanded(records):
    """Both alias formats retain their own relative path and row count."""
    result = {}
    for row in records:
        if "table" not in row:
            continue
        path = row["table"]
        assert path not in result
        alias = row.get("columns_like") or row.get("schema_like")
        source = result[alias] if alias else row
        result[path] = {
            key: value for key, value in source.items() if key not in ("m3", "table")
        }
        result[path]["rows"] = row["rows"]
    return result


def normalize(value):
    """Normalize CASA display types only. Rust checks the input keyword variants."""
    if isinstance(value, list):
        return [normalize(v) for v in value]
    if not isinstance(value, dict):
        return value
    if "dtype" in value:
        dtype = value["dtype"]
        if dtype.startswith("<U"):
            return dict(value, dtype="String[]")
        if dtype == "uint64":
            return dict(value, dtype="uInt[]")
    return {k: normalize(v) for k, v in value.items()}


def schema(row, label):
    """Strip the common probe root and check each link under this very parent."""
    fields = normalize(row)
    for key, value in fields["keywords"].items():
        if isinstance(value, str) and value.startswith("Table: "):
            assert value.endswith(f"/{label}/{key}"), (label, key)
            fields["keywords"][key] = {"link": key}
    return fields


def catalog(names):
    env = dict(
        os.environ,
        CARGO_BUILD_JOBS="4",
        RAYON_NUM_THREADS="4",
        CARGO_TARGET_DIR=str(ROOT / "target"),
    )
    cmd = [
        "cargo",
        "run",
        "--offline",
        "--quiet",
        "--release",
        "--example",
        "catalog",
        "--",
    ]
    data = subprocess.check_output(cmd + names, cwd=ROOT, env=env)
    rows = [json.loads(line) for line in data.splitlines()]
    templates = {row["label"]: row for row in rows if "label" in row}
    assert len(templates) == 15
    return (
        Tables(rows[0], templates),
        [r for r in rows if "input" in r],
        [r["ns"] / r["loops"] for r in rows if "ns" in r],
    )


def replay_s(model):
    # Supply the driver with the in-memory public API only for this import.
    with patch.dict(
        sys.modules, snel=SimpleNamespace(_core=model, core_ms_write=model)
    ):
        probe = load_probe("snel_probe")
    probe.Path = lambda _: model
    probe.HERE = ROOT
    here = Path.cwd()
    try:
        result = capture(probe, ROOT, live=False)
    finally:
        os.chdir(here)
    return json.loads(json.dumps(result))


def replay_c(model, paths):
    reader = load_probe("casa_probe")
    seen, records = {}, []
    reader.emit = lambda kind, **kw: records.append(dict(m3=kind, **kw))
    for path in paths:
        assert reader.read_table(model, path, path, seen), path
    assert all(r["m3"] == "table" for r in records)
    return expanded(records)


class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        s = saved(
            "snel", "08c87cedf911358bfe37d415ec9ff69cc0f224472f4b2fb4a3c3d3436d073a59"
        )
        c = saved(
            "casa", "98ca643ee6cb5647771b761756b5de771a5c8e42c9252ef12d68f1761110b2f5"
        )
        assert s[0]["snelkat"] == "0.7.0" and "ready" in s[-1]
        cls.events = s[1:-1]  # exclude version/hold handshake only
        cls.s = expanded(cls.events)
        cls.c = expanded(c)
        cls.inputs = standalone_inputs(cls.events)
        cls.model, cls.triples, cls.samples = catalog([name for _, name in cls.inputs])
        cls.replay = replay_s(cls.model)
        cls.projected = replay_c(cls.model, expanded(cls.replay["events"]))
        print(
            f"M3 {cls.model.header['version']}, S projection {cls.replay['probe_ns']} ns"
        )
        print(
            f"Rust ns per 15 descriptions {cls.samples}, median {median(cls.samples)}"
        )

    def compare_s(self, observed):
        # Case ordering, exact error classes and messages, discovery set, rows,
        # alias-expanded column lists and the final distinct-description count.
        for result, count in (("closed", 36), ("failed", 27)):
            self.assertEqual(sum(e.get("result") == result for e in observed), count)
        self.assertEqual(
            [r for r in observed if "table" not in r],
            [r for r in self.events if "table" not in r],
        )
        tables = expanded(observed)
        self.assertEqual(len(tables), 118)
        self.assertEqual(tables.keys(), self.s.keys())
        for path in tables:
            with self.subTest(path=path):
                self.assertEqual(tables[path], self.s[path])

    def test_s_model(self):
        self.compare_s(self.replay["events"])

    def test_calibration_parameter_slot(self):
        base = self.model.catalog["CT_MAIN"]["columns"]
        self.assertEqual(base[8]["name"], "CPARAM")
        self.assertNotIn("FPARAM", [col["name"] for col in base])
        for path in self.s:
            if self.c["snel/" + path]["info"]["type"] != "Calibration":
                continue
            with self.subTest(path=path):
                cols = self.model.tables[path]["columns"]
                # Use the complete ordered 0.7.0 triples for both parameter types.
                expected = self.s[path]["columns"]
                self.assertEqual(self.model.ms_describe(path)[1], expected)
                name, dtype, _ = expected[8]
                self.assertEqual(cols[:8], base[:8])
                self.assertEqual(cols[8], dict(base[8], name=name, dtype=dtype))
                self.assertEqual(cols[9:], base[9:])

    def test_float_requires_cparam(self):
        # Reproduce the second join with the round 2 template.
        base = self.model.catalog["CT_MAIN"]
        columns = [c for c in base["columns"] if c["name"] != "CPARAM"]
        model = Tables(self.model.header, {"CT_MAIN": dict(base, columns=columns)})
        with self.assertRaisesRegex(ValueError, "^CPARAM missing from the schema$"):
            model.ms_caltable_main("raw-k", "K Jones", True, "a.ms", "Linear", "v", 0)

    def test_descriptor_headers(self):
        # The saved probes include info, but not the descriptor header.
        # Use the header rule measured in review 1 and the first join.
        for path in self.s:
            info = self.c["snel/" + path]["info"]
            expected = ["", "", ""]
            if info["type"] == "Calibration":
                expected = [info["subType"], "1.0", "New calibration table"]
            self.assertEqual(self.model.tables[path]["desc_header"], expected, path)

    def test_s_fresh(self):
        interpreter = os.environ.get("M3_BASELINE")
        if not interpreter:
            self.skipTest("set M3_BASELINE to the approved 0.7.0 interpreter")
        scratch = str(ROOT / "target")
        probe = subprocess.run(
            [interpreter, "-I", "-B", "-W", "ignore", "tests/probes.py"],
            cwd=ROOT,
            env=dict(os.environ, PYTHONWARNINGS="ignore", TMP=scratch, TEMP=scratch),
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        self.assertEqual(probe.returncode, 0, probe.stdout.decode(errors="replace"))
        live = json.loads(probe.stdout)
        self.assertEqual(live["snelkat"], "0.7.0")
        self.compare_s(live["events"])
        self.assertEqual(live["extra"], self.replay["extra"])
        self.assertEqual(live["short_cal"], [0, self.s["linked-g"]["columns"]])
        print(
            f"0.7.0 S probe {live['probe_ns']} ns, ms_describe ns per 15 "
            f"{live['describe_ns']}, median {median(live['describe_ns'])}"
        )

    def test_timed_descriptions(self):
        self.assertEqual(len(self.triples), 15)
        for (path, name), result in zip(self.inputs, self.triples, strict=True):
            self.assertEqual(result["input"], name)
            self.assertEqual(result["triples"], self.s[path]["columns"])

    def test_c_all_held_tables(self):
        self.assertEqual(
            {k[5:] for k in self.c if k.startswith("snel/")}, self.projected.keys()
        )
        for path, projected in self.projected.items():
            with self.subTest(path=path):
                expected = schema(self.c["snel/" + path], path)
                self.assertEqual(projected, expected)
                # JSON scalar types matter too (Python compares False equal to 0).
                self.assertEqual(
                    json.dumps(projected, sort_keys=True),
                    json.dumps(expected, sort_keys=True),
                )

    def test_review_three_order_and_link_targets(self):
        ms = [
            "MS_VERSION",
            "ANTENNA",
            "DATA_DESCRIPTION",
            "FEED",
            "FLAG_CMD",
            "FIELD",
            "HISTORY",
            "OBSERVATION",
            "POINTING",
            "POLARIZATION",
            "PROCESSOR",
            "SPECTRAL_WINDOW",
            "STATE",
        ]
        cal = [
            "ParType",
            "MSName",
            "VisCal",
            "PolBasis",
            "CASA_Version",
            "OBSERVATION",
            "ANTENNA",
            "FIELD",
            "SPECTRAL_WINDOW",
            "HISTORY",
        ]
        for path, row in self.projected.items():
            keys = row["keywords"]
            if row["info"]["type"] == "Measurement Set":
                order = ms[:1] if path.startswith("ms-") else ms
            elif row["info"]["type"] == "Calibration":
                order = cal
            else:
                order = []
            self.assertEqual(list(keys), order, path)
            for key, value in keys.items():
                if isinstance(value, dict):
                    self.assertEqual(value, {"link": key})
                    self.assertEqual(
                        f"{path}/{key}" in self.projected, not path.startswith("raw-")
                    )
            for _, _, desc in row["columns"]:
                kw = desc["keywords"]
                if "MEASINFO" in kw:
                    self.assertEqual(list(kw), ["QuantumUnits", "MEASINFO"])
                    info = kw["MEASINFO"]
                    fields = (
                        ["type", "VarRefCol", "TabRefTypes", "TabRefCodes"]
                        if info["type"] == "frequency"
                        else ["type", "Ref"]
                    )
                    self.assertEqual(list(info), fields)

    def test_review_three_and_wrapper_examples(self):
        extra = expanded(self.replay["extra"])
        self.assertEqual(extra["three"]["rows"], 3)
        data = [c for c in extra["conflict"]["columns"] if c[0] == "DATA"]
        self.assertEqual(data, [["DATA", 7, True]])
        self.assertEqual(extra["no-args"], self.s["default.ms"])
        self.assertEqual(extra["empty-args"], self.s["default.ms"])
        self.assertEqual(
            extra["one-extra"]["columns"], self.s["source-extra"]["columns"][:11]
        )
        self.assertEqual(
            [e["error"] for e in self.replay["extra"] if "error" in e],
            [["ValueError", "a calibration table needs a VisCal name"]],
        )
        for label, key in [
            ("no-ms", "MSName"),
            ("no-basis", "PolBasis"),
            ("no-version", "CASA_Version"),
        ]:
            self.assertEqual(self.model.tables[label]["keys"][key], "")
        self.assertEqual(self.model.tables["only-vis"]["keys"]["VisCal"], "G")

    def test_independent_casa_examples(self):
        # Only the common schema is specified. Simulator MAIN and SOURCE
        # have documented differences. Do not require the simulator's managers.
        children = 0
        for label, row in self.c.items():
            if not label.startswith("casa/"):
                continue
            parent, _, child = label[5:].partition("/")
            reference = "linked-g" if parent.endswith(".cal") else "default.ms"
            if child and child != "SOURCE":
                expected = dict(
                    self.projected[f"{reference}/{child}"], rows=row["rows"]
                )
                self.assertEqual(schema(row, label[5:]), expected)
                children += 1
            elif child == "SOURCE":
                names = {c[0] for c in row["columns"]}
                self.assertTrue(
                    {c[0] for c in self.s["ms-12-SOURCE"]["columns"]} < names
                )
            elif parent.endswith(".cal"):
                key = "linked-k" if parent == "K.cal" else "linked-g"
                self.assertEqual(
                    normalize(row["columns"]), self.projected[key]["columns"]
                )
            else:
                self.assertEqual(
                    [c[0] for c in row["columns"]],
                    [c[0] for c in self.s["default.ms"]["columns"]]
                    + ["DATA", "MODEL_DATA", "CORRECTED_DATA"],
                )
        self.assertEqual(children, 39)
        self.assertEqual(len(self.c), 118 + 46)

    def test_rule_inventory(self):
        spec = (EVIDENCE.parents[1] / "mit-spec-m3.md").read_text(encoding="utf-8")
        ledger = (ROOT / "RULES.md").read_text(encoding="utf-8")
        ids = re.findall(r"^\| ([BOP]\d+) \|", spec, re.MULTILINE)
        entries = re.findall(
            r"^\| ([BOP]\d+) \| (Passed|Not standalone|Failed) \|", ledger, re.MULTILINE
        )
        self.assertEqual(len(set(ids)), 219)
        self.assertCountEqual(ids, [i for i, _ in entries])
        for status, count in [("Passed", 156), ("Not standalone", 63), ("Failed", 0)]:
            self.assertEqual(sum(s == status for _, s in entries), count)
