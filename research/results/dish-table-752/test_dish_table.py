# SPDX-License-Identifier: MIT
import csv
import hashlib
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch

import dish_table

NAMES = ("m000", "m001", "m002")
XYZ = (
    (1234567.123456789, -2.0, 3.0),
    (4.0, 5.0, -6.0),
    (7.0, 8.0, 9.0),
)
EXPECTED_CSV = (
    b"name,x_m,y_m,z_m,dish_diameter_m\r\n"
    b"m000,1234567.123456789,-2.0,3.0,13.5\r\n"
    b"m001,4.0,5.0,-6.0,14.5\r\n"
    b"m002,7.0,8.0,9.0,15.5\r\n"
)


def make_ms(path, order, start, shift=(0.0, 0.0, 0.0)):
    from casacore.tables import makearrcoldesc, makescacoldesc, maketabdesc, table

    path.mkdir()
    antenna = maketabdesc(
        [
            makescacoldesc("NAME", ""),
            makearrcoldesc("POSITION", 0.0, shape=[3], valuetype="double"),
            makescacoldesc("DISH_DIAMETER", 0.0),
            makearrcoldesc("OFFSET", 0.0, shape=[3]),
            makescacoldesc("MOUNT", ""),
            makescacoldesc("STATION", ""),
        ]
    )
    with table(
        str(path / "ANTENNA"), antenna, nrow=len(order), readonly=False, ack=False
    ) as tab:
        for row, i in enumerate(order):
            xyz = list(XYZ[i])
            if i == 1:
                xyz = [v + d for v, d in zip(xyz, shift)]
            tab.putcell("NAME", row, NAMES[i])
            tab.putcell("POSITION", row, xyz)
            tab.putcell("DISH_DIAMETER", row, 13.5 + i)
            tab.putcell("OFFSET", row, [0.0, float(i), 0.0])
            tab.putcell("MOUNT", row, "ALT-AZ")
            tab.putcell("STATION", row, f"pad{i}")
    obs = maketabdesc(
        [
            makearrcoldesc("TIME_RANGE", 0.0, shape=[2]),
            makescacoldesc("TELESCOPE_NAME", ""),
        ]
    )
    with table(
        str(path / "OBSERVATION"), obs, nrow=1, readonly=False, ack=False
    ) as tab:
        tab.putcell("TIME_RANGE", 0, [start, start + 60.0])
        tab.putcell("TELESCOPE_NAME", 0, "MeerKAT")


class ComparisonTest(unittest.TestCase):
    def test_full_name_set(self):
        names = [f"m{i:03d}" for i in range(64)]
        dish_table.check_names(names[::-1], "ANTENNA")
        with self.assertRaisesRegex(ValueError, "m063.*m000"):
            dish_table.check_names(names[:-1] + ["m000"], "ANTENNA")
        with self.assertRaisesRegex(ValueError, "m003"):
            dish_table.check_names(NAMES, "ANTENNA")

    def test_subset_names(self):
        dish_table.check_names(NAMES, "ANTENNA", allow_subset=True)
        for extra in ("m000", "m099"):
            with (
                self.subTest(extra=extra),
                self.assertRaisesRegex(ValueError, f"extra .*{extra}"),
            ):
                dish_table.check_names((*NAMES, extra), "ANTENNA", allow_subset=True)

    @staticmethod
    def observation(z):
        return {
            "antennas": {
                name: {"position_m": [0.0, 0.0, z if name == "m063" else 0.0]}
                for name in dish_table.DISH_NAMES
            }
        }

    def test_single_input(self):
        differences = dish_table.compare_positions([self.observation(1.0)], 0.0)
        self.assertEqual(differences, dict.fromkeys(dish_table.DISH_NAMES, 0.0))

    def test_largest_pair_excludes_first(self):
        inputs = [self.observation(z) for z in (0.0, -0.008, 0.008)]
        self.assertEqual(dish_table.compare_positions(inputs, 0.016)["m063"], 0.016)
        with self.assertRaisesRegex(ValueError, "m063 0.016 m"):
            dish_table.compare_positions(inputs, 0.01)

    def test_overlapping_subsets(self):
        inputs = [self.observation(z) for z in (0.0, -0.008, 1.0, 0.008)]
        for ms, name in zip(inputs[1:], ("m063", "m001", "m063")):
            ms["antennas"] = {name: ms["antennas"][name]}
        differences = dish_table.compare_positions(inputs, 0.016)
        self.assertEqual(differences["m000"], 0.0)
        self.assertEqual(differences["m063"], 0.016)
        with self.assertRaisesRegex(ValueError, "m063 0.016 m"):
            dish_table.compare_positions(inputs, 0.01)

    def test_invalid_tolerance(self):
        for limit in (-1.0, float("inf"), float("nan")):
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                dish_table.compare_positions([self.observation(1.0)], limit)


class FileTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.csv = self.root / "dishes.csv"
        self.json = self.root / "provenance.json"

    def test_hash_file_order_and_scope(self):
        (self.root / "table.f2").write_bytes(b"second")
        (self.root / "table.f10").write_bytes(b"first")
        (self.root / "table.lock").write_bytes(b"ignored")
        expected = hashlib.sha256(b"firstsecond").hexdigest()
        self.assertEqual(dish_table.antenna_sha256(self.root), expected)

    def test_output_precision_and_order(self):
        antennas = {
            NAMES[i]: {"position_m": list(XYZ[i]), "dish_diameter_m": 13.5 + i}
            for i in (2, 1, 0)
        }
        report = {"inputs": [{"antennas": antennas}]}
        with patch.object(dish_table, "DISH_NAMES", NAMES):
            dish_table.write_outputs(self.csv, self.json, report)
        self.assertEqual(self.csv.read_bytes(), EXPECTED_CSV)
        self.assertEqual(json.loads(self.json.read_text(encoding="utf-8")), report)

    def run_cli(self, *extra):
        with patch.object(dish_table, "DISH_NAMES", NAMES):
            dish_table.main([*self.args, *extra])

    def make_inputs(self, first_order=(2, 0, 1), second_order=(1, 2, 0)):
        self.first, self.second = self.root / "a.ms", self.root / "b.ms"
        make_ms(self.first, first_order, 100.0)
        make_ms(self.second, second_order, 200.0, (0.003, 0.0, 0.004))
        self.args = [
            str(self.first),
            str(self.second),
            "--csv",
            str(self.csv),
            "--provenance",
            str(self.json),
        ]

    def test_csv_and_provenance(self):
        import casacore

        self.make_inputs()
        self.run_cli()
        with self.csv.open(newline="", encoding="utf-8") as stream:
            header, *rows = csv.reader(stream)
        self.assertEqual(header, ["name", "x_m", "y_m", "z_m", "dish_diameter_m"])
        self.assertEqual(
            rows,
            [
                [name, *map(repr, XYZ[i]), repr(13.5 + i)]
                for i, name in enumerate(NAMES)
            ],
        )
        data = json.loads(self.json.read_text(encoding="utf-8"))
        script = Path(dish_table.__file__).read_bytes()
        self.assertEqual(data["script_sha256"], hashlib.sha256(script).hexdigest())
        self.assertEqual(data["python_casacore_version"], casacore.__version__)
        self.assertIs(data["allow_subset"], False)
        self.assertEqual(data["ms_count_by_dish"], dict.fromkeys(NAMES, 2))
        self.assertEqual(data["tolerance_m"], 0.01)
        self.assertAlmostEqual(data["max_difference_m"]["m001"], 0.005)
        self.assertEqual(data["max_difference_m"]["m000"], 0.0)
        self.assertEqual(data["max_difference_m"]["m002"], 0.0)
        self.assertEqual(len(data["inputs"]), 2)
        for record, ms, start in zip(
            data["inputs"], (self.first, self.second), (100, 200)
        ):
            self.assertEqual(record["ms_path"], str(ms))
            files = sorted((ms / "ANTENNA").glob("table.f*"))
            digest = hashlib.sha256(b"".join(p.read_bytes() for p in files))
            self.assertEqual(record["antenna_sha256"], digest.hexdigest())
            self.assertEqual(
                record["observations"],
                [{"time_range": [start, start + 60], "telescope_name": "MeerKAT"}],
            )
            dish = record["antennas"]["m002"]
            self.assertEqual(dish["position_m"], list(XYZ[2]))
            self.assertEqual(dish["dish_diameter_m"], 15.5)
            self.assertEqual(dish["offset_m"], [0.0, 2.0, 0.0])
            self.assertEqual(dish["mount"], "ALT-AZ")
            self.assertEqual(dish["station"], "pad2")

    def assert_refused(self, message, *extra):
        stderr = io.StringIO()
        with redirect_stderr(stderr), self.assertRaises(SystemExit) as error:
            self.run_cli(*extra)
        self.assertNotEqual(error.exception.code, 0)
        self.assertIn(message, stderr.getvalue())
        self.assertFalse(self.csv.exists())
        self.assertFalse(self.json.exists())

    def test_name_mismatch(self):
        from casacore.tables import table

        self.make_inputs()
        with table(str(self.second / "ANTENNA"), readonly=False, ack=False) as tab:
            tab.putcell("NAME", 0, "m099")
        self.assert_refused("m099")

    def test_over_tolerance(self):
        self.make_inputs()
        self.assert_refused("m001", "--tolerance-m", "0.0045")

    def test_subset_agrees(self):
        self.make_inputs(second_order=(1, 2))
        self.assert_refused("m000")
        self.run_cli("--allow-subset")
        self.assertEqual(self.csv.read_bytes(), EXPECTED_CSV)
        data = json.loads(self.json.read_text(encoding="utf-8"))
        self.assertIs(data["allow_subset"], True)
        self.assertEqual(data["inputs"][0]["dish_names"], ["m002", "m000", "m001"])
        self.assertEqual(data["inputs"][1]["dish_names"], ["m001", "m002"])
        self.assertEqual(data["ms_count_by_dish"], {"m000": 1, "m001": 2, "m002": 2})
        self.assertEqual(data["max_difference_m"]["m000"], 0.0)
        self.assertAlmostEqual(data["max_difference_m"]["m001"], 0.005)
        self.assertEqual(data["max_difference_m"]["m002"], 0.0)

    def test_subset_over_tolerance(self):
        self.make_inputs(second_order=(1, 2))
        self.assert_refused("m001", "--allow-subset", "--tolerance-m", "0.0045")

    def test_subset_unknown_name(self):
        from casacore.tables import table

        self.make_inputs(second_order=(1, 2))
        with table(str(self.second / "ANTENNA"), readonly=False, ack=False) as tab:
            tab.putcell("NAME", 0, "m099")
        self.assert_refused("m099", "--allow-subset")

    def test_subset_first_ms_incomplete(self):
        self.make_inputs(first_order=(0, 1))
        self.assert_refused("m002", "--allow-subset")


if __name__ == "__main__":
    unittest.main()
