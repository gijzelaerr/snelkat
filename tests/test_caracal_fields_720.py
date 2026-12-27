"""Every translation of `snel config from-caracal` applies each table as the gains
beside it were solved, or is refused (issue #720): by enumeration."""

import itertools

import numpy as np
import pytest
from snel import applycal, cal_apply, caracal_config, core_config
from snel.formats.caltable import _series

NAMES = ["F1", "F2", "C1", "C2", "X", "T"]
# Two skies: the target nearest to a gain calibrator, and nearest to F2.
SKIES = [
    {"F1": 0.0, "F2": 0.5, "C1": 0.9, "C2": 1.3, "X": 0.2, "T": 1.0},
    {"F1": 0.0, "F2": 0.9, "C1": 0.6, "C2": 1.4, "X": 0.4, "T": 0.95},
]
PRIMARY = ["K", "G", "B", "KG", "KB", "GB", "BG", "KGB", "KBG", "KGBA"]
SECONDARY = ["K", "A", "G", "F", "KG", "KF", "GF", "BF", "GA", "GAF", "KGAF", "KGF"]
FIELDS = [  # fcal, gcal, xcal
    (["F1"], ["C1"], ["X"]),
    (["F1"], ["C1", "C2"], ["X"]),
    (["F1"], ["C1"], ["F1"]),
    (["F1"], ["C1"], ["X", "C2"]),
    ([0], [2], [4]),
    ([0, 1], [2, 3], [4]),
    (["F1", "F2"], ["C1"], ["X"]),
    (["F1", "F2"], ["C1", "C2"], ["X"]),
    (["F1", "F2"], ["F2"], ["X"]),
    (["F1", "F2"], ["F2", "C1"], ["X"]),
    (["F1", "F2"], ["C1"], ["F1"]),
    (["F1", "F2"], ["C1"], ["F1", "X"]),
    (["F1", "F2"], ["F2"], ["F2"]),
    (["F1", 1], ["C1"], ["X"]),
]
POLCAL = [None, ("fcal", True), ("xcal", True), ("xcal", False)]


def caracal(primary, secondary, modes, apply, fields, polcal):
    """`modes`: the calmode of the primary's G, the secondary's G and its F."""
    fcal, gcal, xcal = fields
    first = [modes[0] if t == "G" else "ap" for t in primary]
    second = [{"G": modes[1], "F": modes[2]}.get(t, "ap") for t in secondary]
    blank = [""] * 4
    raw = {
        "obsconf": {"fcal": fcal, "gcal": gcal, "xcal": xcal, "target": ["T"],
                    "refant": "0"},
        "flag": {"enable": True, "flag_rfi": {"enable": True, "flagger": "tricolour"}},
        "crosscal": {
            "primary": {"order": primary, "calmode": first, "solint": ["inf"] * 4,
                        "combine": blank},
            "secondary": {"order": secondary, "calmode": second, "apply": apply,
                          "solint": ["inf"] * 4, "combine": blank},
        },
        "polcal": {"enable": False},
    }  # fmt: skip
    if polcal:
        raw["polcal"] = {"enable": True, "pol_calib": "xcal", "leakage_calib": polcal[0],
                         "set_model_pol": {"enable": polcal[1]}}  # fmt: skip
    return raw


def _ids(tokens, fields):
    out = []
    for token in tokens:
        if token in core_config.ROLES:
            members = fields[token] or (fields["fcal"] if token == "bpcal" else [])
            out += _ids(members, {})
        else:
            out.append(token if isinstance(token, int) else NAMES.index(token))
    return sorted(set(out))


class Table:
    """The FIELD_ID column of a caltable, for snelkat's own choice of rows."""

    def __init__(self, held, sky):
        self.held = held
        where = [np.array([[sky[n], 0.0]]) for n in NAMES]
        self.subtables = {"FIELD": {"NAME": NAMES, "PHASE_DIR": where}}

    def column(self, name):
        if name == "FIELD_ID":
            return np.array(self.held)
        return np.arange(len(self.held)) * (name == "TIME")

    def rows(self, field, gainfield=None):
        """The fields whose rows a solve (`gainfield` None) or apply takes."""
        if gainfield is None:
            rows = _series(self, 0, 0, field)[0]
        else:
            info = {"fields": NAMES, "phase_dir": [d[0] for d in self.dirs]}
            pick = applycal.field_map(self, gainfield, info, [field])[field]
            rows = cal_apply._rows(self, 0, 0, pick)[0]
        return frozenset(self.held[i] for i in rows)

    @property
    def dirs(self):
        return self.subtables["FIELD"]["PHASE_DIR"]


def _map(term, i):
    maps = term.get("gainfield") or [""]
    return str(maps[0] if len(maps) == 1 else maps[i])


def faults(config, sky):
    """What `config` applies differently from how it was solved."""
    roles, cal, terms, tables = config["fields"], config["calibrate"], {}, {}
    out = []
    for section in core_config.CALIBRATE_SECTIONS:
        block = cal.get(section) or {"terms": []}
        for term in block["terms"]:
            if term["type"] == "A":
                continue
            held = _ids(term.get("field") or block["field"], roles)
            if term["type"] == "F":  # appended to a copy of the primary's G
                held = sorted({*held, *_ids(["fcal"], roles)})
            terms[term["name"]] = term
            tables[term["name"]] = Table(held, sky)

    def solved(name, field):
        """{table in front: the fields of its rows} of a solve on `field`."""
        term, front = terms[name], {}
        copy = term["type"] == "F" and field in _ids(["fcal"], roles)
        if copy and field not in _ids(["gcal"], roles):
            term = terms["G"]
        for i, other in enumerate(term.get("preapply", [])):
            text = _map(term, i)
            if text in ("", "all"):
                front[other] = tables[other].rows(field)
            else:
                front[other] = tables[other].rows(field, text)
        return front

    for target in config["apply"]["targets"]:
        for field in _ids(target["field"], roles):
            got = {
                name: tables[name].rows(field, _map(target, i))
                for i, name in enumerate(target["tables"])
            }
            gains = [n for n in got if terms[n]["type"] in ("G", "F", "Gpol")]
            gains = [n for n in gains if terms[n].get("calmode") != "a"]
            if not gains:
                continue
            last = max(gains, key=list(terms).index)
            before = [n for n in got if n != last and terms[n]["type"] in "KGBF"]
            for source in got[last]:
                front = solved(last, source)
                for name in before:
                    if name not in front:
                        # Only a B solved behind this G may come after it.
                        back = solved(name, source)
                        if back.get(last) != got[last]:
                            out.append(f"{name} beside {last}: neither in front")
                    elif front[name] != got[name] and got[name] != {source}:
                        out.append(
                            f"{NAMES[field]}: {name} of {sorted(got[name])}, but "
                            f"{last} was solved behind {sorted(front[name])}"
                        )
            tables_wanted = {n for n in terms if terms[n]["type"] in ("K", "B")}
            if not tables_wanted <= set(got):
                out.append(f"{NAMES[field]}: not all of {sorted(tables_wanted)}")
    second = {t["type"]: t["name"] for t in cal["secondary"]["terms"]}
    gains = second.get("F") or second.get("G")
    if gains and gains not in config["apply"]["targets"][0]["tables"]:
        out.append(f"{gains} is not applied to the targets")
    primary = [t for t in cal["primary"]["terms"] if t["type"] in "GB"]
    whole = [t for t in primary if t["type"] == "B" or "a" in t.get("calmode", "ap")]
    if whole:
        last = [terms[n] for n in config["apply"]["targets"][0]["tables"]]
        if whole[0] not in last and not any(
            t["type"] in "GF" and "a" in t.get("calmode", "ap") for t in last
        ):
            out.append("nothing corrects the amplitudes")
    return out


def check(raw):
    """`refused`, `invalid` (as F in front of its G) or the faults, as a list."""
    try:
        config = caracal_config.convert(raw).config
    except caracal_config.CaracalError as exc:
        assert "issue #720" in str(exc), exc
        return "refused"
    try:
        core_config.validate(config, config["run"]["stages"])
    except core_config.ConfigError as exc:
        return f"invalid: {exc}"
    return sorted({f for sky in SKIES for f in faults(config, sky)})


@pytest.mark.parametrize("polcal", POLCAL)
def test_every_translation_applies_what_it_solved(polcal):
    done = {"good": 0, "refused": 0, "invalid": 0}
    primaries = PRIMARY if polcal is None else ["K", "KB", "KGB", "KBG"]
    for primary, secondary, modes, fields in itertools.product(
        primaries, SECONDARY, itertools.product(["p", "ap"], repeat=3), FIELDS
    ):
        if any(t not in s and m == "p" for t, s, m in
               zip("GGF", (primary, secondary, secondary), modes)):  # fmt: skip
            continue  # a calmode of no term
        case = (primary, secondary, modes, fields)
        got = check(caracal(primary, secondary, modes, "B", fields, polcal))
        if isinstance(got, list):
            assert not got, (case, got)
            got = "good"
        if got.startswith("invalid"):  # a reason that CARACal refuses too
            assert "an A step needs a solved" in got, (case, got)
        done[got.split(":")[0]] += 1
    assert min(done["good"], done["refused"]) > 100


def test_the_check_sees_what_was_wrong_before():
    config = caracal_config.convert(
        caracal("KB", "G", ("ap", "ap", "ap"), "B", FIELDS[6], None)
    ).config
    first = config["apply"]["targets"][0]
    assert faults(config, SKIES[0]) == []
    first["gainfield"][:2] = ["nearest"] * 2
    assert any("solved behind" in f for f in faults(config, SKIES[0]))
    first["tables"].remove("Gsec")
    first["gainfield"].pop()
    assert "Gsec is not applied to the targets" in faults(config, SKIES[0])
