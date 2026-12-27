"""What `snel config from-caracal` translates (issue #720), by enumeration. With one
primary field, every table is applied as the gains beside it were solved, by the A step
too. With several the translation is that of 0.7.0, with a warning where it is not so."""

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
DIGESTS = [
    "3eaa9f9632eb05987dcbf75c5f614e49b3acd39d21bfa88e7309845f50924b3e",
    "b3f108e1fbf346dac2c91f89defbf555ce9e4f75cfef423c830fd83a507591bb",
    "4a32dac601e2a10369107ea999ae94fb4ecb58b23dc8cbae9fae1a86e6b97e3d",
    "51258b16ca30a8186319f84982a4bc5d03fcfad8a706c90acd931958534fb36e",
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
                    # Only a B solved behind this G may come after it.
                    if solved(name, source).get(last) != got[last]:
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
    """(the translation, `refused`, `invalid` or its faults as a list)"""
    try:
        done = caracal_config.convert(raw)
    except caracal_config.CaracalError as exc:
        return None, f"refused: {exc}"
    try:
        config = core_config.validate(done.config, done.config["run"]["stages"])
    except core_config.ConfigError as exc:
        return done, f"invalid: {exc}"
    return done, sorted({f for sky in skies for f in faults(config, sky)})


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


def lost(primary, secondary, modes):
    """Gains with phases only in the place of a G that holds the amplitudes."""
    first = next((t for t, m in zip(primary, [modes[0] if t == "G" else "ap"
                 for t in primary]) if t == "B" or t == "G" and m == "ap"), None)  # fmt: skip
    gains = modes[2] if "F" in secondary else modes[1] if "G" in secondary else "ap"
    return first == "G" and gains == "p"


@pytest.mark.parametrize("polcal", POLCAL)
@pytest.mark.parametrize("where", ONE, ids=str)
def test_one_primary_field_applies_what_it_solved(polcal, where):
    counts = {"good": 0, "refused": 0, "invalid": 0}
    for case in cases([where], polcal):
        done, got = check(
            caracal(*case), SKIES[:1] if len(where[1]) == 1 else SKIES[:2]
        )
        # Refused exactly where nothing would correct the amplitudes.
        assert (done is None) == lost(*case[:3]), (case, got)
        if done is None:
            counts["refused"] += 1
        elif isinstance(got, str):  # as in 0.7.0, and CARACal refuses the first
            why = ("an A step needs a solved", "the primary has no G")
            assert any(w in got for w in why), (case, got)
            if why[1] in got:
                assert any("Put G in it" in n for n in done.notes)
            counts["invalid"] += 1
        else:
            assert not got, (case, got)
            counts["good"] += 1
        if done:
            assert not any("WARNING" in n for n in done.notes)
    assert min(counts.values()) > 10, counts


@pytest.mark.parametrize("polcal, digest", list(zip(POLCAL, DIGESTS, strict=True)))
def test_several_primary_fields_are_translated_as_before_with_a_warning(polcal, digest):
    seen = hashlib.sha256()
    for i, case in enumerate(cases(SEVERAL, polcal)):
        done = caracal_config.convert(caracal(*case))
        text = {"case": case, "config": done.config}
        seen.update(json.dumps(text, sort_keys=True).encode())
        if i % 7:  # for time; 7 shares no factor with the choices of `apply`
            continue
        got = check(caracal(*case))[1]
        warned = any(n.startswith("WARNING") for n in done.notes)
        if isinstance(got, list):
            assert warned == bool(got), (case, got)
    # The digests are of 0.7.0's translations of these cases.
    assert seen.hexdigest() == digest


def test_the_check_sees_what_was_wrong_before():
    config = caracal_config.convert(
        caracal("KGB", "GAF", ("ap", "ap", "ap"), "B", ONE[0], None)
    ).config
    config = core_config.validate(config, config["run"]["stages"])
    first = config["calibrate"]["secondary"]["terms"][0]
    assert faults(config, SKIES[0]) == []
    first["preapply"], first["interp"] = ["K", "G", "B"], ["linear"] * 3
    config["calibrate"]["secondary"]["terms"][2]["preapply"] = ["K"]
    found = " ".join(faults(config, SKIES[0]))
    assert "Asec on C1: Gsec was solved behind G, not applied" in found
    assert "T: B beside F, neither in front" in found
