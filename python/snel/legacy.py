# SPDX-License-Identifier: MIT
"""The names of before 2026-12-21, when snelkat was called rang (PyPI
`rang-core`), and of before 2026-12-28, when its imager SnelClean was called
GeMClean, and how files and settings that carry them are still read.

Everything snelkat writes carries the new name. This module is the one list of
what it reads under the old one:

- schema names (`SCHEMAS`: configuration, run state, receipts, archives,
  learned weights), record keys (`KEYS`), through `modern`;
- the run directory `<ms>.rang-run` (`run_dir`): used when it exists and
  `<ms>.snel-run` does not, so a run started under the old name resumes there;
- the flag and weight versions `rang_original` (`version_alias`): they are the
  original flags and weights of the MS, so no second "original" is saved from
  data that was already changed;
- the write-back journal, the average record and the receipts (`existing`,
  `receipts`);
- the MS keywords that say a model or a continuum fit was subtracted
  (`keyword_names`), so that nothing is subtracted twice;
- `RANG_*` environment variables (`environment`), with a warning, until
  0.9.0. The shared-host lock's own variables (`LOCK_PREFIXES`)
  keep their names: checkouts of any age share one lock.

Of the imager (`IMAGER`, `OLD_IMAGER`):

- the keys `image.imager` and `image.gemclean` of a configuration
  (`configuration`, with a warning) and the same in a run state and in the
  summaries (`modern`); stage hashes keep the old names (`hashed`), so a run
  of 0.7.0 resumes;
- the log `gemclean.log` (`imager_log`) and the marks in it (`IMAGER_WARNINGS`,
  `IMAGER_CYCLES`), which a gemclean binary of before still writes;
- `SNEL_GEMCLEAN_*`, now `SNEL_CLEAN_*` (`environment`);
- the command `gemclean` and `python -m snel.gemclean` (snel/gemclean.py), whose
  files are `gemclean-*` when `-name` is not given;
- the keyword arguments `gemclean_args` and `gemclean` (`old_keyword`), the functions, classes
  and constants with the old name in a module (`attribute`) and the methods
  of `mcp_tools.Tools` (`old_method`), with a warning; the MCP tools `gemclean`
  and `gemclean_options` (snel/mcp_server.py) and
  `snel._core.GemcleanPredictor`. The functions `snel._core.gemclean_*` have no
  old name;
- the options and variables of the scripts in examples/ (`imager_options`,
  `imager_setting`), with a warning.

tools/rename_to_snelkat.py and tools/rename_to_snelclean.py leave this file
alone. The Rust side is core/src/legacy.rs.
"""

from __future__ import annotations

import functools
import inspect
import os
import sys
import warnings
from pathlib import Path

RUN_SUFFIX, OLD_RUN_SUFFIX = ".snel-run", ".rang-run"
RECEIPT_SUFFIX, OLD_RECEIPT_SUFFIX = ".snel-receipt.json", ".rang-receipt.json"
RECEIPT_SUFFIXES = (RECEIPT_SUFFIX, OLD_RECEIPT_SUFFIX)
ORIGINAL, OLD_ORIGINAL = "snel_original", "rang_original"
OLD_PARTIAL = ".rang-partial"
OLD_AVERAGE_RECORD = "rang-average.json"
OLD_JOURNAL = "rang-writeback.json"
OLD_LEARNED_KEY = "rang.learned"

SCHEMAS = {
    "rang-config": "snel-config",
    "rang.archive": "snel.archive",
    "rang.learned/1": "snel.learned/1",
    "rang.line-qa": "snel.line-qa",
    "rang.mcp-job": "snel.mcp-job",
    "rang.msv4-flag-version": "snel.msv4-flag-version",
    "rang.receipt": "snel.receipt",
    "rang.receipt-index": "snel.receipt-index",
    "rang.replay": "snel.replay",
    "rang.report": "snel.report",
    "rang.run-state": "snel.run-state",
}
KEYS = {
    "rang_core": "snelkat",
    "rang_core_backend": "snelkat_core_backend",
    "rang_core_lib": "snelkat_core_lib",
    "rang_core_library": "snelkat_core_library",
    "rang_environment": "snel_environment",
    "rang_modules_imported": "snel_modules_imported",
    "rang_msv2": "snel_msv2",
    "rang_original_saved_now": "snel_original_saved_now",
    "rang_sim_lib": "snelkat_sim_lib",
}
KEYWORDS = {
    "SNEL_MODEL_SUBTRACTED": "RANG_MODEL_SUBTRACTED",
    "SNEL_UV_CONTSUB": "RANG_UV_CONTSUB",
}
LOCK_PREFIXES = ("RANG_HEAVY", "RANG_CHECKALL_LOCK")

IMAGER, OLD_IMAGER = "snelclean", "gemclean"
KEYS |= {OLD_IMAGER + end: IMAGER + end for end in ("", "_sha256", "_args")}
IMAGER_WARNINGS = tuple(f"warning: {name} " for name in (IMAGER, OLD_IMAGER))
IMAGER_CYCLES = tuple(f"{name} cycle " for name in (IMAGER, OLD_IMAGER))
IMAGER_LOG, OLD_IMAGER_LOG = f"{IMAGER}.log", f"{OLD_IMAGER}.log"
IMAGER_VARIABLES, OLD_IMAGER_VARIABLES = "SNEL_CLEAN_", "SNEL_GEMCLEAN_"
# The first release without the imager's old name.
IMAGER_UNTIL = "0.10.0"


def variable(name):
    """The present name of the environment variable `name`."""
    if name.startswith("RANG_") and not name.startswith(LOCK_PREFIXES):
        name = "SNEL_" + name[len("RANG_") :]
    if name.startswith(OLD_IMAGER_VARIABLES):
        name = IMAGER_VARIABLES + name[len(OLD_IMAGER_VARIABLES) :]
    return name


def old_variables(name):
    """The names `name` (`SNEL_*`) had before, the latest first."""
    if not name.startswith("SNEL_"):
        return ()
    old = ()
    if name.startswith(IMAGER_VARIABLES):
        name = OLD_IMAGER_VARIABLES + name[len(IMAGER_VARIABLES) :]
        old = (name,)
    return (*old, "RANG_" + name[len("SNEL_") :])


def old_variable(name):
    """The first name `name` (`SNEL_*`) had (`RANG_*`), or `name` itself."""
    return (name, *old_variables(name))[-1]


def environment(environ=None):
    """Give every `RANG_*` variable its `SNEL_*` name in `environ` (default
    `os.environ`) and every `SNEL_GEMCLEAN_*` its `SNEL_CLEAN_*` name, unless
    that is set, and warn once with the list. Called when the package is
    imported, before anything reads a variable; the old names stay set for
    child processes. Returns the old names taken over."""
    environ = os.environ if environ is None else environ
    taken = []
    for old in sorted(environ, reverse=True):  # SNEL_* before RANG_*
        new = variable(old)
        if new != old and new not in environ:
            environ[new] = environ[old]
            taken.append(old)
    taken.sort()
    imager = [name for name in taken if name.startswith(OLD_IMAGER_VARIABLES)]
    project = [name for name in taken if name not in imager]
    if imager:
        warnings.warn(
            f"{', '.join(imager)}: {OLD_IMAGER} is now {IMAGER}; set "
            f"{IMAGER_VARIABLES}* instead of {OLD_IMAGER_VARIABLES}* (the old names "
            f"stop working in {IMAGER_UNTIL})",
            FutureWarning,
            stacklevel=3,
        )
    if project:
        warnings.warn(
            f"{', '.join(project)}: rang is now snelkat; set SNEL_* instead of RANG_* "
            "(the old names stop working in 0.9.0)",
            FutureWarning,
            stacklevel=3,
        )
    return taken


def schema(name):
    """The present name of schema `name`."""
    return SCHEMAS.get(name, name) if isinstance(name, str) else name


def modern(record):
    """`record` (parsed JSON) with the present schema names and keys. A key
    that is there under both names keeps the present one's value."""
    if isinstance(record, list):
        return [modern(v) for v in record]
    if not isinstance(record, dict):
        return record
    out = {}
    for key, value in record.items():
        new = KEYS.get(key, key)
        if new != key and new in record:
            continue
        if new in ("schema", "format"):
            value = schema(value)
        elif new in ("imager", "tool") and value == OLD_IMAGER:
            value = IMAGER
        elif new == "snel_environment" and isinstance(value, dict):
            value = {variable(k): v for k, v in value.items()}
        out[new] = modern(value)
    return out


def existing(new, old):
    """The path `new`, or `old` when only that exists."""
    new, old = Path(new), Path(old)
    return old if old.exists() and not new.exists() else new


def configuration(raw):
    """(`raw`, a configuration as given, with the imager's present name in its
    `image` section; [errors]). Warns when the old name was there."""
    image = raw.get("image") if isinstance(raw, dict) else None
    if not isinstance(image, dict):
        return raw, []
    if OLD_IMAGER in image and IMAGER in image:
        text = f"the old name of image.{IMAGER}; give only one of the two"
        image = {k: v for k, v in image.items() if k != OLD_IMAGER}
        return {**raw, "image": image}, [(f"image.{OLD_IMAGER}", text)]
    old = [f"image.{OLD_IMAGER}"] if OLD_IMAGER in image else []
    old += ["image.imager"] if image.get("imager") == OLD_IMAGER else []
    if not old:
        return raw, []
    warnings.warn(
        f"{', '.join(old)}: {OLD_IMAGER} is now {IMAGER}; the old name stops working "
        f"in {IMAGER_UNTIL}",
        FutureWarning,
        stacklevel=3,
    )
    image = {(IMAGER if k == OLD_IMAGER else k): v for k, v in image.items()}
    if image.get("imager") == OLD_IMAGER:
        image["imager"] = IMAGER
    return {**raw, "image": image}, []


def hashed(part):
    """`part`, the sections of a configuration that a stage hash covers, with
    the imager's old name: the rename changes no hash."""
    if not isinstance(part.get("image"), dict):
        return part
    image = {(OLD_IMAGER if k == IMAGER else k): v for k, v in part["image"].items()}
    if image.get("imager") == IMAGER:
        image["imager"] = OLD_IMAGER
    return {**part, "image": image}


def _warn_name(old, new):
    warnings.warn(
        f"{old} is now {new}; the old name stops working in {IMAGER_UNTIL}",
        FutureWarning,
        stacklevel=3,
    )


def old_keyword(function):
    """`function`, whose argument with the imager's name (`snelclean_args`,
    `snelclean`) may also be given by its old name, with a warning."""
    (new,) = (p for p in inspect.signature(function).parameters if IMAGER in p)
    old = new.replace(IMAGER, OLD_IMAGER)

    @functools.wraps(function)
    def call(*args, **kwargs):
        if old in kwargs:
            if new in kwargs:
                raise TypeError(f"{old} is the old name of {new}; give only one")
            _warn_name(old, new)
            kwargs[new] = kwargs.pop(old)
        return function(*args, **kwargs)

    return call


def attribute(module, name):
    """The `__getattr__` of `module` (its `__name__`): what the imager's old
    name in `name` is called now, with a warning."""
    new = name
    for case in (str.lower, str.capitalize, str.upper):
        new = new.replace(case(OLD_IMAGER), case(IMAGER))
    found = vars(sys.modules[module])
    if new == name or new not in found:
        raise AttributeError(f"module {module!r} has no attribute {name!r}")
    _warn_name(f"{module}.{name}", new)
    return found[new]


def old_method(new):
    """The method `new` of a class under the imager's old name, with a
    warning: `gemclean = old_method("snelclean")`. It calls `new` by name, so a
    subclass that has its own is used."""
    old = new.replace(IMAGER, OLD_IMAGER)

    def call(self, *args, **kwargs):
        _warn_name(old, new)
        return getattr(self, new)(*args, **kwargs)

    call.__name__, call.__doc__ = old, f"The old name of `{new}`."
    return call


def imager_options(argv):
    """`argv` with the option `--gemclean` (or `--gemclean=X`) under its
    present name, with a warning."""
    old, new, out = f"--{OLD_IMAGER}", f"--{IMAGER}", []
    for arg in argv:
        name, equals, value = str(arg).partition("=")
        if name == old:
            _warn_name(old, new)
            arg = new + equals + value
        out.append(arg)
    return out


def imager_setting(name, default):
    """The environment variable `name`, else its value under the imager's old
    name (SNEL_ARMS_GEMCLEAN for SNEL_ARMS_SNELCLEAN) with a warning, else
    `default`."""
    old = name.replace(IMAGER.upper(), OLD_IMAGER.upper())
    if name not in os.environ and old in os.environ:
        _warn_name(old, name)
        return os.environ[old]
    return os.environ.get(name, default)


def imager_log(folder):
    """The imager's log in `folder`, under its present name or the old one."""
    return existing(Path(folder) / IMAGER_LOG, Path(folder) / OLD_IMAGER_LOG)


def run_dir(ms):
    """The default run directory of `ms`: `<ms>.snel-run`, or `<ms>.rang-run`
    when only that exists."""
    ms = Path(ms)
    return existing(
        ms.with_name(ms.name + RUN_SUFFIX), ms.with_name(ms.name + OLD_RUN_SUFFIX)
    )


def receipts(folder, stem="*"):
    """The receipts `<stem>.snel-receipt.json` in `folder`, and those written
    under the old name, sorted by name without the suffix (a pipeline receipt's
    name ends in its time)."""
    found = [
        (path.name[: -len(suffix)], path)
        for suffix in RECEIPT_SUFFIXES
        for path in Path(folder).glob(f"{stem}{suffix}")
    ]
    return [path for _, path in sorted(found)]


def version_alias(name):
    """The other name of the version that holds an MS's original flags or
    weights, or None for any other version."""
    return {ORIGINAL: OLD_ORIGINAL, OLD_ORIGINAL: ORIGINAL}.get(name)


def keyword_names(keyword):
    """The names MS keyword `keyword` may have been written under."""
    return tuple(filter(None, (keyword, KEYWORDS.get(keyword))))
