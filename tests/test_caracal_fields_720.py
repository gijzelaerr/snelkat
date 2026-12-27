"""What `snel config from-caracal` translates (issue #720), by enumeration: the
translation of 0.7.0, with a warning exactly where a table is applied differently from
how the gains beside it were solved, and advice that ends each warning."""

import hashlib
import itertools
import json

import numpy as np
import pytest
from snel import applycal, cal_apply, caracal_config, core_config
from snel import core_pipeline as pipe
from snel.formats.caltable import _series

NAMES = ["F1", "F2", "C1", "C2", "X", "T"]
# The target nearest to a gain calibrator, to F2, and to F1.
SKIES = [
    {"F1": 0.0, "F2": 0.5, "C1": 0.9, "C2": 1.3, "X": 0.2, "T": 1.0},
    {"F1": 0.0, "F2": 0.9, "C1": 0.6, "C2": 1.4, "X": 0.4, "T": 0.95},
    {"F1": 0.0, "F2": 0.9, "C1": 0.6, "C2": 1.4, "X": 0.4, "T": 0.1},
]
PRIMARY = ["K", "G", "B", "KG", "KB", "GB", "BG", "KGB", "KBG", "KGBA"]
SECONDARY = ["K", "A", "G", "F", "KG", "KF", "GF", "BF", "GA", "GAF", "KGAF", "KGF"]
APPLY = ["", "K", "G", "B", "KG", "KB", "GB", "KGB"]
ONE = [  # fcal, gcal, xcal
    (["F1"], ["C1"], ["X"]),
    (["F1"], ["C1", "C2"], ["X"]),
    (["F1"], ["C1"], ["F1"]),
    (["F1"], ["C1"], ["X", "C2"]),
    ([0], [2], [4]),
    (["F1"], ["F1", "C1"], ["X"]),
]
SEVERAL = [
    (["F1", "F2"], ["C1"], ["X"]),
    (["F1", "F2"], ["C1", "C2"], ["X"]),
    (["F1", "F2"], ["F2"], ["X"]),
    (["F1", "F2"], ["F2", "C1"], ["X"]),
    (["F1", "F2"], ["C1"], ["F1"]),
    (["F1", "F2"], ["C1"], ["F1", "X"]),
    (["F1", "F2"], ["F2"], ["F2"]),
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


@pytest.fixture(scope="module", autouse=True)
def strategy(tmp_path_factory):
    """`chain_terms` reads the A step's strategy, whatever its name."""
    path = tmp_path_factory.mktemp("strategy") / "s.yaml"
    path.write_text("strategies:\n", encoding="utf-8")
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(pipe, "strategy_file", lambda *_: path)
        patch.setattr(pipe.core_flag, "parse_strategy", lambda _: [])
        yield


def faults(config, sky):
    """What a resolved `config` applies differently from how it was solved, by the
    targets and by the A step, with snelkat's own choice of tables and rows."""
    terms, tables, steps, out = {}, {}, [], []
    info = {"fields": NAMES, "weight_spectrum": True}
    calmodes = {
        t["name"]: t.get("calmode") or ("p" if t["type"] == "Gpol" else "ap")
        for section in core_config.CALIBRATE_SECTIONS
        for t in config["calibrate"][section]["terms"]
    }
    for term in pipe.chain_terms(config, info, "c.yaml"):
        if term["type"] == "A":
            steps.append(term)
            continue
        held = set(term["fields"])
        if term["type"] == "F":  # appended to a copy of the primary's G
            held |= set(terms[term["base"]]["fields"])
        terms[term["name"]] = term
        tables[term["name"]] = Table(sorted(held), sky)
    kinds = {n: t["type"] for n, t in terms.items()}

    def solved(name, field):
        """{table in front: the fields of its rows} of a solve on `field`."""
        term = terms[name]
        if field not in term["fields"]:
            if "base" not in term:
                return {}
            term = terms[term["base"]]
        front = {}
        for i, other in enumerate(term["preapply"]):
            text = _map(term, i)
            pooled = text in ("", "all")
            front[other] = tables[other].rows(field, None if pooled else text)
        return front

    def compare(where, got):
        """`got`: {table: the fields of the rows applied}."""
        gains = [n for n in got if kinds[n] in ("G", "F", "Gpol")]
        gains = [n for n in gains if calmodes[n] != "a"]
        if not gains:
            return
        last = max(gains, key=list(terms).index)
        for source in got[last]:
            front = solved(last, source)
            for name in [n for n in got if n != last and kinds[n] in "KGBF"]:
                if name not in front:
                    # Only a B solved behind this G may come after it. On a primary
                    # field, F holds a copy of that G.
                    own = source in terms[last]["fields"]
                    behind = last if own else terms[last].get("base", last)
                    if solved(name, source).get(behind) != got[last]:
                        out.append(f"{where}: {name} beside {last}, neither in front")
                elif front[name] != got[name] and got[name] != {source}:
                    out.append(
                        f"{where}: {name} of {sorted(got[name])}, but {last} was "
                        f"solved behind {sorted(front[name])}"
                    )
            for name in set(front) - set(got):
                out.append(f"{where}: {last} was solved behind {name}, not applied")

    for step in steps:
        for field in step["fields"]:
            compare(f"{step['name']} on {NAMES[field]}", {
                n: tables[n].rows(field, g)
                for n, g in zip(step["tables"], step["gainfield"], strict=True)
            })  # fmt: skip
    for target in config["apply"]["targets"]:
        for field in pipe.resolve_fields(target["field"], config, info, "apply"):
            compare(NAMES[field], {
                name: tables[name].rows(field, _map(target, i))
                for i, name in enumerate(target["tables"])
            })  # fmt: skip
    # The targets get all of the primary's tables, with the gains in the place of G.
    primary = config["calibrate"]["primary"]["terms"]
    second = {t["type"]: t["name"] for t in config["calibrate"]["secondary"]["terms"]}
    gains = second.get("F") or second.get("G")
    want = {t["name"] for t in primary if t["type"] != "G"}
    want |= {gains} if gains else {t["name"] for t in primary if t["type"] == "G"}
    got = config["apply"]["targets"][0]["tables"]
    if want - set(got):
        out.append(f"the targets do not get {sorted(want - set(got))}")
    # The first of G and B holds the amplitudes; what stands in its place must too.
    whole = [t for t in primary if t["type"] == "B" or
             t["type"] == "G" and "a" in calmodes[t["name"]]]  # fmt: skip
    if (
        whole
        and whole[0]["name"] not in got
        and not any(kinds[n] in "GF" and "a" in calmodes[n] for n in got)
    ):
        out.append("nothing corrects the amplitudes")
    return out


def check(raw, skies=SKIES):
    """(the translation, `invalid` with the reason or its faults as a list)"""
    done = caracal_config.convert(raw)
    try:
        config = core_config.validate(done.config, done.config["run"]["stages"])
    except core_config.ConfigError as exc:
        return done, f"invalid: {exc}"
    return done, sorted({f for sky in skies for f in faults(config, sky)})


def warnings(done):
    return [n for n in done.notes if n.startswith("WARNING")]


def cases(fields, polcal):
    primaries, secondaries = PRIMARY, SECONDARY
    if polcal:
        primaries, secondaries = ["KB", "KGB", "KBG"], ["A", "KG", "KGAF"]
    for primary, secondary, modes, where in itertools.product(
        primaries, secondaries, itertools.product(["p", "ap"], repeat=3), fields
    ):
        if any(t not in s and m == "p" for t, s, m in
               zip("GGF", (primary, secondary, secondary), modes)):  # fmt: skip
            continue  # a calmode of no term
        for apply in APPLY:
            yield primary, secondary, modes, apply, where, polcal


def advised(primary, secondary, modes, apply, where, polcal):
    """The case after following every warning's advice."""
    modes = list(modes)
    if not set(secondary) & set("GF"):
        secondary = "KGAF" if "G" in primary else secondary
    elif "G" not in primary:
        primary = "KGB"
        secondary = secondary if "F" in secondary else secondary + "F"
    if set(secondary) & set("GF"):
        apply = apply.replace("G", "")
        apply += "B" if "B" in primary and "B" not in apply else ""
        modes[2 if "F" in secondary else 1] = "ap"
    return primary, secondary, modes, apply, (where[0][:1], *where[1:]), polcal


def as_text(node):
    """A configuration with its `gainfield` entries as text (0.7.0 wrote numbers of
    calibrators given by number, which no stage accepts)."""
    if isinstance(node, dict):
        return {
            k: [str(x) for x in v] if k == "gainfield" else as_text(v)
            for k, v in node.items()
        }
    return [as_text(x) for x in node] if isinstance(node, list) else node


DIGESTS = {  # of 0.7.0's translations, through `as_text`
    ("one", None): "af89304c1323f15435f116af9361b5319f16d6af597de190ac454bf39966345a",
    (
        "several",
        None,
    ): "a239cd90f86ab32d79adcad67f0352cf574bcf6fb68849531ddf6082206bb031",
    (
        "one",
        ("fcal", True),
    ): "ed13de4e2c48f8814b090eaac60d22459147a42a3310634ea2f875ea2ca402db",
    (
        "several",
        ("fcal", True),
    ): "2a92372e29710ddf1fe8f9d6864cf7a30904f1202feb1bc7ef4ef602c3fcb031",
    (
        "one",
        ("xcal", True),
    ): "e2d66cc58a34742d8da04a9c836651c88531a298184fbb6aaf774411262423cf",
    (
        "several",
        ("xcal", True),
    ): "ccb034a3e688cea5566915e13a700f077d0c3ed190c2e075fd4435423845a103",
    (
        "one",
        ("xcal", False),
    ): "a12c810fce0d15580631726e70e1d6d58b95621098f32ea727df516405abd665",
    (
        "several",
        ("xcal", False),
    ): "b9737ddba1adcb62356929a807475ddd75b26941863234446db8d22a6704275e",
}


def digest(convert, fields, polcal):
    seen = hashlib.sha256()
    for case in cases(fields, polcal):
        config = convert(caracal(*case)).config
        seen.update(json.dumps([case, config], sort_keys=True).encode())
    return seen.hexdigest()


@pytest.mark.parametrize("which, polcal", list(DIGESTS))
def test_the_translation_is_that_of_0_7_0(which, polcal):
    fields = ONE if which == "one" else SEVERAL
    got = digest(caracal_config.convert, fields, polcal)
    assert got == DIGESTS[which, polcal]


@pytest.mark.parametrize("polcal", POLCAL)
@pytest.mark.parametrize("fields", [ONE, SEVERAL], ids=["one", "several"])
def test_a_warning_where_and_only_where_a_fault_is_and_its_advice_works(fields, polcal):
    counts = {"right": 0, "faulty": 0, "invalid": 0}
    for i, case in enumerate(cases(fields, polcal)):
        if i % 11:  # for time; 11 shares no factor with the lists
            continue
        done, got = check(caracal(*case))
        if isinstance(got, str):  # CARACal refuses the first; 0.7.0 refuses both
            why = ("an A step needs a solved", "the primary has no G")
            assert any(w in got for w in why), (case, got)
            counts["invalid"] += 1
        else:
            assert bool(warnings(done)) == bool(got), (case, got, done.notes)
            counts["faulty" if got else "right"] += 1
        if warnings(done):
            after, left = check(caracal(*advised(*case)))
            if not (isinstance(left, str) and "an A step needs" in left):
                assert not warnings(after) and left == [], (case, left, after.notes)
    assert min(counts["faulty"], counts["right"] + (fields is SEVERAL)) > 0, counts


def test_a_target_nearest_to_the_primary_field_gets_its_gains_and_a_note_says_so():
    """F also holds the primary's gains; `nearest` may choose those."""
    case = ("KGB", "KGAF", ("ap", "ap", "ap"), "B", (["F1"], ["C1", "C2"], ["X"]), None)
    done = caracal_config.convert(caracal(*case))
    first = done.config["apply"]["targets"][0]
    assert first["gainfield"][first["tables"].index("F")] == "nearest"
    near = [Table([0, 2, 3], sky).rows(5, "nearest") for sky in SKIES]
    assert near == [{2}, {2}, {0}]
    assert any("nearest to a primary field" in n for n in done.notes)


def test_calibrators_given_by_number_are_accepted():
    raw = caracal("KGB", "KGAF", ("p", "ap", "ap"), "B", ([0], [2], [4]), None)
    done, got = check(raw)
    assert got == []
    assert done.config["apply"]["targets"][0]["gainfield"] == ["0", "2", "0"]
