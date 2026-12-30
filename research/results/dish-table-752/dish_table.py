# SPDX-License-Identifier: MIT
"""Build a MeerKAT dish CSV and JSON provenance from read-only Measurement Sets."""

import argparse
import csv
import hashlib
import json
import math
from collections import Counter
from itertools import combinations
from pathlib import Path

DISH_NAMES = tuple(f"m{i:03d}" for i in range(64))


def antenna_sha256(directory):
    """Hash the concatenated contents of table.f* files in filename order."""
    files = sorted(p for p in directory.glob("table.f*") if p.is_file())
    if not files:
        raise ValueError(f"{directory} has no table.f* files")
    digest = hashlib.sha256()
    for path in files:
        with path.open("rb") as stream:
            while chunk := stream.read(1024 * 1024):
                digest.update(chunk)
    return digest.hexdigest()


def check_names(names, directory, *, allow_subset=False):
    expected, actual = Counter(DISH_NAMES), Counter(names)
    missing = sorted((expected - actual).elements())
    extra = sorted((actual - expected).elements())
    if extra or (missing and not allow_subset):
        raise ValueError(
            f"{directory} dish names differ: missing {missing}, extra {extra}"
        )


def read_ms(ms, *, allow_subset=False):
    from casacore.tables import table

    directory = ms / "ANTENNA"
    antennas = {}
    with table(str(directory), readonly=True, ack=False) as tab:
        names = list(tab.getcol("NAME"))
        check_names(names, directory, allow_subset=allow_subset)
        for row, name in enumerate(names):
            xyz = list(map(float, tab.getcell("POSITION", row)))
            if len(xyz) != 3 or not all(map(math.isfinite, xyz)):
                raise ValueError(f"{directory} invalid POSITION for {name}: {xyz}")
            antennas[name] = {
                "position_m": xyz,
                "dish_diameter_m": float(tab.getcell("DISH_DIAMETER", row)),
                "offset_m": list(map(float, tab.getcell("OFFSET", row))),
                "mount": tab.getcell("MOUNT", row),
                "station": tab.getcell("STATION", row),
            }
        digest = antenna_sha256(directory)
    with table(str(ms / "OBSERVATION"), readonly=True, ack=False) as tab:
        observations = [
            {
                "time_range": list(map(float, tab.getcell("TIME_RANGE", row))),
                "telescope_name": tab.getcell("TELESCOPE_NAME", row),
            }
            for row in range(tab.nrows())
        ]
    if not observations:
        raise ValueError(f"{ms} has no OBSERVATION rows")
    return {
        "ms_path": str(ms),
        "antenna_sha256": digest,
        "observations": observations,
        "dish_names": names,
        "antennas": antennas,
    }


def compare_positions(inputs, tolerance_m):
    if not math.isfinite(tolerance_m) or tolerance_m < 0:
        raise ValueError("tolerance must be finite and nonnegative")
    differences = {}
    for name in DISH_NAMES:
        positions = [
            ms["antennas"][name]["position_m"]
            for ms in inputs
            if name in ms["antennas"]
        ]
        differences[name] = max(
            (math.dist(a, b) for a, b in combinations(positions, 2)), default=0.0
        )
    over = [f"{name} {d!r} m" for name, d in differences.items() if d > tolerance_m]
    if over:
        raise ValueError(f"exceeded {tolerance_m} m tolerance: {', '.join(over)}")
    return differences


def build(args):
    import casacore

    outputs = (args.csv.resolve(), args.provenance.resolve())
    if outputs[0] == outputs[1]:
        raise ValueError("CSV and provenance must use different paths")
    for path in outputs:
        if path.exists() or any(ms.resolve() in path.parents for ms in args.ms):
            raise ValueError(f"choose a new output path outside the input MSs: {path}")

    inputs = [
        read_ms(ms, allow_subset=args.allow_subset and index > 0)
        for index, ms in enumerate(args.ms)
    ]
    provenance = {
        "inputs": inputs,
        "allow_subset": args.allow_subset,
        "ms_count_by_dish": Counter(name for ms in inputs for name in ms["dish_names"]),
        "max_difference_m": compare_positions(inputs, args.tolerance_m),
        "tolerance_m": args.tolerance_m,
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "python_casacore_version": casacore.__version__,
    }
    write_outputs(args.csv, args.provenance, provenance)


def write_outputs(csv_path, json_path, provenance):
    report = json.dumps(provenance, indent=2, allow_nan=False)
    first = provenance["inputs"][0]["antennas"]
    with csv_path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["name", "x_m", "y_m", "z_m", "dish_diameter_m"])
        for name in DISH_NAMES:
            dish = first[name]
            xyz = map(repr, dish["position_m"])
            writer.writerow([name, *xyz, repr(dish["dish_diameter_m"])])
    with json_path.open("x", encoding="utf-8") as stream:
        stream.write(report + "\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ms", nargs="+", type=Path, help="Measurement Set directories")
    parser.add_argument("--csv", required=True, type=Path, help="new CSV file")
    parser.add_argument("--provenance", required=True, type=Path, help="new JSON file")
    parser.add_argument(
        "--allow-subset",
        action="store_true",
        help="use all 64 dishes from the first MS and allow later MSs to omit dishes",
    )
    parser.add_argument(
        "--tolerance-m",
        type=float,
        default=0.01,
        help="maximum pairwise separation in metres (default 0.01)",
    )
    args = parser.parse_args(argv)
    try:
        build(args)
    except (ImportError, OSError, RuntimeError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
