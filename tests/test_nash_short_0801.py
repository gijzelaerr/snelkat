# SPDX-License-Identifier: MIT
"""Offline planning checks. No lock, Git, network, CASA, builds or MS needed."""

import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path, PurePosixPath

import numpy as np
import pytest
from test_heavy_lock_msys import git_bash

HERE = Path(__file__).resolve().parents[1] / "research/results/nash-short-0801"
ROOT = "/home/gijs/rang-data/outputs/20261228-short"


def load(file):
    spec = importlib.util.spec_from_file_location("short_" + file.stem, file)
    module = importlib.util.module_from_spec(spec)
    # The archived speed harness adds its own import paths.
    original = sys.path.copy()
    try:
        spec.loader.exec_module(module)
    finally:
        sys.path[:] = original
    return module


plan = load(HERE / "plan.py")
count = load(HERE / "count.py")
guard = load(HERE / "nightly/guard.py")
line = load(HERE / "line_cut.py")


def bash():
    """On Windows Git Bash: from PowerShell a bare `bash` is WSL's launcher,
    whose shell expands the `$5` of a script given with -c once more."""
    if sys.platform == "win32":
        return git_bash()
    return shutil.which("bash") or pytest.skip("bash unavailable")


def preview(root):
    return subprocess.run(
        [bash(), "chain.sh", "--dry-run", root],
        cwd=HERE,
        env=dict(os.environ, PYTHON=sys.executable),
        capture_output=True,
        text=True,
        check=False,
    )


def test_dry_run():
    result = preview(ROOT)
    assert result.returncode == 0, result.stderr
    commands = result.stdout.splitlines()
    jobs = [s for s in commands if "heavy_lock.py run" in s]
    assert [s.split()[-1] for s in jobs] == [
        "init",
        "build-main",
        "build-parent",
        "670",
        "221",
        "155",
        "134",
    ]
    assert all("nice -n 19 ionice -c3" in s for s in jobs)
    assert all("--slots" in s and "--mem" in s for s in jobs[:4])
    assert all("heavy_lock.py run -- nice" in s for s in jobs[4:])
    assert sum("tools/wheel/build.py" in s for s in commands) == 2
    images = [s for s in commands if " -m snel.gemclean " in s]
    assert len(images) == 11
    assert [s.split("venv-")[1].split("/")[0] for s in images[:6]] == [
        "parent",
        "main",
        "main",
        "parent",
        "parent",
        "main",
    ]
    assert all(" -multiscale " in s and " -j 16 " in s for s in images[:6])
    for n, s in zip((1, 4, 8, 16, 32), images[6:], strict=True):
        assert f" -j {n} " in s and f"RAYON_NUM_THREADS={n} " in s
        assert " -multiscale " not in s and " -data-column DATA " in s
        assert " -auto-mask 10.0 " in s and "-auto-mask-nmiter 12" in s
        assert f"{ROOT}/134/run.ms" in s
    assert sum(s.startswith("+ cp -a ") for s in commands) == 5
    for i, s in enumerate(commands):
        if s.startswith("+ cp -a "):
            assert commands[i - 2 : i] == ["+ quota -s -w", "+ quota -w"]
            assert s.split()[-1].startswith(ROOT + "/")
    assert "probe-sumcols" in result.stdout and "probe-casa" in result.stdout


@pytest.mark.parametrize(
    "root",
    [
        ROOT + "/",
        ROOT + "/../x",
        ROOT.replace("28-", "-"),
        ROOT.replace("gijs", "elsewhere"),
        "/tmp/20261228-short",
    ],
)
def test_wrong_root_even_in_preview(root):
    result = preview(root)
    assert result.returncode == 2 and not result.stdout


def test_failure_is_logged_and_later_jobs_run():
    # Exercise step() in preview. The stand-in interpreter fails only #221.
    command = """
    preview_step() { if [[ $5 == 221 ]]; then return 7; fi; }
    PYTHON=preview_step
    source chain.sh --dry-run "$1"
    """
    result = subprocess.run(
        [bash(), "-c", command, "chain.sh", ROOT],
        cwd=HERE,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 1
    assert "end 221 rc=7" in result.stdout
    assert "end 155 rc=0" in result.stdout and "end 134 rc=0" in result.stdout


def test_pure_preview_cannot_run_commands(monkeypatch, capsys):
    def forbidden(*args, **kwargs):
        raise AssertionError(args)

    monkeypatch.setattr(subprocess, "run", forbidden)
    for step in ["init", "build-main", "build-parent", *plan.INPUT]:
        monkeypatch.setattr(sys, "argv", ["plan.py", ROOT, step, "--dry-run"])
        plan.main()
    assert "sampler.py" in capsys.readouterr().out


@pytest.mark.parametrize("value", ["9499G", "9499G*", "9726976M", str(9499 << 20)])
def test_quota_boundary(value):
    text = f"Filesystem space quota\n/dev/sda 3G\nserver:/home {value} 10000G"
    assert plan.check_quota(text, 1) == 9499
    with pytest.raises(ValueError):
        plan.check_quota(text, 2)


@pytest.mark.parametrize(
    "text", ["", "/dev/home", "/dev/a 5G\n/dev/b ???", "/dev/a 9.3T"]
)
def test_quota_fails_closed(text):
    with pytest.raises(ValueError):
        plan.check_quota(text, 1)


def test_cleanup_rejects_unowned_paths():
    for folder, name in [
        (ROOT + "/155", "../run.ms"),
        (ROOT + "/221", "one-out.ms"),
        (ROOT + "-old/134", "run.ms"),
    ]:
        with pytest.raises(ValueError, match="unsafe"):
            plan.cleanup(PurePosixPath(folder), name, dry=True)


def test_pairs_keep_direction_and_refuse_mismatch():
    runs = {
        name: {
            "wall_s": t,
            "cpu_s": t * 2,
            "valid": True,
            "products": {"image.fits": "a"},
        }
        for name, t in zip(
            ("A1", "B1", "B2", "A2", "A3", "B3"), (10, 7, 6, 10, 10, 9), strict=True
        )
    }
    score = plan.score("155", runs)
    assert score["valid"] and score["byte_identical"]
    assert score["wall_s"] == {"main_over_parent": [0.7, 0.6, 0.9], "median": 0.7}
    runs["A2"]["products"] = {"image.fits": "b", "mask": "c"}
    score = plan.score("155", runs)
    assert not score["byte_identical"] and not score["valid"]
    assert score["differences"]["A2"] == ["image.fits", "mask"]


def test_curve_and_binding():
    runs = {
        f"j{n}": {"wall_s": 64 / n, "valid": True, "products": {"image": "x"}}
        for n in plan.THREADS
    }
    assert plan.score("134", runs)["speedup_16_to_32"] == 2
    runs["j4"]["valid"] = False
    assert not plan.score("134", runs)["valid"]
    for n in plan.THREADS:
        cpus = plan.binding(n)[1].split("=")[1].split(",")
        assert len(set(cpus)) == n and "0" not in cpus
    runs.pop("j8")
    with pytest.raises(ValueError):
        plan.score("134", runs)


def test_missing_product_is_not_a_match(tmp_path):
    with pytest.raises(ValueError):
        plan.products(tmp_path, 1)
    for band in ("0000", "MFS"):
        for kind in ("dirty", "image", "model", "psf", "residual"):
            (tmp_path / f"image-{band}-{kind}.fits").write_bytes(b"pixels")
    (tmp_path / "image-mask.json").write_bytes(b"{}")
    before = plan.products(tmp_path, 1)
    (tmp_path / "image-report.json").write_text("time varies")
    assert plan.products(tmp_path, 1) == before
    (tmp_path / "image-0000-image.fits").write_bytes(b"Pixels")
    assert plan.products(tmp_path, 1) != before
    (tmp_path / "image-mask.json").unlink()
    with pytest.raises(ValueError):
        plan.products(tmp_path, 1)


def test_sumcols_must_support_subtraction():
    def supported(ms, first, second, output, subtract=False):
        return first, second, output, subtract

    bound = line.sumcols_args(supported, "cut.ms")
    assert supported(*bound.args, **bound.kwargs) == (
        "CORRECTED_DATA",
        "MODEL_DATA",
        "CORRECTED_DATA",
        True,
    )
    with pytest.raises(ValueError):
        line.sumcols_args(lambda a, b, c, out: None, "cut.ms")


def test_missing_control(monkeypatch):
    monkeypatch.setattr(plan.shutil, "which", lambda tool: None)
    monkeypatch.setattr(plan.Path, "glob", lambda *args: [])
    cmd, reason = plan.oracle_commands(PurePosixPath(ROOT) / "221", False)
    assert cmd is None and "MSUtils" in reason


def test_same_casa_and_one_pass_settings():
    folder = PurePosixPath(ROOT) / "221"
    opts = line.casa_options(folder)
    assert opts["douvcontsub"] and opts["regridms"]
    assert opts["fitspw"] == line.FIT and opts["fitorder"] == 1
    assert opts["outframe"] == "BARY" and opts["datacolumn"] == "corrected"
    assert all(opts[k] == v for k, v in line.GRID.items())
    assert opts["vis"] == str(folder / "casa.ms")
    assert opts["outputvis"] == str(folder / "casa-out.ms")


def test_mask_count_matches_production_warning():
    from snel import line_imcontsub as fit

    freq = 1353278320.3125 + 1671875 * np.arange(94)
    data = np.ones((94, 1, 5))
    mask = np.zeros_like(data)
    mask[40:45, 0, 0] = 1
    mask[4:26, 0, 1] = 1
    mask[:3, 0, 2] = 1
    mask[:, 0, 3] = 1
    mask[10, 0, 4] = 1
    data[10, 0, 4] = np.nan
    summary = count.counts(freq, data, mask)

    def block(sl):
        return data[:, 0].T[sl], (1 - mask[:, 0].T[sl])

    noise = np.concatenate(
        [row for _, _, row in fit._fit_blocks(freq, 5, block, 3, 1000, 0, True)]
    )
    assert summary["noisy"] == int((noise > fit.NOISE_LIMIT).sum()) > 0
    assert summary["masked_spectra"] == 4
    assert summary["channels"][10]["masked_finite"] == 2
    assert summary["channels"][10]["underdetermined"] == 2
    reverse = count.counts(freq[::-1], data[::-1], mask[::-1])
    assert [r["noisy"] for r in reverse["channels"]] == [
        r["noisy"] for r in reversed(summary["channels"])
    ]
    assert not count.counts(freq, data, mask * 0)["valid"]


def test_nightly_only_starts_on_idle_host():
    free = "exclusive: free\nshared: 0/36 slots, 0/192 GB\nbooked 0 slots, using ~0.0 cores"
    assert guard.idle(free)
    for status in (
        "",
        free.replace("free", "busy"),
        free.replace("0/36", "4/36"),
        free + "\nqueue 1: ticket (exclusive, waited 1 min)",
        free + "\nqueue 1: ticket (4 slots 8 GB, normal)",
    ):
        assert not guard.idle(status)
