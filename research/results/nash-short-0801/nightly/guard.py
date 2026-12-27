# SPDX-License-Identifier: MIT
"""Read-only admission checks for #406."""

import json
import re
import sys
from pathlib import Path


def idle(status):
    """No work running or queued. Timed shared (--no-lend) holds have no unique label."""
    lines = status.splitlines()
    return (
        "exclusive: free" in lines
        and any(re.match(r"shared: 0/\d+ slots,", s) for s in lines)
        and any(s.startswith("booked 0 slots,") for s in lines)
        and not any(s.startswith("queue ") for s in lines)
    )


def check_fixture(fixture, base):
    # dev_bench copies symlinks as links and makes the copy writable.
    folder = base / fixture
    source = Path(json.loads((folder / "manifest.json").read_text())["ms"])
    if (
        source != folder / f"{fixture}.ms"
        or not source.is_dir()
        or source.resolve() != source
        or any(p.is_symlink() for p in source.rglob("*"))
    ):
        raise ValueError(f"unsafe fixture source: {source}")


if __name__ == "__main__":
    if sys.argv[1] == "idle":
        sys.exit(0 if idle(sys.stdin.read()) else 1)
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from plan import DATA, quota

    if len(sys.argv) == 3:
        check_fixture(sys.argv[2], Path(DATA / "dev-fixtures"))
    quota(int(sys.argv[1]))
