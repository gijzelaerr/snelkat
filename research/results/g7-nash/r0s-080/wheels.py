# SPDX-License-Identifier: MIT
"""Build once from the specified main, and verify both R installations before timing."""

import hashlib
import json
import os
import subprocess
import sys
import urllib.request
import zipfile
from email.parser import BytesParser
from pathlib import Path

import tomllib

# chain.sh runs from the candidate checkout. The runner itself can postdate it.
REPO = Path.cwd()
PYPI = "https://pypi.org/simple"
OLD = "snelkat-0.7.0-cp310-abi3-manylinux_2_28_x86_64.whl"


def output(*cmd):
    return subprocess.check_output(cmd, cwd=REPO, text=True).strip()


def check_source(commit):
    for ref in ("HEAD", "refs/heads/main"):
        if output("git", "rev-parse", "--verify", ref) != commit:
            raise ValueError(f"{ref} differs from {commit}")
    if output("git", "status", "--porcelain", "--untracked-files=all"):
        raise ValueError("dirty source tree")
    project = tomllib.loads((REPO / "pyproject.toml").read_text())["project"]
    if project["name"] != "snelkat" or not project.get("version"):
        raise ValueError("expected a snelkat checkout with a declared version")
    return project["version"]


def wheel_sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def artifacts(root, commit, declared_version):
    """build.py records the source revision beside the wheel, not in its filename."""
    build = root / "build"
    if (build / "source-commit.txt").read_text().strip() != commit:
        raise ValueError("wheel source commit differs from requested main")
    if (build / "source-status.txt").read_text().strip():
        raise ValueError("wheel built from a dirty tree")
    (new,) = (build / "dist").glob("*.whl")
    digest, rel, size = (build / "sha256.txt").read_text().split()
    if new != build / rel or int(size) != new.stat().st_size:
        raise ValueError("wheel differs from build manifest")
    # Both wheels can declare 0.7.0. Each source has its own expected digest.
    files = {
        "A": (new, digest, declared_version),
        "B": (root / OLD, os.environ["WHEEL_SHA"], "0.7.0"),
    }
    for path, expected, version in files.values():
        if wheel_sha(path) != expected:
            raise ValueError(f"wrong wheel SHA-256: {path}")
        with zipfile.ZipFile(path) as z:
            (name,) = [p for p in z.namelist() if p.endswith(".dist-info/METADATA")]
            meta = BytesParser().parsebytes(z.read(name))
            if (meta["Name"], meta["Version"]) != ("snelkat", version):
                raise ValueError(f"wrong wheel metadata: {path}")
    return files


def verify(root, commit):
    declared_version = check_source(commit)
    result = {}
    files = artifacts(root, commit, declared_version)
    for arm, (wheel, digest, version) in files.items():
        venv = root / f"venv-{arm}"
        python = venv / "bin/python"
        installed, module = output(
            python,
            "-IB",
            "-c",
            "from importlib.metadata import version; import snel._core as c; "
            "print(version('snelkat')); print(c.__file__)",
        ).splitlines()
        if installed != version or not (venv / "bin/snel").is_file():
            raise ValueError(f"wrong installation: {venv}")
        # Verify the installed code against the exact artifact, including the native module.
        package = Path(module).parent
        if (
            not package.resolve().is_relative_to(venv.resolve())
            or package.name != "snel"
        ):
            raise ValueError(f"unexpected package path: {package}")
        with zipfile.ZipFile(wheel) as z:
            z.getinfo(f"snel/{Path(module).name}")
            for p in z.namelist():
                if not p.startswith("snel/") or p.endswith("/"):
                    continue
                if (package.parent / p).read_bytes() != z.read(p):
                    raise ValueError(f"installed file differs: {arm} {p}")
        result[arm] = {
            "main_sha": commit,
            "declared_version": declared_version,
            "source": commit if arm == "A" else "PyPI",
            "version": installed,
            "wheel": str(wheel),
            "wheel_sha256": digest,
            "extension_sha256": wheel_sha(Path(module)),
            "freeze": output("uv", "pip", "freeze", "-p", python).splitlines(),
        }
    return result


def install(root, commit, fair_dir, config):
    check_source(commit)
    # Do not inherit a private package index. Pin both environments to amendment 14.
    for key in list(os.environ):
        if key.startswith(
            ("UV_INDEX", "UV_DEFAULT_INDEX", "UV_EXTRA_INDEX", "UV_FIND_LINKS", "PIP_")
        ):
            del os.environ[key]
    os.environ.update(UV_NO_CONFIG="1", UV_INDEX_URL=PYPI, CARGO_BUILD_JOBS="16")
    subprocess.run(
        [
            sys.executable,
            REPO / "tools/wheel/build.py",
            root / "build",
            "--target-cpu",
            "x86-64",
        ],
        cwd=REPO,
        check=True,
    )
    declared_version = check_source(commit)
    with urllib.request.urlopen("https://pypi.org/pypi/snelkat/0.7.0/json") as response:
        (url,) = [f["url"] for f in json.load(response)["urls"] if f["filename"] == OLD]
    urllib.request.urlretrieve(url, root / OLD)
    freeze = json.loads((fair_dir / "BUILD-W.json").read_text())["freeze"]
    pins = [p for p in freeze if p.split()[0] != "snelkat"]
    for arm, (path, _, _) in artifacts(root, commit, declared_version).items():
        venv = root / f"venv-{arm}"
        subprocess.run(["uv", "venv", "-p", "3.12", venv], check=True)
        subprocess.run(
            ["uv", "pip", "install", "-p", venv / "bin/python", path, *pins], check=True
        )
        subprocess.run([venv / "bin/snel", "config", "check", config], check=True)
    return verify(root, commit)


if __name__ == "__main__":
    print(check_source(sys.argv[1]))
