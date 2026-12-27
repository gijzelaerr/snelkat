# SPDX-License-Identifier: MIT
"""One heavy_lock job of chain.sh. Preview and execution use the same commands."""

import argparse
import json
import os
import re
import shlex
import shutil
import statistics
import subprocess
import sys
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
RESULTS = HERE.parent
sys.path.insert(0, str(RESULTS / "speed-main-vs-070"))
sys.path.insert(0, str(HERE))
import line_cut
import speed

HOME = PurePosixPath("/home/gijs")
GIT = HOME / "Github/rang"
DATA = HOME / "rang-data"
OUT = DATA / "outputs"
GATE = OUT / "20261214-l1-oracle"
FAIR = RESULTS / "caracal-compare-430/R0s/fair"
ROOT = r"/home/gijs/rang-data/outputs/[0-9]{8}-short"
PARENT = "44ef721bc83073839afbf630153fe72c46740df6"
PAIRS = (("A1", "B1"), ("B2", "A2"), ("A3", "B3"))
THREADS = (1, 4, 8, 16, 32)
TIMING = "nash, exclusive"
QUOTA = 9500
# Incremental GiB through this step, including retained products and logs.
GROWTH = {"build": 32, "670": 10, "221": 64, "155": 64, "134": 48}
INPUT = {
    "670": GATE / "work/l12/cube.fits",
    "221": GATE / "in/cut.ms",
    "155": DATA / "dev-fixtures/dev-img-3k/dev-img-3k.ms",
    "134": OUT / "20261221-fair-430/K/target-flagged.ms",
}
MULTISCALE = (
    RESULTS / "weights-split-496/nash/bench/dev-img-3k/main-3/image-report.json"
)


def read(path):
    return json.loads(path.read_text())


def save(path, data):
    with path.open("x") as stream:
        json.dump(data, stream, indent=2, allow_nan=False)
        stream.write("\n")


def check_quota(text, growth):
    """Linux quota -s -w, also quota -w (unsuffixed usage is KiB)."""
    usage = []
    for line in text.splitlines():
        fields = line.split()
        if not fields or not (fields[0].startswith("/") or ":/" in fields[0]):
            continue
        match = re.fullmatch(
            r"(\d+(?:\.\d+)?)([KMGTPE]?)\*?", fields[1] if len(fields) > 1 else ""
        )
        if not match:
            raise ValueError(f"unreadable quota: {line}")
        value, unit = match.groups()
        usage.append(float(value) * 1024 ** ("KMGTPE".index(unit or "K") - 2))
    if not usage or growth < 0 or max(usage) + growth > QUOTA:
        raise ValueError(f"quota unavailable or over {QUOTA} GiB: {usage} + {growth}")
    return max(usage)


def run(cmd, *, dry=False, capture=False, check=True, **kwargs):
    cmd = list(map(str, cmd))
    print("+", shlex.join(cmd), flush=True)
    if dry:
        return
    result = subprocess.run(
        cmd, check=check, text=True, capture_output=capture, **kwargs
    )
    if capture:
        return result.stdout.strip()
    return result.returncode


def quota(growth, dry=False):
    # Human-readable quota can round down. Also check unrounded block counts.
    for args in (["quota", "-s", "-w"], ["quota", "-w"]):
        text = run(args, dry=dry, capture=True)
        if not dry:
            used = check_quota(text, growth)
            print(f"used {used:.3f} GiB, allowing {growth} GiB", flush=True)


def init(root, dry):
    quota(1, dry)
    commits = {"parent": PARENT}
    for name, repo, ref in (
        ("main", GIT, "refs/remotes/origin/main"),
        ("harness", HERE, "HEAD"),
    ):
        commits[name] = run(
            ["git", "-C", repo, "rev-parse", "--verify", ref + "^{commit}"],
            capture=True,
            dry=dry,
        )
    print(f"mkdir {root}\n# write {root}/commits.json and append {root}/chain.log")
    if dry:
        return
    root.mkdir(mode=0o700)  # fresh only, never reuse a tree or receipt
    save(root / "commits.json", commits)


def environment(root):
    # Keep temporary files, Cargo registry, uv downloads and CASA logs local.
    os.chdir(root)
    base = str(root)
    os.environ.update(
        HOME=base,
        TMPDIR=base,
        XDG_CACHE_HOME=base + "/cache",
        RUSTUP_HOME="/home/gijs/.rustup",
        CARGO_HOME=base + "/cargo",
        CARGO_BUILD_JOBS="16",
        UV_CACHE_DIR=base + "/uv",
        UV_LINK_MODE="copy",
        UV_PYTHON_INSTALL_DIR=base + "/python",
        UV_NO_CONFIG="1",
        UV_INDEX_URL="https://pypi.org/simple",
        UV_DEFAULT_INDEX="https://pypi.org/simple",
        APPTAINER_CACHEDIR=base + "/apptainer",
        APPTAINER_TMPDIR=base,
    )


def build(root, arm, dry):
    """speed.build's wheel route. Its fixed external worktree cannot be used here."""
    commit = (
        (PARENT if arm == "parent" else "ORIGIN_MAIN_AT_START")
        if dry
        else read(root / "commits.json")[arm]
    )
    src, wheel, venv = (root / f"{kind}-{arm}" for kind in ("src", "wheel", "venv"))
    py = venv / "bin/python"
    if arm == "parent":
        parent = run(
            ["git", "-C", GIT, "rev-parse", "--verify", "d7a25dbf^1"],
            capture=True,
            dry=dry,
        )
        if not dry and parent != PARENT:
            raise ValueError("unexpected first parent of #636")
    quota(GROWTH["build"], dry)
    run(["git", "clone", "--shared", "--no-checkout", GIT, src], dry=dry)
    quota(GROWTH["build"], dry)
    run(["git", "-C", src, "checkout", "--detach", commit], dry=dry)
    head = run(["git", "-C", src, "rev-parse", "HEAD"], dry=dry, capture=True)
    if not dry and head != commit:
        raise ValueError("build source changed")
    run(["python3", src / "tools/wheel/build.py", wheel], dry=dry)
    whl = wheel / "dist/WHEEL.whl"
    if not dry:
        (whl,) = (wheel / "dist").glob("*.whl")
    run(["uv", "venv", "-q", "-p", "3.12", venv], dry=dry)
    run(["uv", "pip", "install", "-q", "-p", py, whl, *speed.PINS], dry=dry)
    freeze = run(["uv", "pip", "freeze", "-p", py], dry=dry, capture=True)
    simd = run(
        [
            py,
            "-I",
            "-B",
            "-c",
            "import json,snel._core as c;print(json.dumps(c.simd_dispatch()))",
        ],
        dry=dry,
        capture=True,
    )
    if not dry:
        (so,) = venv.glob("lib/python3.12/site-packages/snel/_core*.so")
        save(
            venv / "BUILD",
            {
                "arm": arm,
                "commit": commit,
                "wheel": str(whl),
                "wheel_sha256": speed.sha(whl),
                "so_sha256": speed.sha(so),
                "rustflags_log": (wheel / "build.log").read_text().splitlines()[0],
                "simd_dispatch": json.loads(simd),
                "freeze": freeze.splitlines(),
                "host": "nash, shared",
            },
        )


def copy_input(folder, name, dry):
    item = folder.name
    src, dest = INPUT[item], folder / name
    if not dry:
        src = Path(src)
        if src.resolve(strict=True) != src or any(
            p.is_symlink() for p in src.rglob("*")
        ):
            raise ValueError(f"input contains a link: {src}")
        if dest.exists() or dest.is_symlink():
            raise FileExistsError(dest)
    quota(GROWTH[item], dry)
    run(["cp", "-a", "--", src, dest], dry=dry)
    run(["chmod", "-R", "u+w", "--", dest], dry=dry)
    return dest


def cleanup(folder, name, dry):
    """Only the literal staged inputs. Keep products and failed steps."""
    allowed = {
        "670": ("cube.fits",),
        "221": ("one.ms", "casa.ms"),
        "155": ("run.ms",),
        "134": ("run.ms",),
    }
    path = folder / name
    if (
        name not in allowed[folder.name]
        or re.fullmatch(ROOT, str(folder.parent)) is None
    ):
        raise ValueError(f"unsafe cleanup: {path}")
    print(f"# remove staged copy after result.json: {path}")
    if dry:
        return
    if path.resolve(strict=True) != path or not (folder / "result.json").is_file():
        raise ValueError(f"unsafe cleanup: {path}")
    if name == "cube.fits":
        path.unlink()
    else:
        shutil.rmtree(path)


def binding(n):
    cpus = (speed.NODE1 + list(range(4, 36, 2)))[:n]
    return [
        "numactl",
        "--physcpubind=" + ",".join(map(str, cpus)),
        "--membind=1" if n <= 16 else "--membind=0,1",
    ]


def timed(folder, cmd, n, warm, dry):
    """Same sampler and preread policy as speed.run. Never time staging or hashing."""
    mask = binding(n)
    pools = [f"{k}_NUM_THREADS={n}" for k in ("RAYON", "OMP", "OPENBLAS", "MKL")]
    run(
        [
            *mask,
            "bash",
            "-o",
            "pipefail",
            "-c",
            'find "$@" -type f -print0 | xargs -0 cat > /dev/null',
            "_",
            *warm,
        ],
        dry=dry,
    )
    measure = [
        "python3",
        RESULTS / "cpu-430/sampler.py",
        folder / "sample",
        "--pin",
        "0",
        "--",
        *mask,
        "env",
        *pools,
        *cmd,
    ]
    if dry:
        run(measure, dry=True)
        return
    folder.mkdir()
    with (folder / "command.log").open("x") as log:
        rc = run(measure, check=False, cwd=folder, stdout=log, stderr=subprocess.STDOUT)
    sample = read(folder / "sample/measure.json")
    record = {
        k: sample[k]
        for k in (
            "started",
            "command",
            "wall_s",
            "cpu_s",
            "peak_rss_gb",
            "neighbour_cores_mean",
            "neighbour_cores_p95",
            "rusage_children",
        )
    }
    record.update(
        timing=TIMING,
        threads=n,
        rc=rc,
        valid=rc == sample["exit_code"] == 0 and sample["neighbour_cores_mean"] <= 4,
    )
    save(folder / "timing.json", record)
    if rc or sample["exit_code"]:
        raise RuntimeError(f"{folder} failed, see command.log")
    return record


def image_args(item, threads):
    if item == "155":
        argv = read(MULTISCALE)["argv"]
        return [*argv[argv.index("-name") + 2 : -1], "-j", str(threads)]
    receipt = read(FAIR / "r1-split/W-selfcal-summary.json")
    argv = receipt["fields"][0]["rounds"][0]["image"]["argv"]
    args = argv[argv.index("-name") + 2 : -1]
    args[args.index("-j") + 1] = str(threads)
    return [*args, "-auto-mask-nmiter", "12", "-fast-subminor"]


def products(folder, channels):
    required = {
        f"image-{channel}-{kind}.fits"
        for channel in ["MFS", *(f"{k:04}" for k in range(channels))]
        for kind in ("image", "dirty", "residual", "psf", "model")
    }
    required.add("image-mask.json")
    files = sorted([*folder.glob("*.fits"), *folder.glob("*-mask.json")])
    hashes = {p.name: speed.sha(p) for p in files if p.stat().st_size}
    if not required <= hashes.keys() or len(files) != len(hashes):
        raise ValueError(f"incomplete products in {folder}: {required - hashes.keys()}")
    return hashes


def score(item, runs):
    names = (
        [name for pair in PAIRS for name in pair]
        if item == "155"
        else [f"j{n}" for n in THREADS]
    )
    if set(runs) != set(names) or not all(r["products"] for r in runs.values()):
        raise ValueError("empty or incomplete image results")
    ref = runs[names[0]]["products"]
    differences = {}
    for key in names:
        hashes = runs[key]["products"]
        differences[key] = sorted(
            k for k in ref.keys() | hashes.keys() if ref.get(k) != hashes.get(k)
        )
    equal = not any(differences.values())
    result = {
        "timing": TIMING,
        "runs": runs,
        "reference": names[0],
        "differences": differences,
        "byte_identical": equal,
        "valid": equal and all(r["valid"] for r in runs.values()),
    }
    if item == "155":
        for metric in ("wall_s", "cpu_s"):
            ratios = [runs[f"B{i}"][metric] / runs[f"A{i}"][metric] for i in (1, 2, 3)]
            result[metric] = {
                "main_over_parent": ratios,
                "median": statistics.median(ratios),
            }
    else:
        result["speedup"] = {k: runs["j1"]["wall_s"] / runs[k]["wall_s"] for k in names}
        result["speedup_16_to_32"] = runs["j16"]["wall_s"] / runs["j32"]["wall_s"]
    return result


def images(folder, dry):
    item, root = folder.name, folder.parent
    ms = copy_input(folder, "run.ms", dry)
    if not dry:
        before = speed.fair.tree_sha(ms)
        save(folder / "input.json", {"source": str(INPUT[item]), "sha256": before})
    if item == "134":
        if not dry and before != read(FAIR / "input-check.json")["sha256"]:
            raise ValueError("R0s input differs from amendment 14")
        run(
            [
                root / "venv-main/bin/python",
                "-I",
                "-B",
                FAIR.parents[1] / "heldout.py",
                ms,
            ],
            dry=dry,
        )
        order = [(f"j{n}", "main", n) for n in THREADS]
    else:
        order = [
            (name, "parent" if name[0] == "A" else "main", 16)
            for pair in PAIRS
            for name in pair
        ]
    run(["sync", "-f", ms], dry=dry)
    runs = {}
    for name, arm, n in order:
        v = root / f"venv-{arm}"
        dest = folder / name
        cmd = [
            v / "bin/python",
            "-I",
            "-B",
            "-m",
            "snel.gemclean",
            "-name",
            "image",
            *image_args(item, n),
            ms,
        ]
        result = timed(dest, cmd, n, [ms, v], dry)
        if not dry:
            report = read(dest / "image-report.json")
            if report["threads"] != n:
                raise ValueError(f"GeMClean did not use {n} threads")
            result.update(
                commit=read(v / "BUILD")["commit"],
                work={
                    k: report["run"].get(k)
                    for k in ("components", "major_cycles", "stop")
                },
                products=products(dest, 8 if item == "155" else 3),
            )
            save(dest / "result.json", result)
            runs[name] = result
    if not dry:
        summary = score(item, runs)
        save(folder / "result.json", summary)
        if not summary["valid"]:
            raise ValueError(f"invalid timing or differing products: {folder}")
    cleanup(folder, "run.ms", dry)


def oracle_commands(folder, dry):
    """Use CARACal's CASA 5.8 first, then the L-1 and #430 CASA 6.7.6 routes."""
    script = HERE / "line_cut.py"
    images = DATA / "oracles/caracal-1.2.2/images"
    msutils = images / "stimela_msutils_VERSION.sif"
    if not dry:
        found = sorted(
            Path(images).glob("stimela_msutils_*.sif"),
            key=lambda p: [int(n) for n in re.findall(r"\d+", p.name)],
        )
        if not found or not shutil.which("apptainer"):
            return None, "missing #430 MSUtils image or apptainer"
        msutils = found[-1]
    container = [
        "apptainer",
        "exec",
        "--containall",
        "--pwd",
        folder,
        "--env",
        f"HOME={folder},OMP_NUM_THREADS=4,OPENBLAS_NUM_THREADS=4",
        "--bind",
        f"{folder}:{folder}",
        "--bind",
        f"{script}:/line_cut.py:ro",
    ]
    subtract = [*container, msutils, "python3", "-B", "/line_cut.py"]
    legacy = images / "stimela_casa_1.7.1.sif"
    casa5 = [
        *container,
        legacy,
        "casa",
        "--nologger",
        "--nogui",
        "--log2term",
        "--nocrashreport",
        "-c",
    ]
    # CASA 5 runs Python 2 in the task namespace. Check a positive marker,
    # since a failed CASA command can exit zero.
    probe = "if callable(mstransform): open('casa5-ready', 'w').close()"
    task = f"mstransform(**{line_cut.casa_options(folder)!r})"
    native = GATE / "venv-casa/bin/python"
    sif = DATA / "oracle-images/rang-o-casa_6.7.6.14.sif"
    candidates = [(legacy, [*casa5, probe], [*casa5, task])]
    for source, prefix in (
        (native, [native, "-I", "-B", script]),
        (sif, [*container, sif, "/opt/casa/bin/python", "-I", "-B", "/line_cut.py"]),
    ):
        candidates.append(
            (source, [*prefix, "probe-casa", folder], [*prefix, "casa", folder])
        )
    if run([*subtract, "probe-sumcols", folder], dry=dry, cwd=folder, check=False):
        return None, "MSUtils sumcols unavailable or unsupported (see chain.log)"
    for source, check, command in candidates:
        if not dry and not Path(source).is_file():
            continue
        if run(check, dry=dry, cwd=folder, check=False, stdin=subprocess.DEVNULL):
            continue
        if dry:
            print("# if supported:", shlex.join(list(map(str, command))))
        elif source != legacy or (folder / "casa5-ready").is_file():
            return ([*subtract, "sumcols", folder], command), None
    if dry:
        return ([*subtract, "sumcols", folder], candidates[0][2]), None
    return None, "no supported L-1 or #430 CASA mstransform with douvcontsub"


def compare(folder, dry):
    v = folder.parent / "venv-main"
    ms = copy_input(folder, "one.ms", dry)
    if not dry:
        hashes = speed.fair.tree_sha(ms)
        save(folder / "input.json", {"source": str(INPUT["221"]), "sha256": hashes})
    fused = [v / "bin/python", "-I", "-B", HERE / "line_cut.py", "one", folder]
    one = timed(folder / "one", fused, 4, [ms], dry)
    if not dry:
        one.update(line_cut.check_output(folder, "one"))
        save(folder / "one/result.json", one)
    commands, reason = oracle_commands(folder, dry)
    control = None
    if commands:
        other = copy_input(folder, "casa.ms", dry)
        if not dry and speed.fair.tree_sha(other) != hashes:
            raise ValueError("different input MS copies")
        both = " && ".join(shlex.join(list(map(str, c))) for c in commands)
        control = timed(folder / "casa", ["bash", "-ec", both], 4, [other], dry)
        if not dry:
            control.update(line_cut.check_output(folder, "casa"))
            save(folder / "casa/result.json", control)
    else:
        print("SKIP #221 control:", reason)
    if not dry:
        valid = one["valid"] and (control is None or control["valid"])
        save(
            folder / "result.json",
            {
                "timing": TIMING,
                "one_pass": one,
                "caracal": control,
                "omitted": reason,
                "valid": valid,
                "caracal_over_one_wall": control["wall_s"] / one["wall_s"]
                if control and valid
                else None,
            },
        )
        if not valid:
            raise ValueError("invalid line timing")
    cleanup(folder, "one.ms", dry)
    if commands:
        cleanup(folder, "casa.ms", dry)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root")
    parser.add_argument("step", choices=["init", "build-main", "build-parent", *INPUT])
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    dry, step = args.dry_run, args.step
    if not re.fullmatch(ROOT, args.root):
        parser.error("unsafe run root")
    root = PurePosixPath(args.root) if dry else Path(args.root)
    if not dry and (root.resolve() != root or not os.getenv("RANG_HEAVY_LOCK_HELD")):
        parser.error("expected a physical path and the host lock")
    if step == "init":
        init(root, dry)
        return
    if not dry:
        environment(root)
    if step.startswith("build-"):
        build(root, step.removeprefix("build-"), dry)
        return
    folder = root / step
    if not dry:
        folder.mkdir()
        for arm in ["main", "parent"] if step == "155" else ["main"]:
            if (
                read(root / f"venv-{arm}/BUILD")["commit"]
                != read(root / "commits.json")[arm]
            ):
                raise ValueError(f"unexpected {arm} wheel")
    if step == "670":
        cube = copy_input(folder, "cube.fits", dry)
        if not dry:
            save(
                folder / "input.json",
                {"source": str(INPUT[step]), "sha256": speed.sha(cube)},
            )
        run(
            [root / "venv-main/bin/python", "-I", "-B", HERE / "count.py", cube],
            dry=dry,
        )
        cleanup(folder, "cube.fits", dry)
    elif step == "221":
        compare(folder, dry)
    else:
        images(folder, dry)


if __name__ == "__main__":
    main()
