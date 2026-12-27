# SPDX-License-Identifier: MIT
"""`snel config from-caracal`: a snelkat configuration from a CARACal one
(issue #353).

    snel config from-caracal CARACAL.yml [-o CONFIG.yaml] [--ms MS]

Clean-room: CARACal is GPL-2.0, so nothing of its code is used. The key
names and the defaults below are facts of its configuration schema
(CARACal 1.1.4's `caracal/schema/*_schema.yml`, the newest on PyPI; the
comparison's 1.2.2 was not checked key by key, and its `polcal.set_model_pol`
mapping with `nrao_model` is read too); the mapping is snelkat's own, the one the gate configurations under
`research/results/{uhf-gate,sband-gate}/` were written by hand with.

What is mapped (`MAPPING` documents it key by key):

- `obsconf` into `fields` and `calibrate.refant`. Role selectors that are not
  FIELD names or ids (`all`, `longest`, `nearest`) need `--ms`: the roles are
  then read from the MS's scan intents (`STATE.OBS_MODE`), as CARACal's
  obsconf does (`roles_from_ms`).
- `prep.specweights` into `data.weights` (and `data.write_weights`).
- `flag` (and `flag__N`): Tricolour's `strategy` into `flag.strategy`, the
  workers' `field`s into `flag.fields`.
- `crosscal`: `uvrange`, `set_model`, `primary` and `secondary` (`order`,
  `solint`, `calmode`, `combine`, `b_fillgaps`, `apply`) into
  `calibrate.primary` and `calibrate.secondary`, and `apply.targets`.
- `polcal` into `calibrate.polcal`: strategy 1 (`xcal` angle, `fcal` leakage),
  and strategies 2 and 3 (both from `xcal`, with a known or an unknown model;
  issue #97).
- `selfcal`: the `img_*` keys into `image`, the rounds, gain types and
  solution intervals into `selfcal`.

CARACal runs CASA's gaincal and bandpass, so the solves get CASA's
pre-averaging (`calibrate.average_time`, `average_freq`,
`casa_phase_weights`).

Everything else is listed with a reason (`Converted.unmapped`), on stderr and
as comments at the top of the written file: CARACal works on split copies
(`transform`, `label_in`), snelkat in place on one MS; plots and reports have no
snelkat equivalent; a second pass after CARACal's autoflag step in the primary
order is not repeated (snelkat's `A` term is a secondary term).
"""

import argparse
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path

import yaml

# CARACal's defaults (1.1.4 schema) for the keys this module maps, used when
# a key is absent from an enabled worker.
DEFAULTS = {
    "obsconf": {
        "target": ["all"],
        "gcal": ["all"],
        "bpcal": ["longest"],
        "fcal": ["longest"],
        "xcal": ["longest"],
        "refant": "auto",
        "maxdist": 1000.0,
        "minbase": 150.0,
    },
    "prep": {"enable": False, "field": "calibrators"},
    "flag": {"enable": False, "field": "calibrators"},
    "crosscal": {
        "enable": True,
        "uvrange": ">50",
        "set_model": {
            "enable": True,
            "meerkat_skymodel": False,
            "meerkat_crystalball_skymodel": False,
        },
        "primary": {
            "order": "KGB",
            "calmode": ["a", "ap", "ap"],
            "solint": ["120s", "120s", "inf"],
            "combine": ["", "", "scan"],
            "b_solnorm": False,
            "b_fillgaps": 70,
        },
        "secondary": {
            "apply": "B",
            "order": "KGAF",
            "calmode": ["a", "ap", None, "ap"],
            "solint": ["120s", "inf", None, "120s"],
            "combine": ["", "", None, ""],
        },
        "apply_cal": {"applyto": ["bpcal", "gcal", "target"]},
    },
    "polcal": {
        "enable": True,
        "extendflags": False,
        "feed_angle_rotation": "",
        "uvrange": ">50",
        "pol_calib": "xcal",
        "leakage_calib": "fcal",
        "gain_solint": "inf",
        "time_solint": "inf",
        "applyto": ["xcal", "bpcal", "gcal", "target"],
    },
    "selfcal": {
        "enable": False,
        "minuvw_m": 0,
        "img_npix": 1800,
        "img_cell": 2.0,
        "img_weight": "briggs",
        "img_robust": 0.0,
        "img_niter": 1000000,
        "img_nmiter": 0,
        "img_gain": 0.1,
        "img_mgain": 0.9,
        "img_nchans": 3,
        "img_joinchans": True,
        "img_specfit_nrcoeff": 2,
        "img_stokes": "I",
        "img_multiscale": False,
        "img_multiscale_scales": "",
        "img_taper": "0.",
        "img_maxuv_l": 0.0,
        "cal_niter": 2,
        "cal_gain_cliplow": 0.5,
        "cal_gain_cliphigh": 2.0,
        "image": {
            "clean_cutoff": [0.5, 0.5],
            "cleanmask_method": ["wsclean", "wsclean"],
            "cleanmask_thr": [10.0, 6.0],
        },
        "img_breizorro_settings": {"boxsize": 50, "dilate": 0, "fill_holes": False},
        "calibrate": {
            "gain_matrix_type": ["GainDiagPhase", "GainDiag"],
            "gsols_timeslots": [1],
            "gsols_chan": [0],
        },
    },
}

# CARACal's flux calibrators that snelkat's setjy knows, with the standard
# CARACal's set_model uses for them (CASA setjy; PKS 0408-65 has no CASA
# standard, CARACal's own 2016 fit is snelkat's `caracal`).
SETJY = {
    "J1939-6342": "Stevens-Reynolds 2016",
    "PKS1934-638": "Stevens-Reynolds 2016",
    "1934-638": "Stevens-Reynolds 2016",
    "J0408-6545": "caracal",
    "PKS0408-65": "caracal",
}
NRAO_XCAL = {"J1331+3030": "3C286", "3C286": "3C286", "J0521+1638": "3C138"}
# CubiCal gain types of selfcal.calibrate.gain_matrix_type -> snelkat's terms.
GAIN_TYPES = {"GainDiagPhase": "Sp", "GainDiag": "Sa", "Fslope": "Sd"}
INTENTS = {
    "fcal": ("CALIBRATE_FLUX",),
    "bpcal": ("CALIBRATE_BANDPASS",),
    "gcal": ("CALIBRATE_AMPLI", "CALIBRATE_PHASE"),
    "xcal": ("CALIBRATE_POLARIZATION", "CALIBRATE_POL_ANGLE"),
    "target": ("TARGET",),
}
ROLES = ("fcal", "bpcal", "gcal", "xcal", "target")
CALIBRATORS = ["fcal", "bpcal", "gcal", "xcal"]

# Why a CARACal worker or key has no snelkat equivalent, by path prefix (the
# longest matching prefix wins). Worker instances (`flag__2`) share their
# worker's reasons.
REASONS = {
    "schema_version": "CARACal's own schema version",
    "general": "snelkat takes the MS and the run directory on the command line",
    "getdata": "snelkat takes the MS on the command line",
    "obsconf.obsinfo": "listobs and plots: run `snel listobs MS`",
    "transform": "snelkat works in place on one MS; a transform before the first "
    "flag with chan_avg or time_avg maps to `average` (snelkat flags first, then "
    "averages), other split copies have no snelkat equivalent",
    "inspect": "plots have no snelkat equivalent",
    "mask": "snelkat makes masks inside selfcal (selfcal.cleanmask_method)",
    "ddcal": "direction-dependent calibration is not in snelkat yet",
    "line": "the spectral-line chain is `snel line` (issue #192)",
    "mosaic": "mosaicking is not in snelkat yet",
    "label_in": "snelkat works in place on one MS; there are no labelled copies",
    "label_out": "snelkat works in place on one MS; there are no labelled copies",
    "label_cal": "snelkat names its tables by term (calibrate.*.terms[].name)",
    "report": "CARACal's report has no snelkat equivalent; snelkat writes receipts",
    "cabs": "CARACal's container settings",
    "rewind_flags": "snelkat saves a flag version before every writing stage and "
    "restores it on a rerun",
    "overwrite_flagvers": "snelkat saves a flag version before every writing stage",
    "plotgains": "plots have no snelkat equivalent",
    "summary": "CARACal's flag summary; snelkat's receipts count flags",
    "reuse_existing_gains": "snelkat skips a finished stage with an unchanged "
    "configuration",
    "reuse_existing_tables": "snelkat skips a finished stage with an unchanged "
    "configuration",
    "ncpu": "snelkat uses RAYON_NUM_THREADS or every core",
    "prep.manage_flags": "snelkat saves a flag version before every writing stage",
    "prep.fixuvw": "not in snelkat (CASA fixvis)",
    "prep.fixcalcoords": "not in snelkat",
    "prep.clearcal": "snelkat writes MODEL_DATA and CORRECTED_DATA as it needs them",
    "prep.specweights.mode": "only `uniform` maps (data.weights: uniform)",
    "flag.flag_rfi.flagger": "snelkat's flagger is the Tricolour port; "
    "an AOFlagger or tfcrop strategy does not translate",
    "flag.flag_rfi.aoflagger": "snelkat's flagger is the Tricolour port; "
    "an AOFlagger strategy does not translate",
    "flag.flag_rfi.tfcrop": "snelkat's flagger is the Tricolour port; "
    "`snel flagdata MS mode=tfcrop` runs tfcrop by hand",
    "flag.flag_rfi.tricolour.backend": "the Tricolour port has one backend",
    "flag.flag_rfi.tricolour.mode": "the Tricolour port has one mode",
    "flag.flag_rfi.tricolour.strat_narrow": "one strategy per run in snelkat",
    "flag.flag_rfi.col": "snelkat's flag.column; set it by hand if not DATA",
    "flag.calfields": "snelkat's flag.fields lists roles",
    "flag.flag_spw": "`snel flagdata MS mode=manual spw=...` before the "
    "run; snelkat's flag stage takes no channel ranges",
    "flag.flag_mask": "snelkat applies Tricolour's static masks "
    "(flag.static_masks: tricolour), not CARACal's rfimask",
    "flag.flag_antennas": "`snel flagdata MS mode=manual antenna=...`",
    "flag.flag_time": "`snel flagdata MS mode=manual timerange=...`",
    "flag.flag_scan": "data.scans selects scans; or `snel flagdata`",
    "flag.flag_quack": "`snel flagdata MS mode=quack`",
    "flag.flag_elevation": "`snel flagdata MS mode=elevation`",
    "flag.flag_shadow": "`snel flagdata MS mode=shadow`",
    "flag.flag_manual": "`snel flagdata MS mode=manual ...`",
    "flag.flag_autopowerspec": "not in snelkat",
    "flag.unflag": "snelkat's flag.write: replace starts from the strategy's flags",
    "flag.inspect": "plots have no snelkat equivalent",
    "crosscal.set_model.meerkat_skymodel": "CARACal's pks1934-638.lsm is not "
    "shipped with snelkat: set calibrate.model to {source: lsm, lsm: PATH}",
    "crosscal.set_model.meerkat_crystalball_skymodel": "CARACal's crystalball "
    "field model is not shipped with snelkat: set calibrate.model to "
    "{source: lsm, lsm: PATH}",
    "crosscal.set_model.meerkat_band": "snelkat's setjy evaluates the standard at "
    "every channel",
    "crosscal.set_model": "snelkat's calibrate.model",
    "crosscal.primary.flag": "the primary's autoflag step is not repeated; "
    "snelkat's A term is a secondary term",
    "crosscal.secondary.flag": "snelkat's A term flags with a Tricolour strategy "
    "(terms[].strategy), not CASA tfcrop",
    "crosscal.primary.b_smoothwindow": "not in snelkat",
    "crosscal.primary.scanselection": "a term's scan key",
    "crosscal.primary.spw_k": "not in snelkat",
    "crosscal.primary.spw_g": "not in snelkat",
    "crosscal.secondary.b_solnorm": "the secondary solves no B",
    "crosscal.secondary.b_fillgaps": "the secondary solves no B",
    "crosscal.secondary.b_smoothwindow": "the secondary solves no B",
    "crosscal.secondary.scanselection": "a term's scan key",
    "crosscal.secondary.spw_k": "not in snelkat",
    "crosscal.secondary.spw_g": "not in snelkat",
    "crosscal.secondary.image": "snelkat images the secondary only through image.fields",
    "crosscal.apply_cal.calmode": "snelkat's apply.applymode is calflag",
    "polcal.otfcal": "snelkat pre-applies the crosscal tables by name",
    "polcal.set_model_leakage": "the leakage calibrator's model is calibrate.model",
    "polcal.freqsel": "not in snelkat",
    "polcal.set_model_pol": "snelkat's calibrate.polcal.model is the NRAO model "
    "(source: nrao) or pb2013",
    "selfcal.calibrate_with": "snelkat's selfcal solves with its own QuartiCal port",
    "selfcal.spwid": "snelkat images data description 0",
    "selfcal.img_padding": "GeMClean's padding is fixed",
    "selfcal.img_mfs_weighting": "not in snelkat",
    "selfcal.img_transuv_l": "snelkat's image.taper_tukey is in wavelengths, not a "
    "fraction; set it by hand",
    "selfcal.img_cleanborder": "not in snelkat",
    "selfcal.img_channelrange": "not in snelkat",
    "selfcal.img_nrdeconvsubimg": "not in snelkat",
    "selfcal.img_nwlayers_factor": "GeMClean chooses its w-layers",
    "selfcal.img_sofia_settings": "SoFiA masks are not in snelkat",
    "selfcal.start_iter": "snelkat's selfcal starts at round 1",
    "selfcal.cal_timeslots_chunk": "snelkat chunks by data.memory_limit_gb",
    "selfcal.cal_model_mode": "snelkat's selfcal predicts the image's model",
    "selfcal.cal_bjones": "not in snelkat's selfcal",
    "selfcal.cal_cubical": "snelkat's selfcal is not CubiCal; its flagging is "
    "selfcal.solver_flags",
    "selfcal.cal_meqtrees": "not in snelkat",
    "selfcal.aimfast": "not in snelkat",
    "selfcal.image.col": "snelkat's selfcal.input_column and output_column",
    "selfcal.image.cleanmask_localrms": "not in snelkat",
    "selfcal.image.cleanmask_localrms_window": "not in snelkat",
    "selfcal.image.ncpu_img": "snelkat's image.threads",
    "selfcal.image.absmem": "snelkat's data.memory_limit_gb",
    "selfcal.image.nr_parallel_grid": "not in snelkat",
    "selfcal.image.use_wgridder": "GeMClean always grids with the wgridder",
    "selfcal.extract_sources": "not in snelkat",
    "selfcal.calibrate.model": "snelkat's selfcal solves against the round's model",
    "selfcal.calibrate.output_data": "snelkat's selfcal.output_column",
    "selfcal.calibrate.bsols_timeslots": "not in snelkat's selfcal",
    "selfcal.calibrate.bsols_chan": "not in snelkat's selfcal",
    "selfcal.calibrate.gasols_timeslots": "not in snelkat's selfcal",
    "selfcal.calibrate.gasols_chan": "not in snelkat's selfcal",
    "selfcal.restore_model": "not in snelkat",
    "selfcal.flagging_summary": "snelkat's receipts count flags",
    "selfcal.transfer_apply_gains": "snelkat works in place on one MS",
    "selfcal.transfer_model": "snelkat works in place on one MS",
}


class _Dumper(yaml.SafeDumper):
    """Mappings in block style, lists of scalars in flow style."""


def _represent_list(dumper, data):
    flow = all(not isinstance(v, (dict, list)) for v in data)
    return dumper.represent_sequence("tag:yaml.org,2002:seq", data, flow_style=flow)


_Dumper.add_representer(list, _represent_list)


class CaracalError(ValueError):
    """The input is not a CARACal configuration snelkat can read."""


@dataclass
class Converted:
    config: dict
    unmapped: list = field(default_factory=list)  # [(path, reason)]
    notes: list = field(default_factory=list)  # [text]: choices the mapping made

    def yaml(self, source=None):
        """The configuration as YAML, the unmapped keys and notes as comments."""
        head = ["# snelkat configuration converted from a CARACal one"]
        if source:
            head[0] += f" ({Path(source).name})"
        head[0] += " by `snel config from-caracal` (issue #353)."
        head.append("# Check it: snel config check CONFIG.yaml MS")
        if self.notes:
            head.append("#")
            head.append("# Choices the conversion made:")
            head += [f"# - {n}" for n in self.notes]
        if self.unmapped:
            head.append("#")
            head.append("# CARACal keys not mapped:")
            head += [f"# - {p}: {r}" for p, r in self.unmapped]
        body = yaml.dump(self.config, Dumper=_Dumper, sort_keys=False, width=88)
        return "\n".join(head) + "\n" + body


def _worker(caracal, name):
    """CARACal worker `name` with its defaults filled in (a deep merge)."""
    return _merge(DEFAULTS.get(name, {}), caracal.get(name) or {})


def _merge(default, given):
    out = dict(default)
    for k, v in given.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def _list(value):
    if value is None:
        return []
    if isinstance(value, str):
        return [v.strip() for v in value.split(",") if v.strip()]
    if isinstance(value, (list, tuple)):
        return list(value)
    return [value]


def _enabled(block):
    if isinstance(block, dict):
        return bool(block.get("enable", False))
    return bool(block)


def _solint(value):
    if value is None:
        return "inf"
    text = str(value).strip()
    return text if text else "inf"


def _is_selector(value):
    return isinstance(value, str) and value.lower() in ("all", "longest", "nearest")


def roles_from_ms(ms):
    """{role: [field names]} by CARACal's obsconf rule on scan intents:
    `all` takes every field with the role's intent, `longest` the one
    observed longest, `nearest` (gcal) the one nearest the first target.
    Returns ({role: {"all": [...], "longest": [...], "nearest": [...]}})."""
    from . import listobs

    record = listobs.summary(ms)
    states = list(record.get("states", []))
    names, directions = {}, {}
    for k, v in record.items():
        if k.startswith("field_"):
            fid = int(k.split("_", 1)[1])
            names[fid] = v["name"]
            d = v["direction"]
            directions[fid] = (d["m0"]["value"], d["m1"]["value"])
    seconds, intents = {}, {}
    for k, v in record.items():
        if not k.startswith("scan_"):
            continue
        for sub in v.values():
            fid = int(sub["FieldId"])
            seconds[fid] = seconds.get(fid, 0.0) + 86400.0 * (
                sub["EndTime"] - sub["BeginTime"]
            )
            sid = int(sub.get("StateId", -1))
            if 0 <= sid < len(states):
                intents.setdefault(fid, set()).update(
                    i.strip() for i in str(states[sid]).split(",")
                )
    out = {}
    for role, wanted in INTENTS.items():
        ids = sorted(
            f
            for f in names
            if any(any(i.startswith(w) for w in wanted) for i in intents.get(f, ()))
        )
        longest = [max(ids, key=lambda f: (seconds.get(f, 0.0), -f))] if ids else []
        out[role] = {
            "all": [names[f] for f in ids],
            "longest": [names[f] for f in longest],
            "ids": ids,
        }
    targets = out["target"]["ids"]
    if targets and out["gcal"]["ids"]:
        ra0, dec0 = directions[targets[0]]

        def separation(f):
            ra, dec = directions[f]
            c = math.sin(dec0) * math.sin(dec) + math.cos(dec0) * math.cos(
                dec
            ) * math.cos(ra - ra0)
            return math.acos(max(-1.0, min(1.0, c)))

        out["gcal"]["nearest"] = [names[min(out["gcal"]["ids"], key=separation)]]
    for value in out.values():
        value.setdefault("nearest", value["longest"])
    return out


class _Reader:
    """Reads a CARACal configuration, recording which keys it consumed."""

    def __init__(self, caracal):
        self.raw = caracal
        self.used = set()

    def use(self, *paths):
        self.used.update(paths)


def convert(caracal, ms=None):
    """A `Converted` from CARACal configuration `caracal` (a dict)."""
    if not isinstance(caracal, dict):
        raise CaracalError("not a CARACal configuration: the YAML is not a mapping")
    known = {"obsconf", "crosscal", "flag", "selfcal", "polcal", "transform"}
    if not any(k.split("__")[0] in known for k in caracal):
        raise CaracalError(
            "not a CARACal configuration: none of the workers obsconf, "
            "transform, flag, crosscal, polcal or selfcal"
        )
    r = _Reader(caracal)
    out = Converted(config={"schema": "snel-config", "version": 1})
    cfg = out.config

    # obsconf -> fields
    ob = _worker(caracal, "obsconf")
    r.use(*(f"obsconf.{k}" for k in (*ROLES, "refant", "maxdist", "minbase")))
    detected = roles_from_ms(ms) if ms is not None else None
    fields = {}
    for role in ROLES:
        values = _list(ob[role])
        if (
            role == "bpcal"
            and "bpcal" not in (caracal.get("obsconf") or {})
            and not any(_is_selector(v) for v in _list(ob["fcal"]))
        ):
            continue  # snelkat's bpcal defaults to the fcal fields
        picked = []
        for v in values:
            if _is_selector(v):
                if detected is None:
                    out.notes.append(
                        f"fields.{role}: CARACal's {v!r} needs the MS's scan "
                        "intents; pass --ms MS, or name the fields"
                    )
                    if role == "fcal" and v.lower() == "all":
                        out.notes.append(
                            "fields.fcal: with more than one primary field, name them "
                            "in obsconf.fcal or pass --ms MS and translate again: the "
                            "calibration tables are applied differently then (issue #720)"
                        )
                    continue
                picked += [n for n in detected[role][v.lower()] if n not in picked]
            else:
                picked.append(int(v) if isinstance(v, int) else str(v))
        if detected is not None and any(_is_selector(v) for v in values):
            out.notes.append(
                f"fields.{role}: {', '.join(map(str, picked)) or 'none'} "
                f"(CARACal's {', '.join(map(str, values))} on the MS's intents)"
            )
        fields[role] = picked
    cfg["fields"] = fields

    # prep -> data
    preps = [k for k in caracal if k.split("__")[0] == "prep"]
    for name in preps:
        prep = _worker(caracal, name) if name == "prep" else caracal[name] or {}
        r.use(f"{name}.enable", f"{name}.field")
        sw = prep.get("specweights") or {}
        if _enabled(prep) and _enabled(sw):
            r.use(f"{name}.specweights.enable")
            if sw.get("mode", "uniform") == "uniform":
                r.use(f"{name}.specweights.mode")
                cfg.setdefault("data", {})["weights"] = "uniform"
        elif not _enabled(sw):
            r.use(f"{name}.specweights")

    # flag -> flag
    strategies, flag_fields = [], []
    for name in [k for k in caracal if k.split("__")[0] == "flag"]:
        fl = _worker(caracal, name) if name == "flag" else caracal[name] or {}
        r.use(f"{name}.enable")
        if not _enabled(fl):
            continue
        r.use(f"{name}.field")
        rfi = fl.get("flag_rfi") or {}
        for sub, block in fl.items():
            if sub.startswith("flag_") and not _enabled(block):
                r.use(f"{name}.{sub}")  # disabled steps need no translation
        if _enabled(fl.get("flag_autocorr")):
            r.use(f"{name}.flag_autocorr")
            out.notes.append("flag_autocorr: snelkat always flags autocorrelations")
        if _enabled(rfi):
            r.use(f"{name}.flag_rfi.enable")
            flagger = rfi.get("flagger", "aoflagger")
            if flagger == "tricolour":
                r.use(f"{name}.flag_rfi.flagger")
                strategy = (rfi.get("tricolour") or {}).get(
                    "strategy", "mk_rfi_flagging_calibrator_fields_firstpass.yaml"
                )
                r.use(f"{name}.flag_rfi.tricolour.strategy")
                if strategy not in strategies:
                    strategies.append(strategy)
                where = str(fl.get("field", "calibrators"))
                roles = CALIBRATORS if where == "calibrators" else _list(where)
                flag_fields += [f for f in roles if f not in flag_fields]
    if strategies:
        cfg["flag"] = {"strategy": strategies[0]}
        if set(flag_fields) >= {*CALIBRATORS, "target"}:
            pass  # flag.fields' default, all
        elif flag_fields:
            cfg["flag"]["fields"] = flag_fields
        if len(strategies) > 1:
            out.notes.append(
                "flag: snelkat runs one Tricolour strategy; "
                f"{strategies[0]} is used, not {', '.join(strategies[1:])}"
            )

    # transform before the first flag -> average (#399 follow-on,
    # research/flag-then-average-399.md): CARACal then flags the averaged
    # copy; snelkat flags the MS first and averages after, on purpose.
    order = list(caracal)
    first_flag = next(
        (i for i, k in enumerate(order) if k.split("__")[0] == "flag"), len(order)
    )
    for name in order[:first_flag]:
        if name.split("__")[0] != "transform":
            continue
        tr = caracal[name] or {}
        sf = tr.get("split_field") or {}
        if not (_enabled(tr) and _enabled(sf)):
            continue
        chanbin = _chan_avg(sf.get("chan_avg"))
        timebin = _time_avg(sf.get("time_avg"))
        if chanbin > 1 or timebin > 0:
            r.use(f"{name}.split_field.chan_avg", f"{name}.split_field.time_avg")
            cfg["average"] = {"chanbin": chanbin, "timebin": timebin}
            out.notes.append(
                f"average: {name} averages before CARACal flags; snelkat flags the "
                "MS at its own resolution first and averages after "
                "(research/flag-then-average-399.md)"
            )
            break

    # crosscal -> calibrate, apply
    cc = _worker(caracal, "crosscal")
    r.use("crosscal.enable")
    pol = _worker(caracal, "polcal")
    pol_on = "polcal" in caracal and _enabled(pol)
    # Issue #97: a polcal worker that would be left out is refused, as one
    # with another strategy is (`_polcal`).
    for name in caracal:
        if name == "polcal" or name.split("__")[0] != "polcal":
            continue
        if _enabled(_merge(DEFAULTS["polcal"], caracal[name] or {})):
            raise CaracalError(
                f"{name}: only one polcal worker, named polcal, is translated. Rename "
                f"it, or set {name}.enable: false to translate the other workers"
            )
    if pol_on and not _enabled(cc):
        raise CaracalError(
            "polcal: enabled while crosscal is not, so CARACal takes the crosscal "
            "tables of an earlier run, which this translation cannot do. Set "
            "polcal.enable: false to translate the other workers"
        )
    if _enabled(cc):
        cal = cfg.setdefault("calibrate", {})
        model = _model(cc, fields, out, r)
        if model:
            cal["model"] = model
        refant = ob["refant"]
        if isinstance(refant, str) and refant.isdigit():
            refant = int(refant)
        cal["refant"] = refant
        for key, snel_key in (
            ("maxdist", "refant_maxdist"),
            ("minbase", "refant_minbase"),
        ):
            if float(ob[key]) != float(DEFAULTS["obsconf"][key]):
                cal[snel_key] = float(ob[key])
        r.use("crosscal.uvrange")
        cal["uvrange"] = str(cc["uvrange"])
        cal["average_time"] = True
        cal["average_freq"] = True
        cal["casa_phase_weights"] = True
        out.notes.append(
            "calibrate.average_time, average_freq, casa_phase_weights: CASA's "
            "pre-averaging, as CARACal's gaincal and bandpass"
        )
        primary = _primary(cc["primary"], out, r)
        secondary = _secondary(cc["secondary"], primary, out, r)
        _check_fields(fields, primary, secondary, out)
        cal["primary"] = {"field": ["fcal"], "terms": primary}
        cal["secondary"] = {"field": ["gcal"], "terms": secondary}
        polterms = []
        if pol_on:
            cal["polcal"], polterms = _polcal(pol, fields, primary, secondary, out, r)
        r.use("crosscal.apply_cal.applyto", "polcal.applyto", "polcal.apply_pcal")
        cfg["apply"] = _apply(fields, primary, secondary, polterms)

    # selfcal -> image, selfcal
    sc = _worker(caracal, "selfcal")
    r.use("selfcal.enable")
    stages = ["flag"] if "flag" in cfg else []
    if "calibrate" in cfg:
        stages += ["calibrate", "apply"]
    if _enabled(sc):
        cfg["image"], cfg["selfcal"] = _selfcal(sc, out, r)
        stages += ["selfcal"]
    cfg["run"] = {"stages": stages}

    out.unmapped = _unmapped(caracal, r.used)
    out.notes = list(dict.fromkeys(out.notes))
    return out


def _chan_avg(value):
    """CARACal's split_field.chan_avg: '', 0 and 1 are no averaging."""
    if value in (None, ""):
        return 1
    try:
        return max(1, int(value))
    except (TypeError, ValueError):
        raise CaracalError(
            f"transform split_field.chan_avg {value!r}: a whole number"
        ) from None


def _time_avg(value):
    """CARACal's split_field.time_avg in seconds: '' and '0s' are none."""
    text = str(value if value is not None else "").strip().lower()
    if text in ("", "0", "0s"):
        return 0.0
    try:
        return float(text.removesuffix("s"))
    except ValueError:
        raise CaracalError(
            f"transform split_field.time_avg {value!r}: seconds, such as '8s'"
        ) from None


def _model(cc, fields, out, r):
    sm = cc["set_model"]
    r.use("crosscal.set_model.enable")
    if not _enabled(sm):
        out.notes.append("calibrate.model: CARACal's set_model is off; unity")
        return None
    fcal = [f for f in fields.get("fcal", []) if isinstance(f, str)]
    standard = next((SETJY[f] for f in fcal if f in SETJY), "Stevens-Reynolds 2016")
    keys = ("meerkat_skymodel", "meerkat_crystalball_skymodel")
    sky = [k for k in keys if sm.get(k)]
    r.use(*(f"crosscal.set_model.{k}" for k in keys if not sm.get(k)))
    if sky:
        out.notes.append(
            f"calibrate.model: CARACal's {sky[0]} is a sky model file snelkat does "
            f"not ship; setjy {standard} instead (set source: lsm and its path "
            "for the same model)"
        )
    return {"source": "setjy", "standard": standard}


def _terms_of(block, kind, r):
    order = str(block["order"]).strip()
    lists = {k: _list(block.get(k)) for k in ("calmode", "solint", "combine")}
    r.use(*(f"crosscal.{kind}.{k}" for k in ("order", "calmode", "solint", "combine")))
    rows = []
    for i, letter in enumerate(order):
        row = {"type": letter}
        for k, values in lists.items():
            v = values[i] if i < len(values) else None
            row[k] = None if v in (None, "None", "null") else str(v)
        rows.append(row)
    return order, rows


def _primary(block, out, r):
    order, rows = _terms_of(block, "primary", r)
    if "A" in order:
        cut = order.index("A")
        if order[cut + 1 :]:
            out.notes.append(
                f"calibrate.primary: CARACal's order {order} solves again after "
                f"its autoflag step; snelkat solves {order[:cut]} once (its A term "
                "is a secondary term)"
            )
        rows = rows[:cut]
    terms, names = [], []
    for row in rows:
        t = row["type"]
        if t not in "KGB" or t in names:
            out.notes.append(f"calibrate.primary: CARACal's {t} term is not mapped")
            continue
        term = {"type": t, "name": t, "solint": _solint(row["solint"])}
        if t == "G" and row["calmode"]:
            term["calmode"] = row["calmode"]
        if row["combine"]:
            term["combine"] = row["combine"]
        if t == "B":
            r.use("crosscal.primary.b_fillgaps", "crosscal.primary.b_solnorm")
            if block.get("b_fillgaps"):
                term["fillgaps"] = int(block["b_fillgaps"])
            if block.get("b_solnorm"):
                term["solnorm"] = True
        if names:
            term["preapply"] = list(names)
            term["interp"] = ["linear"] * len(names)
        terms.append(term)
        names.append(t)
    return terms


def _secondary(block, primary, out, r):
    _, rows = _terms_of(block, "secondary", r)
    r.use("crosscal.secondary.apply")
    have = [t["name"] for t in primary]
    apply = str(block.get("apply") or "")
    # Issue #720: the gains are solved behind the tables applied beside them,
    # the primary's K and B, so nothing is corrected twice. The primary's G is
    # never in front: the gains solved here take its place.
    pre = [name for name in have if name != "G"]
    # What CARACal does was read from GPL source (CARACal 1.2.2,
    # workers/crosscal_worker.py); nothing was copied from it.
    solved = {row["type"] for row in rows}
    if "F" in solved and "G" not in have:
        raise CaracalError(
            "crosscal.secondary.order: F takes the flux scale from the primary's G, and "
            "crosscal.primary.order has no G. Put G in it, with its entries in calmode, "
            "solint and combine, or take F out (issue #720)"
        )
    for name in pre:
        if name not in apply and name not in solved:
            out.notes.append(
                f"calibrate.secondary: crosscal.secondary.apply is {apply!r}, without "
                f"the primary's {name}. CARACal then leaves {name} out for the gain "
                f"calibrator and the targets; snelkat solves the gains behind {name} "
                "and applies both (issue #720)"
            )
    if "B" in pre and "B" in solved:
        out.notes.append(
            "calibrate.secondary: CARACal's B on the gain calibrator is not "
            "solved; snelkat pre-applies the primary's B"
        )
    if "G" in have and not solved & {"G", "F"}:
        out.notes.append(
            f"calibrate.secondary: CARACal's order {block['order']!r} solves no gains "
            "on the gain calibrator; the primary's G is applied to it and to the "
            "targets, which CARACal does only with G in crosscal.secondary.apply "
            "(issue #720)"
        )
    also = "" if "G" in have else " and G in crosscal.primary.order"
    if "F" not in solved and any(
        row["type"] == "G" and "a" in (row["calmode"] or "ap") for row in rows
    ):
        out.notes.append(
            f"calibrate.secondary: CARACal's order {block['order']!r} has G but no F, so "
            "nothing carries the flux scale over: the targets' fluxes are in units of "
            "the gain calibrator's, as in CARACal. For Jy, put F in "
            f"crosscal.secondary.order{also} and translate again (issue #720)"
        )
    terms, seen_a = [], False
    for row in rows:
        t = row["type"]
        if t == "K":
            out.notes.append(
                "calibrate.secondary: CARACal's K on the gain calibrator is not "
                "solved; "
                + (
                    "snelkat pre-applies the primary's K"
                    if "K" in have
                    else "the primary has no K either, so no delays are solved. Put K "
                    "in crosscal.primary.order for them (issue #720)"
                )
            )
            continue
        if t == "G":
            if any(x["type"] == "G" for x in terms):
                continue
            term = {"type": "G", "name": "Gsec", "solint": _solint(row["solint"])}
            term["calmode"] = row["calmode"] or "ap"
        elif t == "A":
            if seen_a:
                continue
            seen_a = True
            terms.append({"type": "A", "name": "Asec"})
            continue
        elif t == "F":
            term = {"type": "F", "name": "F", "solint": _solint(row["solint"])}
            term["calmode"] = row["calmode"] or "ap"
            term["smodel"] = [1, 0, 0, 0]
        else:
            out.notes.append(f"calibrate.secondary: CARACal's {t} term is not mapped")
            continue
        if row["combine"]:
            term["combine"] = row["combine"]
        if pre:
            term["preapply"] = list(pre)
            term["interp"] = ["linear"] * len(pre)
        terms.append(term)
    _check_amplitudes(primary, terms)
    return terms


def _gains(secondary):
    """The secondary's term whose gains are applied: F, else G, else None."""
    terms = {t["type"]: t for t in secondary}
    return terms.get("F") or terms.get("G")


def _check_amplitudes(primary, secondary):
    """Issue #720: refuse gains with phases only in the place of a G that holds the
    antennas' amplitudes, which nothing would correct then."""
    gains = _gains(secondary)
    if not gains or "a" in gains["calmode"]:
        return
    for term in primary:
        if term["type"] == "B":
            return  # the first of G and B holds the amplitudes
        if term["type"] == "G" and "a" in term.get("calmode", "ap"):
            break
    else:
        gsec = next((t for t in secondary if t["type"] == "G"), gains)
        if "a" not in gsec["calmode"]:
            return
    raise CaracalError(
        f"crosscal.secondary.calmode: {gains['type']} solves phases only, and its gains "
        "replace a G that was solved for the antennas' amplitudes, so nothing would "
        f"correct those. Give {gains['type']} calmode ap; or, for a secondary with "
        "phases only, give every G calmode p, with B in crosscal.primary.order for the "
        "amplitudes (issue #720)"
    )


def _named(fields, role):
    """The different fields named for `role`."""
    return list(dict.fromkeys(fields.get(role) or []))


def _check_fields(fields, primary, secondary, out):
    """Issue #720: with several primary fields, refuse what no choice of
    `gainfield` applies as it was solved. A solve pre-applies a table's rows of the
    field that it solves, or of every field, in time, when the table has none."""
    fcal, gcal = _named(fields, "fcal"), _named(fields, "gcal")
    gains = _gains(secondary)
    front = any(t["name"] != "G" for t in primary)  # K or B
    if len(fcal) < 2 or not gains or not front:
        return

    def refuse(text):
        raise CaracalError(f"obsconf: with several primary fields, {text} (issue #720)")

    if len({type(f) for f in (*fcal, *gcal, *_named(fields, "xcal"))}) > 1:
        refuse("give every calibrator by name or every one by number, not some of each")
    if len(gcal) > 1 and set(gcal) & set(fcal):
        refuse(
            "a primary field that is also one of several gain calibrators has gains "
            "solved on its own K and B and the others on those of all the fields, "
            "which the targets cannot both get. Name one fcal or one gcal"
        )
    if len(gcal) > 1 and gains["type"] == "F":
        refuse(
            "the F table also holds their gains, which a target near one of them would "
            "take, with the K and B of all the fields. Name one fcal or one gcal"
        )
    if not set(gcal) & set(fcal):
        out.notes.append(
            "apply.targets: with several primary fields, their K and B are interpolated "
            "in time between the fields for the gain calibrator and the targets, as "
            "the gains were solved. For those of one field, name one fcal (issue #720)"
        )


def _polcal(pol, fields, primary, secondary, out, r):
    r.use(
        "polcal.enable",
        "polcal.extendflags",
        "polcal.feed_angle_rotation",
        "polcal.uvrange",
        "polcal.pol_calib",
        "polcal.leakage_calib",
        "polcal.gain_solint",
        "polcal.time_solint",
    )
    calibs = (pol["pol_calib"], pol["leakage_calib"])
    if calibs[0] in ("none", None) or (
        calibs[0] == calibs[1] and calibs != ("xcal", "xcal")
    ):
        # Issue #97: another calibration is not written as one that maps.
        raise CaracalError(
            "polcal: CARACal's strategies with pol_calib xcal and leakage_calib fcal or "
            f"xcal are translated; this file has pol_calib {calibs[0]} and "
            f"leakage_calib {calibs[1]}. Set polcal.enable: false to translate the "
            "other workers, and write calibrate.polcal by hand "
            "(docs/howto/calibrate.md, a polarisation calibrator with an unknown "
            "model)"
        )
    own = calibs == ("xcal", "xcal")
    if not own and calibs != ("xcal", "fcal"):
        out.notes.append(
            "calibrate.polcal: only CARACal's xcal-angle, fcal-leakage strategy "
            f"maps; this file has pol_calib {pol['pol_calib']}, leakage_calib "
            f"{pol['leakage_calib']}, written as the mapped strategy"
        )
    smp = pol.get("set_model_pol", True)
    known = _enabled(smp)
    if known and (not isinstance(smp, dict) or smp.get("nrao_model", True)):
        r.use("polcal.set_model_pol")
    xcal = [f for f in fields.get("xcal", []) if isinstance(f, str)]
    name = next((NRAO_XCAL[f] for f in xcal if f in NRAO_XCAL), None)
    model = {"source": "nrao", "name": name} if name else {"source": "nrao"}
    if own and not known:
        r.use("polcal.set_model_pol")
        model = {"source": "column"}  # the terms bring their own
    section = {"field": ["xcal"], "model": model}
    rot = pol.get("feed_angle_rotation")
    if rot not in (None, ""):
        rot = float(rot)
        section["feed_angle_rotation"] = int(rot) if rot.is_integer() else rot
    if pol.get("extendflags"):
        section["extendflags"] = True
    g = _solint(pol["gain_solint"])
    t = _solint(pol["time_solint"])
    if own:
        if _pooled(fields, secondary) and set(_named(fields, "fcal")) & set(
            _named(fields, "xcal")
        ):
            raise CaracalError(
                "obsconf: with several primary fields and one of them as xcal, its own K "
                "and B are used for its solves and those of all the fields for the "
                "gains. Name one fcal, or an xcal that is not a primary field "
                "(issue #720)"
            )
        base, gainfield, lin = _target_tables(fields, primary, secondary)
        terms = _from_xcal(known, base, lin, g, t, out)
    else:
        base = [x["name"] for x in primary]
        # Issue #714: with several primary fields CARACal's translation has
        # always interpolated their gains in time; said, not changed.
        gainfield = ["all" if n == "G" else "" for n in base]
        if "G" not in base or _one_field(fields, "fcal") != "nearest":
            gainfield = []
        else:
            out.notes.append(
                "calibrate.polcal: with several primary fields, gainfield: all "
                "interpolates their gains in time between the fields for the "
                "polarised calibrator, in its solves and in apply. Where the "
                "phases of the fields differ, put nearest or a field's name there, in "
                "both places (issue #714)"
            )
        lin = ["linear"] * len(base)
        terms = _angle_and_leakage(base, lin, g, t)
    for term in terms:
        if gainfield and (own or term["type"] != "Df"):
            more = len(term["preapply"]) - len(base)
            term["gainfield"] = [*gainfield, *[""] * more]
        if str(pol["uvrange"]) != str(_cal_uvrange(r)):
            term["uvrange"] = str(pol["uvrange"])
    section["terms"] = terms
    return section, terms


def _angle_and_leakage(base, lin, g, t):
    """Strategy 1's terms: the X-Y phase from xcal, the leakages from fcal."""
    return [
        {"type": "Gpol", "name": "Gpol", "solint": g, "calmode": "p", "parang": True,
         "preapply": list(base), "interp": list(lin)},
        {"type": "KCROSS", "name": "Kcross", "solint": t, "parang": True,
         "preapply": [*base, "Gpol"], "interp": [*lin, "linear"]},
        {"type": "Xf", "name": "Xf", "solint": t, "combine": "scan", "parang": True,
         "preapply": [*base, "Gpol", "Kcross"], "interp": [*lin, "linear", "nearest"]},
        {"type": "Df", "name": "Df", "field": ["fcal"], "solint": t, "combine": "scan",
         "parang": True, "clip": [-0.6, 0.6],
         "preapply": [*base, "Kcross", "Xf"], "interp": [*lin, "nearest", "nearest"]},
    ]  # fmt: skip


def _from_xcal(known, base, lin, g, t, out):
    """The terms of strategies 2 (`known` model) and 3, both from xcal (issue
    #97, research/polcal-target-97.md section 1). `base`: the crosscal tables
    CARACal applies to xcal."""
    dflls = {"type": "Df", "poltype": "Dflls", "reference": "none", "solint": t,
             "combine": "scan", "clip": [-0.9, 0.9]}  # fmt: skip
    near = ["linear", "nearest", "nearest"]
    out.notes.append(
        "calibrate.polcal: CARACal's tfcrop pass over the cross-hand phase table and "
        "its calwt on xcal's own gains are not repeated"
    )
    if known:
        return [
            {"type": "Gpol", "name": "Gpol", "solint": g, "calmode": "ap",
             "parang": True, "preapply": list(base), "interp": list(lin)},
            {"type": "KCROSS", "name": "Kcross", "solint": t, "parang": True,
             "preapply": [*base, "Gpol"], "interp": [*lin, "linear"]},
            {"type": "Xf", "name": "Xf", "solint": t, "combine": "scan",
             "preapply": [*base, "Gpol", "Kcross"], "interp": [*lin, *near[:2]]},
            {**dflls, "name": "Df", "preapply": [*base, "Gpol", "Kcross", "Xf"],
             "interp": [*lin, *near]},
        ]  # fmt: skip
    out.notes.append(
        "calibrate.polcal: the term Gxyphase is not CARACal's. CARACal solves the "
        "X/Y amplitudes for the other fields (Gxyamp) on xcal averaged over all its "
        "scans, which loses amplitude where the gain phases differ between the scans. "
        "Gxyphase takes those phases out first. For CARACal's own table, take it "
        "out of Gxyamp's preapply, and the last entry out of Gxyamp's interp and "
        "gainfield (research/polcal-target-97.md)"
    )
    strict = {"refantmode": "strict"}
    unit = [1.0, 0.0, 0.0, 0.0]
    pol = [*base, "Kcross", "Xf", "Df"]
    qu = {"qu_from": "Xf", "parang": True}
    return [
        {"type": "Gpol", "name": "Gpol1", "solint": g, "calmode": "ap",
         "parang": False, **strict, "smodel": unit, "preapply": list(base),
         "interp": list(lin)},
        {"type": "KCROSS", "name": "Kcross", "solint": t, "scan_from": "Gpol1",
         "parang": False, **strict, "smodel": [1.0, 0.0, 1.0, 0.0],
         "preapply": [*base, "Gpol1"], "interp": [*lin, "linear"]},
        {"type": "Xf", "name": "Xf", "poltype": "Xfparang+QU", "solint": t,
         "combine": "scan", "smodel": list(unit),
         "preapply": [*base, "Gpol1", "Kcross"], "interp": [*lin, *near[:2]]},
        {"type": "Gpol", "name": "Gpol2", "solint": g, "calmode": "ap", **qu,
         **strict, "preapply": list(base), "interp": list(lin)},
        {**dflls, "name": "Df", "qu_from": "Xf",
         "preapply": [*base, "Gpol2", "Kcross", "Xf"], "interp": [*lin, *near]},
        {"type": "Gpol", "name": "Gxyphase", "solint": "inf", "calmode": "p", **qu,
         **strict, "preapply": list(base), "interp": list(lin)},
        {"type": "Gpol", "name": "Gxyamp", "solint": "inf", "combine": "scan",
         "calmode": "a", "solnorm": True, **qu, **strict,
         "preapply": [*pol, "Gxyphase"],
         "interp": [*lin, *["nearest"] * 3, "linear"]},
    ]  # fmt: skip


def _cal_uvrange(r):
    return _worker(r.raw, "crosscal")["uvrange"]


def _one_field(fields, role):
    """The field of `role` as a `gainfield`: its name or number, else `nearest`."""
    one = _named(fields, role)
    return str(one[0]) if len(one) == 1 else "nearest"


def _pooled(fields, secondary):
    """Whether the gains were solved behind K and B of several primary fields, pooled."""
    fcal = _named(fields, "fcal")
    own = set(fcal) & set(_named(fields, "gcal"))
    return bool(len(fcal) > 1 and _gains(secondary) and not own)


def _target_tables(fields, primary, secondary):
    """The crosscal tables for every field but the primary: `(tables, gainfield,
    interp)`. All the primary's, with the secondary's gains in the place of its G,
    or last if it has none, and the primary fields whose K and B those gains were
    solved behind (issue #720)."""
    gains = (_gains(secondary) or {}).get("name")
    tables = [gains if gains and t["name"] == "G" else t["name"] for t in primary]
    if gains and gains not in tables:
        tables.append(gains)
    if _pooled(fields, secondary):
        front = ""  # every field's, in time
    elif gains and len(_named(fields, "fcal")) > 1:
        front = _one_field(fields, "gcal")  # a primary field too: its own
    else:
        front = _one_field(fields, "fcal")
    gainfield = [_one_field(fields, "gcal") if n == gains else front for n in tables]
    return tables, gainfield, ["linear"] * len(tables)


def _apply(fields, primary, secondary, polterms):
    pnames = [t["name"] for t in primary]
    names = [t["name"] for t in polterms]
    tables, gainfield, interp = _target_tables(fields, primary, secondary)
    base = {
        "tables": list(tables),
        "gainfield": list(gainfield),
        "interp": list(interp),
    }
    # xcal's own gains are for xcal; the X/Y table of strategy 3 for the others.
    own = next((n for n in ("Gpol2", "Gpol") if n in names), None)
    amp = ["Gxyamp"] if "Gxyamp" in names else []
    pol = [t["name"] for t in polterms if t["type"] != "Gpol"]
    from_xcal = any(t.get("poltype") == "Dflls" for t in polterms)

    # The gains of several xcal fields: to each its own (#720).
    mine = "nearest" if len(_named(fields, "xcal")) > 1 else ""

    def add(target, first):
        maps = [mine if n == own else "" for n in first] + [""] * len(pol)
        if "gainfield" in target or any(maps):
            target.setdefault("gainfield", [""] * len(target["tables"]))
            target["gainfield"] += maps
        target["tables"] += [*first, *pol]
        target["interp"] += ["linear"] * len(first) + ["nearest"] * len(pol)
        return target

    add({"tables": tables, "gainfield": gainfield, "interp": interp}, amp)
    calibrators = [r for r in ("fcal", "bpcal") if r == "fcal" or fields.get("bpcal")]
    if fields.get("bpcal") in (None, [], fields.get("fcal")):
        calibrators = ["fcal"]
    if polterms and not from_xcal:
        calibrators.append("xcal")
    flux = {"tables": list(pnames), "interp": ["linear"] * len(pnames)}
    several = len(_named(fields, "fcal")) > 1
    if several:
        # Each primary field was solved behind its own tables, so it gets those, and
        # not the gains of xcal, which was solved behind every field's (#720).
        flux["gainfield"] = ["nearest"] * len(pnames)
    add(flux, amp if from_xcal else [own] if own and not several else [])
    targets = [
        {"field": ["gcal", "target"], "tables": tables, "gainfield": gainfield,
         "interp": interp},
        {"field": calibrators, **flux},
    ]  # fmt: skip
    if several and "xcal" in calibrators:
        calibrators.remove("xcal")
        others = [f for f in _named(fields, "xcal") if f not in _named(fields, "fcal")]
        pooled = {"tables": list(pnames), "interp": ["linear"] * len(pnames)}
        if others:
            targets.append({"field": others, **add(pooled, [own])})
    if from_xcal:
        targets.append({"field": ["xcal"], **add(base, [own])})
    section = {"calwt": False}
    if polterms:
        section["parang"] = True
    section["targets"] = targets
    return section


def _selfcal(sc, out, r):
    for k in (
        "minuvw_m", "img_npix", "img_cell", "img_weight", "img_robust", "img_niter",
        "img_nmiter", "img_gain", "img_mgain", "img_nchans", "img_joinchans",
        "img_specfit_nrcoeff", "img_stokes", "img_multiscale",
        "img_multiscale_scales", "img_taper", "img_maxuv_l", "cal_niter",
        "cal_gain_cliplow", "cal_gain_cliphigh", "image.enable",
        "image.clean_cutoff", "image.cleanmask_method", "image.cleanmask_thr",
        "img_breizorro_settings.boxsize", "img_breizorro_settings.dilate",
        "img_breizorro_settings.fill_holes", "calibrate.enable",
        "calibrate.gain_matrix_type", "calibrate.gsols_timeslots",
        "calibrate.gsols_chan",
    ):  # fmt: skip
        r.use(f"selfcal.{k}")
    npix = int(sc["img_npix"])
    npix += npix % 2
    image = {
        "fields": ["target"],
        "size": [npix, npix],
        "scale": f"{float(sc['img_cell']):g}asec",
        "weight": str(sc["img_weight"]),
    }
    if image["weight"] == "briggs":
        image["robust"] = float(sc["img_robust"])
    image["niter"] = int(sc["img_niter"])
    if int(sc.get("img_nmiter") or 0) > 0:
        image["nmiter"] = int(sc["img_nmiter"])
    image["gain"] = float(sc["img_gain"])
    image["mgain"] = float(sc["img_mgain"])
    nchans = int(sc["img_nchans"])
    if nchans > 1:
        image["channels_out"] = nchans
        if sc["img_joinchans"]:
            image["join_channels"] = True
            image["fit_spectral_pol"] = int(sc["img_specfit_nrcoeff"])
    if str(sc["img_stokes"]) != "I":
        image["pol"] = str(sc["img_stokes"])
    if sc["img_multiscale"]:
        image["multiscale"] = True
        scales = [int(float(s)) for s in _list(sc["img_multiscale_scales"])]
        if scales:
            image["multiscale_scales"] = scales
    taper = float(str(sc["img_taper"]) or 0)
    if taper > 0:
        image["taper_gaussian"] = f"{taper:g}asec"
    if float(sc["img_maxuv_l"] or 0) > 0:
        image["maxuv_l"] = float(sc["img_maxuv_l"])

    cal = sc["calibrate"]
    types = _list(cal["gain_matrix_type"])
    times = _list(cal["gsols_timeslots"])
    chans = _list(cal["gsols_chan"])
    terms = []
    for i, gt in enumerate(types):
        if gt not in GAIN_TYPES:
            out.notes.append(f"selfcal.terms: CubiCal's {gt} is not mapped; Sa")
        term = {"type": GAIN_TYPES.get(gt, "Sa")}
        ts = int(float(times[min(i, len(times) - 1)])) if times else 0
        term["solint"] = ts if ts > 0 else "inf"
        ch = int(float(chans[min(i, len(chans) - 1)])) if chans else 0
        if ch > 0:
            term["freqint"] = ch
        terms.append(term)
    selfcal = {"rounds": int(sc["cal_niter"])}
    if terms:
        selfcal["terms"] = terms
    selfcal["gain_clip"] = [
        float(sc["cal_gain_cliplow"]),
        float(sc["cal_gain_cliphigh"]),
    ]
    if float(sc["minuvw_m"] or 0) > 0:
        selfcal["minuvw_m"] = float(sc["minuvw_m"])
    im = sc["image"]
    selfcal["clean_cutoff"] = [float(x) for x in _list(im["clean_cutoff"])]
    methods = [str(x) for x in _list(im["cleanmask_method"])]
    bad = [m for m in methods if m not in ("wsclean", "breizorro", "none")]
    if bad:
        out.notes.append(
            f"selfcal.cleanmask_method: {', '.join(bad)} is not in snelkat; wsclean"
        )
        methods = ["wsclean" if m in bad else m for m in methods]
    selfcal["cleanmask_method"] = methods
    selfcal["cleanmask_thr"] = [float(x) for x in _list(im["cleanmask_thr"])]
    bz = sc["img_breizorro_settings"]
    if "breizorro" in methods:
        selfcal["cleanmask_boxsize"] = int(bz["boxsize"])
        selfcal["cleanmask_dilate"] = int(bz["dilate"])
        selfcal["cleanmask_fill_holes"] = bool(bz["fill_holes"])
    return image, selfcal


def _leaves(node, prefix=""):
    if isinstance(node, dict) and node:
        for k, v in node.items():
            yield from _leaves(v, f"{prefix}.{k}" if prefix else str(k))
    else:
        yield prefix


def _canonical(path):
    """`flag__2.x` -> `flag.x` for the reason table."""
    head, _, rest = path.partition(".")
    head = head.split("__")[0]
    return f"{head}.{rest}" if rest else head


def _reason(path):
    canon = _canonical(path)
    parts = canon.split(".")
    for n in range(len(parts), 0, -1):
        key = ".".join(parts[:n])
        if key in REASONS:
            return REASONS[key]
    for part in reversed(parts):  # generic keys inside any worker
        if part in REASONS:
            return REASONS[part]
    return "no snelkat equivalent"


def _unmapped(caracal, used):
    """[(path, reason)] for every key of `caracal` not consumed, one line per
    worker and reason (`transform (enable, field)`); a disabled worker is
    one line."""
    out = []
    for worker, block in caracal.items():
        if isinstance(block, dict) and "enable" in block and not block["enable"]:
            if f"{worker}.enable" not in used:
                out.append((worker, "disabled in this file"))
            continue
        groups = {}
        for path in _leaves(block, worker):
            if path in used or any(path.startswith(u + ".") for u in used):
                continue
            groups.setdefault(_reason(path), []).append(path)
        for reason, paths in groups.items():
            if len(paths) == 1:
                out.append((paths[0], reason))
            else:
                keys = [p[len(worker) + 1 :] for p in paths]
                out.append((f"{worker} ({', '.join(keys)})", reason))
    return out


def load(path):
    try:
        text = Path(path).read_text(encoding="utf-8-sig")
    except OSError as exc:
        raise CaracalError(f"{path}: {exc.strerror or exc}") from None
    try:
        return yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise CaracalError(f"{path}: not YAML: {exc}") from None


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="snel config from-caracal",
        description="Write a snelkat configuration from a CARACal one and list "
        "every CARACal key it could not map, with the reason (issue #353).",
    )
    parser.add_argument("caracal", help="the CARACal configuration (YAML)")
    parser.add_argument(
        "-o", "--output", help="write the configuration here (default: stdout)"
    )
    parser.add_argument(
        "--ms",
        help="read the field roles CARACal selects by intent (all, longest, "
        "nearest) from this Measurement Set's scan intents",
    )
    parser.add_argument(
        "--overwrite", action="store_true", help="replace an existing --output"
    )
    args = parser.parse_args(argv)
    try:
        if args.output and Path(args.output).exists() and not args.overwrite:
            raise CaracalError(f"{args.output} exists; pass --overwrite")
        converted = convert(load(args.caracal), ms=args.ms)
    except (CaracalError, OSError) as exc:
        print(f"snel config from-caracal: {exc}", file=sys.stderr)
        raise SystemExit(2) from None
    text = converted.yaml(source=args.caracal)
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8", newline="\n")
    else:
        sys.stdout.write(text)
    for path, reason in converted.unmapped:
        print(f"not mapped: {path}: {reason}", file=sys.stderr)
    return converted
