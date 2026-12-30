# SPDX-License-Identifier: MIT
"""Check historical inputs and tools before booking. Never build another A wheel."""

import re
import subprocess
import zipfile
from email.parser import BytesParser
from pathlib import Path

import campaign as c
import tomllib

CFG = c.H / "rang-selfcal-r0s.yaml"
FLOOR = c.H / "R0s/post/bounds.json"
REF = c.fair.R0S
SAMPLE = "c7657ea7269293061216931a2d6593c24f15361fd72054bcce16d64fb97bc25b"


def freeze(venv):
    return c.output("uv", "pip", "freeze", "-p", venv / "bin/python").splitlines()


def candidate():
    g = c.G7
    report = c.load(g / "build.json")
    wheel = report["wheels"]["A"]
    c.require(wheel["source"] == c.SHA and wheel["main_sha"] == c.SHA, "wrong A source")
    build = g / "build"
    c.require(
        (build / "source-commit.txt").read_text().strip() == c.SHA
        and not (build / "source-status.txt").read_text().strip(),
        "dirty or mixed §11 build",
    )
    digest, rel, size = (build / "sha256.txt").read_text().split()
    path = build / rel
    c.require(
        path == Path(wheel["wheel"])
        and path.stat().st_size == int(size)
        and c.sha(path) == digest == wheel["wheel_sha256"],
        "wrong A wheel",
    )
    installed, module = c.output(
        c.A / "bin/python",
        "-IB",
        "-c",
        "import snel._core as m,sys; from importlib.metadata import version; assert sys.version_info[:2]==(3,12); print(version('snelkat'));print(m.__file__)",
    ).splitlines()
    so = Path(module).resolve()
    c.require(
        so.is_relative_to(c.A.resolve()) and c.sha(so) == wheel["extension_sha256"],
        "unexpected extension",
    )
    with zipfile.ZipFile(path) as z:
        (metadata,) = [n for n in z.namelist() if n.endswith(".dist-info/METADATA")]
        meta = BytesParser().parsebytes(z.read(metadata))
        c.require(
            meta["Name"] == "snelkat"
            and meta["Version"]
            == installed
            == wheel["version"]
            == c.IDENTITY["declared_version"],
            "wrong A metadata",
        )
        z.getinfo(f"snel/{so.name}")
        for name in z.namelist():
            if name.startswith("snel/") and not name.endswith("/"):
                c.require((so.parent.parent / name).read_bytes() == z.read(name), name)
    pins = freeze(c.A)
    c.require(
        pins == wheel["freeze"]
        and [p for p in pins if not p.startswith("snelkat")]
        == [
            p
            for p in c.read(c.FAIR / "BUILD-W.json")["freeze"]
            if not p.startswith("snelkat")
        ],
        "dependency drift",
    )
    c.require(
        c.sha(CFG) == c.sha(g / CFG.name) == report["config_sha256"], "R0s YAML drift"
    )
    c.require(
        report["wsclean_sif_sha256"] == c.SIF_SHA
        and report["quartical_sif_sha256"] == c.sha(c.fair.FMT),
        "§11 Q images",
    )
    return {
        "wheel": wheel,
        "config": c.sha(CFG),
        "entrypoint": c.sha(c.A / "bin/snel"),
        "tag_rule": c.TAG_RULE,
    }


def harness():
    project = tomllib.loads(c.output("git", "show", f"{c.SHA}:pyproject.toml"))[
        "project"
    ]
    c.require(
        project["version"] == c.IDENTITY["declared_version"], "main version mismatch"
    )
    # Only the new runner may postdate the candidate among executed files.
    dirs = [
        c.H,
        c.S65,
        c.RES / "flux-gap-65",
        c.CO,
        c.RES / "native-oracles",
        c.HERE.parent,
    ]
    files = [
        p
        for d in dirs
        for p in d.rglob("*")
        if p.is_file()
        and p.suffix in {".py", ".sh", ".yaml"}
        and c.HERE not in p.parents
    ]
    files.extend(
        [
            c.H / "rows.json",
            c.FAIR / "BUILD-W.json",
            c.FAIR / "input-check.json",
            c.FAIR / "search.json",
            c.FAIR / "post/read-Q.json",
            c.RES / "g7-nash/wsc38/q38.py",
            c.RES / "g7-nash/wsc38/tab38.py",
            FLOOR,
            c.H / "R0s/kt-fair/receipts/r1/evidence.json",
        ]
    )
    c.require(
        not c.output("git", "diff", "--name-only", c.SHA, "--", *files),
        "helpers differ from pinned main",
    )
    files.extend(p for p in c.HERE.iterdir() if p.suffix in {".sh", ".py"})
    files.append(Path.home() / "Github/rang/tools/heavy_lock.py")
    return {str(p): c.sha(p) for p in sorted(files)}


def last_k(root, n=3):
    (p,) = (root / f"output/continuum/image_{n}").glob("*-MFS-image.fits")
    return str(p).removesuffix("-MFS-image.fits")


def references():
    post = REF / "post"
    files = [
        post / k
        for k in (
            "sources.json",
            "K.npz",
            "Q.npz",
            "cat-K.json",
            "F-K.json",
            "N-K.json",
            "bounds.json",
        )
    ]
    files.extend(
        Path(f"{last_k(REF / 'K')}-MFS-{k}.fits")
        for k in ("image", "model", "residual")
    )
    # §11.3's amendment 14 replay and r1-Q mask for comparisons against Q.
    prior = c.fair.T / "post-W/post"
    files.append(prior / "Q.npz")
    for tag in ("R", "Q"):
        files.extend(prior / f"{key}-{tag}.json" for key in ("F", "N", "cat"))
    (image,) = (c.fair.T / "r1-W/selfcal/selfcal").glob("*/final/*-MFS-image.fits")
    for prefix in (
        str(image).removesuffix("-MFS-image.fits"),
        c.fair.T / "r1-Q/out/img-3",
    ):
        files.extend(
            Path(f"{prefix}-MFS-{kind}.fits") for kind in ("image", "model", "residual")
        )
    c.require(
        c.sha(FLOOR)
        == "d70f8520710cf473464188afe67ffd652a68f5cc331a77da39dd48adb8987e26"
        and c.read(post / "bounds.json") == c.read(FLOOR),
        "wrong R0s bounds",
    )
    c.require(c.sha(c.Q38) == c.SIF_SHA, "wrong WSClean 3.8")
    c.require(
        c.fair.tree_sha(c.real(c.PRISTINE))
        == c.read(c.FAIR / "input-check.json")["sha256"],
        "common input mismatch",
    )
    c.real(c.O / "20261205-selfcal-caracal-65/base.ms")
    c.real(c.O.parent / "uhf-s/ms/1752418159.ms")
    for p in (
        c.PY,
        c.BPY,
        c.fair.FMT,
        c.O.parent / "oracle-images/rang-o-casa_6.7.6.14.sif",
    ):
        c.require(Path(p).is_file(), p)
    return {str(p): c.sha(p) for p in files}


def schema():
    site = c.U / "venv/lib/python3.12/site-packages"
    (schema,) = (site / "caracal").rglob("selfcal_schema.yml")
    worker = site / "caracal/workers/selfcal_worker.py"
    cab = [
        p
        for p in (site / "stimela").rglob("*")
        if p.is_file()
        and "wsclean" in str(p).lower()
        and p.suffix in (".json", ".yaml", ".yml", ".py", ".txt")
    ]
    texts = [
        schema.read_text(),
        worker.read_text(),
        "\n".join(p.read_text() for p in cab),
    ]
    c.require(
        "1.8.0" in texts[2] and "wsclean" in texts[1], "missing pinned WSClean cab"
    )
    keys = (
        "ncpu_img",
        "nr_parallel_grid",
        "absmem",
        "cal_timeslots_chunk",
        "dist_max_chunks",
        "dist_nthread",
        "dist_pin",
    )
    for key in keys:
        c.require(
            key in texts[0] and key in texts[1], f"missing schema or worker key {key}"
        )
    temp = [bool(re.search(r"temp[-_]dir\b", s, re.IGNORECASE)) for s in texts]
    result = {
        "files": {str(p): c.sha(p) for p in [schema, worker, *cab]},
        "keys": keys,
        "temp_dir": dict(zip(("schema", "worker", "cab"), temp)),
        "eligible": all(temp),
    }
    if all(temp):
        (key,) = set(re.findall(r"\b(temp_dir|temp-dir)\s*:", texts[0]))
        result["key"] = key
    else:
        result["skip"] = "no -temp-dir route through " + ", ".join(
            k for k, v in result["temp_dir"].items() if not v
        )
    return result


def installation():
    files = [
        c.Q38,
        c.U / "native/stock.binary",
        c.U / "native/native.binary",
        c.U / "native/stock.check",
        c.U / "native/native.check",
        c.U / "native/revision",
        c.U / "native/compiler.txt",
        c.U / "native/stock.packages",
        c.U / "native/build.packages",
        c.U / "native/build/compile_commands.json",
        c.U / "native/linked.sha256",
        c.U / "native/source.sha256",
        c.U / "source-commit.txt",
        Path(c.fair.FMT),
        c.O.parent / "oracle-images/rang-o-casa_6.7.6.14.sif",
    ]
    freezes = {}
    catalogues = sorted((c.K / "venv").rglob("1934-collapsed-uhf-cat.txt"))
    c.require(catalogues, "missing CARACal UHF catalogue")
    for catalogue in catalogues:
        digest = c.sha(catalogue)
        c.require(digest.startswith("30e4b6ff") and digest.endswith("b32e"), catalogue)
    files.extend(catalogues)
    for root in (c.K, c.U):
        site = root / "venv/lib/python3.12/site-packages/caracal"
        sample = site / "sample_configurations/meerkat-continuum-defaults.yml"
        c.require(c.sha(sample) == SAMPLE, "stock YAML changed")
        pins = freeze(root / "venv")
        c.require(
            pins == (root / "venv.freeze.txt").read_text().splitlines()
            and "stimela==1.8.4" in pins,
            root,
        )
        if root == c.K:
            (source,) = site.parent.glob("caracal-*.dist-info/direct_url.json")
            c.require(
                c.read(source)["vcs_info"]["commit_id"].startswith("3838e747"),
                "wrong stock CARACal",
            )
            files.append(source)
        files.extend(
            [
                sample,
                site / "workers/selfcal_worker.py",
                root / "venv/bin/caracal",
                *sorted((root / "images").glob("*.sif")),
            ]
        )
        freezes[str(root)] = pins
    c.require(
        c.sha(c.K / "images" / c.WSC) != c.sha(c.U / "images" / c.WSC)
        and c.sha(c.K / "images" / c.CUB) != c.sha(c.U / "images" / c.CUB),
        "stock images in U",
    )
    c.require(
        c.sha(c.U / "native/build/wsclean")
        == (c.U / "native/native.binary").read_text().strip(),
        "native executable changed",
    )
    return {
        "hashes": {str(p): c.sha(p) for p in files},
        "executables": {
            name: (c.U / f"native/{name}.binary").read_text().strip()
            for name in ("native", "stock")
        },
        "freeze": freezes,
        "schema": schema(),
    }


def verify():
    pinned = c.load(c.ROOT / "build.json")
    c.require(
        harness() == pinned["harness"]
        and candidate() == pinned["candidate"]
        and c.digest(installation()) == c.digest(pinned["installation"]),
        "loss of provenance",
    )
    return c.sha(c.ROOT / "build.json")


def prepare():
    c.budget(c.ROOT, 60)
    files = harness()
    for p in c.HERE.iterdir():
        if p.suffix in (".py", ".sh"):
            c.copy(p, c.ROOT / "harness" / p.name)
    c.receipt(c.ROOT / "references.json", files=references(), harness=files)
    c.U.mkdir()
    c.run("bash", c.HERE / "build.sh", log=c.ROOT / "build.log")
    cache = c.ROOT / "numba-cache"
    c.copy(c.fair.NC, cache)
    c.require(any(cache.iterdir()), "no warm QuartiCal cache")
    c.receipt(
        c.ROOT / "tools.json",
        tools=installation(),
        cache=c.digest(c.fair.tree_sha(cache)),
    )


def seal():
    c.continue_budget(c.ROOT)
    saved = c.load(c.ROOT / "tools.json")
    tag = "v0.8.0"
    # Only the coordinator can certify the exceptions in G7 §11.1.
    if c.output("git", "tag", "--list", tag) == tag:
        path = c.ROOT / "candidate-to-tag.diff"
        with path.open("wb") as f:
            subprocess.run(
                ["git", "diff", "--binary", c.SHA, tag, "--"], stdout=f, check=True
            )
        c.receipt(
            c.ROOT / "tag.json",
            diff=c.sha(path),
            tag_commit=c.output("git", "rev-parse", tag + "^{commit}"),
            eligible=False,
            rule=c.TAG_RULE,
        )
    c.receipt(
        c.ROOT / "build.json",
        harness=c.load(c.ROOT / "start.json")["harness"],
        candidate=candidate(),
        installation=saved["tools"],
        revision=(c.U / "native/revision").read_text().strip(),
        cache=saved["cache"],
    )
    verify()
