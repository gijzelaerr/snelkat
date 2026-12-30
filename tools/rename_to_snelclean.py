# SPDX-License-Identifier: MIT
"""Rename the imager GeMClean to SnelClean (owner, 2026-12-28): `snelclean` is
the command, the module and the configuration key, SnelClean the name in text.

    python tools/rename_to_snelclean.py --dry-run     # counts per rule, no change
    python tools/rename_to_snelclean.py               # move and rewrite the checkout
    python tools/rename_to_snelclean.py --left        # the old names it leaves

Run it on a clean checkout, then `cargo fmt` (the root crate, core/ and
core/py/), `ruff check --fix` and `ruff format`: the names sort and wrap
differently. On a branch that forked before the rename, commit that and merge
main: both sides then carry the same moves and names. It is deterministic, a
second run changes nothing, and code that a later merge brings under the old
name is renamed by running it again. It works on tracked files only, moves
with `git mv`, and never commits.

It leaves (SKIP_FILES, PROTECT):

- records: history/, tests/data/, research/ except the living documents, the
  log of research/STATE.md, the released sections of CHANGELOG.md;
- the scripts of recorded runs (RECORDED), their file names, and the test of a
  recorded plan's command lines;
- the modules that read the old name (python/snel/legacy.py,
  core/src/legacy.rs), the `gemclean` command that stays as an alias, and the
  last rang-core release;
- names of files and directories on the hosts;
- a line that has the new name as well: it explains the old one.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

ALIAS = "python/snel/gemclean.py"
ALIASED = "python/snel/snelclean.py"

# Scripts of runs whose results are archived under the old name.
RECORDED = (
    r"examples/(?:gemclean_|stop28_|stop_rule_|stale_floor_|floor|gram_solver_"
    r"|gridder_gram_|rml_gap_|dl4b_|g3_spectral_|g9_stokes_|eso137_|c5b_|check_c5b"
    r"|sdm03_|selfcal_grid)[\w.]*$"
    r"|tools/oracles/(?:casa|dd\w*|pinpoint_dd|ts-p\d)/"
)
SKIP_FILES = re.compile(
    r"^(?:history/|tests/data/|LICENSE$|python/snel/legacy\.py$|core/src/legacy\.rs$"
    r"|tests/test_rename_snel(?:kat|clean)\.py$|tests/legacy/"
    r"|tools/rename_to_snel(?:kat|clean)\.py$|tools/rang-core-notice/"
    r"|\.github/workflows/publish-rang-core-notice\.yml$"
    # its subject is a recorded plan's command lines
    r"|tests/test_nash_short_0801\.py$|tests/test_contsub_quality_224_chain\.py$"
    rf"|{RECORDED})"
)
# research/ is a record except these. research/README.md is not among them: it
# lists the reports by their titles.
RESEARCH_LIVE = {
    f"research/{n}"
    for n in (
        "STATE.md",
        "vision.md",
        "roadmap.md",
        "improvement-backlog.md",
        "eval-ladder.md",
        "finish-plan.md",
    )
}
# Documents whose tail is a record: only the text before this heading changes.
RECORD_FROM = {
    "CHANGELOG.md": re.compile(r"(?m)^## \d+\.\d+\.\d+"),
    "research/STATE.md": re.compile(r"(?m)^## Log"),
}
# The licence register names tracked files: only its paths change.
REGISTER = {
    f"research/results/mit-relicense-audit/{n}"
    for n in ("files.csv", "spdx.csv", "spdx.py")
}

HELD = (
    # reports and archives, as paths, as links and by their short names
    r"\bresearch/[\w./*-]*gemclean[\w./*-]*",
    r"\bresults/[\w./*-]*gemclean[\w./*-]*",
    r"(?<=\]\()(?:\.\./)*gemclean[\w./#-]*",
    (
        r"\bgemclean-(?:stop28|heldout|memlimit|memory\d?|speed|benchmark|ms-mask"
        r"|mem-32b?|5[47])\b(?!-\{|\")"
    ),
    # recorded scripts, and what others take from them
    r"\bgemclean_(?:bench|heldout|native|timing|tuning)_\w+",
    r"\bgemclean_compare\b",
    r"\bdd6\.GEMCLEAN_ARGS\b",
    r"(?<=setattr\(_core, )\"gemclean_\w+\"",
    # places on a host
    r"\boutputs/[\w./*{}$-]*gemclean[\w./*{}$-]*",
    r"\b20\d{6}-gemclean[\w./*{}$-]*",
    # the environment before the project's rename
    r"\bRANG_GEMCLEAN_\w*",
    # the PROJECT text of the simulated Measurement Sets
    r"\"PROJECT\", 0, &\[\"gemclean\"",
)
PROTECT = re.compile("|".join(HELD))
# In one file each: the reports that snel.core's variables point to.
PROTECT_IN = {
    "python/snel/core.py": re.compile(r"(?m)^ +\"gemclean(?:-\d+)?\",$"),
}

NAMES = (
    ("environment", re.compile(r"\bSNEL_GEMCLEAN_"), "SNEL_CLEAN_"),
    ("SnelClean", re.compile(r"GeMClean"), "SnelClean"),
    ("snelclean", re.compile(r"gemclean"), "snelclean"),
    ("Snelclean", re.compile(r"Gemclean"), "Snelclean"),
    ("SNELCLEAN", re.compile(r"GEMCLEAN"), "SNELCLEAN"),
)
OLD, NEW = re.compile(r"(?i)gemclean"), re.compile(r"(?i)snelclean|SNEL_CLEAN_")


def _in_scope(path):
    if path in REGISTER or path in RESEARCH_LIVE:
        return True
    return not (path.startswith("research/") or SKIP_FILES.match(path))


def new_name(path):
    """The name of the tracked file `path` after the rename."""
    if path in REGISTER or path.startswith("research/") or SKIP_FILES.match(path):
        return path
    if path == ALIAS and (ROOT / ALIASED).exists():
        return path  # the alias, once the module has moved
    held = PROTECT.search(path)
    if held:
        return path
    return path.replace("gemclean", "snelclean").replace("Gemclean", "Snelclean")


def _hold(match, held):
    held.append(match.group())
    return f"\x00{len(held) - 1}\x01"


def rewrite(path, text, counts):
    """The new text of the tracked file `path`."""
    if path in REGISTER:
        # A path opens a line or a quotation.
        def move(m):
            new = new_name(m[2])
            counts["register path"] += new != m[2]
            return m[1] + new

        return re.sub(r"(?m)(^|\")([\w./-]*[Gg]emclean[\w./-]*)", move, text)
    tail = ""
    if path in RECORD_FROM:
        found = RECORD_FROM[path].search(text)
        if found:
            text, tail = text[: found.start()], text[found.start() :]
    held = []
    for pattern in (PROTECT_IN.get(path), PROTECT):
        if pattern is not None:
            text = pattern.sub(lambda m: _hold(m, held), text)
    lines = text.split("\n")
    for i, line in enumerate(lines):
        if NEW.search(line) or not OLD.search(line):
            continue
        for label, pattern, new in NAMES:
            line, n = pattern.subn(new, line)
            counts[label] += n
        lines[i] = line
    text = "\n".join(lines)
    return re.sub("\x00(\\d+)\x01", lambda m: held[int(m[1])], text) + tail


def git(*args):
    return subprocess.run(
        ["git", "-C", str(ROOT), *args], capture_output=True, check=True
    ).stdout


def tracked():
    return [p for p in git("ls-files", "-z").decode("utf-8").split("\0") if p]


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--dry-run", action="store_true")
    p.add_argument(
        "--left", action="store_true", help="list the old names it leaves in scope"
    )
    a = p.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    write = not (a.dry_run or a.left)
    counts, files, moves = Counter(), 0, []
    paths = tracked()
    for path in paths:
        if not _in_scope(path) or not (ROOT / path).is_file():
            continue
        if path == ALIAS and (ROOT / ALIASED).exists():
            continue
        try:
            text = (ROOT / path).read_bytes().decode("utf-8")
        except UnicodeDecodeError:
            continue
        if "\0" in text or not OLD.search(text):
            continue
        new = rewrite(path, text, counts)
        if a.left:
            for n, line in enumerate(new.splitlines(), 1):
                if OLD.search(line):
                    print(f"{path}:{n}: {line.strip()[:150]}")
        if new != text:
            files += 1
            if write:
                (ROOT / path).write_bytes(new.encode("utf-8"))
    for path in paths:
        target = new_name(path)
        if target != path:
            moves.append((path, target))
    for path, target in moves if write else ():
        (ROOT / target).parent.mkdir(parents=True, exist_ok=True)
        git("mv", path, target)
    if not a.left:
        for label, n in counts.most_common():
            print(f"{n:6d}  {label}")
        print(f"{files} files rewritten, {len(moves)} moved")


if __name__ == "__main__":
    main()
