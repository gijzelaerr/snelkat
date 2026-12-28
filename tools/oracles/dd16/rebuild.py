# SPDX-License-Identifier: MIT
"""Rebuild DD16's model M12 and its gains from the surviving sub.ms, and check
them against the scores DD16 recorded (research/dd16-rebuild.md).

    python tools/oracles/dd16/rebuild.py BASE SUB.ms          # all stages; resumes
    python tools/oracles/dd16/rebuild.py BASE SUB.ms --only check

BASE is a new, empty directory. It gets DD16's own layout (`dd7-20261125`,
`dd11-20261126`, `20261129-dd16`, ...), and the DD builders are pointed at it,
so nothing under the old roots is read. SUB.ms is opened for reading only.
Everything else comes from this repository. Exit 1: a gate or the final check
failed, and nothing that needs M12 may run on this rebuild.
"""

import argparse
import importlib.util
import json
import shutil
import sys
import time
from pathlib import Path
from types import ModuleType

import numpy as np

HERE = Path(__file__).resolve().parent
RESULTS = HERE.parents[2] / "research" / "results"
OLD = "D:/rang/outputs/"  # where the DD modules expect their roots
START, DD7, DD11, DD13, DD16 = (
    "dd4-20261123/run-02",
    "dd7-20261125",
    "dd11-20261126",
    "dd13-20261127",
    "20261129-dd16",
)
TOLERANCE = 1e-3  # section 3: relative, fixed before any run
FLOOR_JY = 1e-4  # section 3: for the fluxes of the faint apertures


def rd(path):
    return json.loads(Path(path).read_text())


def write(path, record):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(record, indent=1, default=float) + "\n")


def moved(value, base):
    """`value` with every path under OLD moved to `base`."""
    if isinstance(value, Path) and value.as_posix().startswith(OLD):
        return Path(base) / value.as_posix()[len(OLD) :]
    if isinstance(value, dict):
        return {k: moved(v, base) for k, v in value.items()}
    return value


def relocate(module, base, seen=None):
    """Point `module`, and every DD module it holds, at `base`."""
    seen = set() if seen is None else seen
    if id(module) in seen:
        return
    seen.add(id(module))
    for name, value in list(vars(module).items()):
        if name.startswith("__"):
            continue
        if isinstance(value, ModuleType):
            file = getattr(value, "__file__", None)
            if file and HERE.parent in Path(file).resolve().parents:
                relocate(value, base, seen)
        elif isinstance(value, (Path, dict)):
            new = moved(value, base)
            if new != value:
                setattr(module, name, new)


def load(base):
    """dd16.py with all its roots under `base`."""
    spec = importlib.util.spec_from_file_location("dd16_rebuilt", HERE / "dd16.py")
    dd16 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(dd16)
    relocate(dd16, Path(base))
    return dd16


# -- stages ----------------------------------------------------------------------------


def inputs(dd16, base, subms):
    """The run directory DD4 and DD7 shared, the bad baselines and DD5's k."""
    run = base / START
    if run.exists():
        shutil.rmtree(run)  # an interrupted earlier attempt of this stage
    run.parent.mkdir(parents=True, exist_ok=True)
    dd4, dd7 = dd16.dd4, dd16.dd10.dd7
    dd4.setup(subms, dd16.dd14.CATSEL, run)
    real = base / DD7 / "real"
    real.mkdir(parents=True, exist_ok=True)
    for name in ("facets.reg", "header.json", "setup.json", "model0.npy"):
        shutil.copy(run / name, real / name)
    setup = rd(run / "setup.json")
    setup["dd5"] = {"k": rd(RESULTS / "dd5-sim" / "noise.json")["k"]}
    write(base / DD7 / "b" / "setup.json", setup)
    listed = rd(RESULTS / "gemclean-heldout.json")["pilot"]["extra_flag_baselines"]
    write(dd7.BAD, {"list": [{"a1": int(p), "a2": int(q)} for p, q, _ in listed]})
    # DD16's held-out baselines must come out as recorded: same rows, same flags
    _, _, rows, pairs = dd16.contexts(base / DD16)
    kept = rd(RESULTS / "dd16-real" / "heldout.json")
    if pairs.tolist() != kept["pairs"] or int(rows.sum()) != kept["rows"]:
        raise SystemExit("inputs: the held-out baselines are not DD16's")


def start(dd16, base, _):
    """M0c: DD4's arm DI0 (one direction, pinned gains)."""
    dd16.dd4.arm_r(base / START, di0=True)
    last = base / START / "DI0" / "cycle-4" / "model.npy"
    shutil.copy(last, base / DD7 / "b" / "sky.npy")


def deep(dd16, base, _, slots=8):
    """DD7's deep clean, then RM with gate G2 (1e-3 Jy of DD7's fluxes).
    f64 minor loop: the f32 default of 172c1ce3 fails G2 (dd17, section 13)."""
    dd7 = dd16.dd10.dd7
    dd6 = dd7.dd6
    if "-multiscale-double" not in dd6.GEMCLEAN_ARGS:
        dd6.GEMCLEAN_ARGS = [*dd6.GEMCLEAN_ARGS, "-multiscale-double"]
    root = base / DD7
    dd6.deep(root / "real", root / "deep-real", slots)
    dd7.compose(root)


def first(dd16, base, _):
    """R-Q6: six cycles from RM and the solve on M6 (DD11). Its cycle-0 solve
    was DD10's arm RL: the same solver call, made here."""
    dd10, dd11 = dd16.dd10, dd16.dd11
    root = base / DD11
    if not (root / "psf" / "real.json").exists():
        dd10.psf(root, "real")
    if not (root / "reuse" / "R0-info.json").exists():
        ctx = dd10.base_ctx(root, "real")
        models = dd16.dd4.facet_models(ctx, np.load(dd11.START["real"]))
        got = dd11.solve_cycle(ctx, models, "gs", second=True)
        k = rd(base / DD7 / "b" / "setup.json")["dd5"]["k"]
        record, _ = dd11.cycle_scores(ctx, models, "gs", got["sol"], got["sol2"], k)
        (root / "reuse").mkdir(parents=True, exist_ok=True)
        np.savez_compressed(
            root / "reuse" / "R0-gains.npz",
            gains=np.asarray(got["sol"].gains),
            flags=np.asarray(got["sol"].flags),
        )
        write(root / "reuse" / "R0-info.json", {"solve": record})
    dd11.loop(root, "R-Q6")


def second(dd16, base, _):
    """DD16's own setup (gates G0 and G1) and its loop R-K12 to M12."""
    # G0 compares the PSF peak with DD13's: DD16's archived copy of that number
    archived = RESULTS / "dd16-real" / "gate" / "psf-real.json"
    (base / DD13 / "psf").mkdir(parents=True, exist_ok=True)
    shutil.copy(archived, base / DD13 / "psf" / "real.json")
    root = base / DD16
    if not (root / "gate" / "G1.json").exists():
        dd16.setup(root)
    dd16.loop(root)


def arms(dd16, base, _):
    """The scored solves on M12: R (four directions) and DI (one)."""
    for name in ("R", "DI"):
        dd16.arm(base / DD16, "M12", name)


# -- the check (section 3) -------------------------------------------------------------


def compare(mine, kept):
    """[(what, new, recorded, allowed, ok)] for one arm's scores."""
    rows = []

    def add(what, new, old, allowed):
        ok = bool(np.isfinite(new) and abs(new - old) <= allowed)
        rows.append((what, float(new), float(old), float(allowed), ok))

    for k in range(3):
        old = kept["rms"][k]
        add(f"off-axis rms d{k + 1}", mine["rms"][k], old, TOLERANCE * old)
    for key in ("field_rms", "peak", "heldout"):
        add(key, mine[key], kept[key], TOLERANCE * abs(kept[key]))
    for facet, old in kept["flux"]["per_aperture"].items():
        new = mine["flux"]["per_aperture"][facet]
        if [(a["y"], a["x"]) for a in new] != [(a["y"], a["x"]) for a in old]:
            rows.append((f"apertures {facet}", np.nan, np.nan, 0.0, False))
            continue
        for a, b in zip(new, old, strict=True):
            for key in ("model", "restored"):
                allowed = max(TOLERANCE * abs(b["cat"]), FLOOR_JY)
                add(f"{key} {facet} ({b['y']}, {b['x']})", a[key], b[key], allowed)
    return rows


def scores(dd16, base):
    """DD16's scores of R and DI on the rebuilt M12, by its own functions."""
    root = base / DD16
    ctx = dd16.dd10.base_ctx(root, "real")
    psf = np.load(root / "psf" / "real.npy")
    model = np.load(dd16.model_path(root, "M12"))
    discs, omega = dd16.catalogue_apertures(), rd(root / "gate" / "G0.json")["omega"]
    out = {}
    for name in ("R", "DI"):
        at = root / "points" / "M12" / name
        residual = np.load(at / "residual.npy").astype(np.float64)
        out[name] = {
            "rms": dd16.offaxis_rms(ctx, residual),
            **dd16.field(ctx, residual, model, psf),
            "flux": dd16.aperture_flux(discs, model, residual, omega),
            "heldout": rd(at / "info.json")["heldout"],
        }
    return out


def path_taken(base):
    """Reported only: each cycle's noise and component count, beside DD16's."""
    rows = []
    for cycle in range(12):
        if cycle < 6:
            at = base / DD11 / "loop" / "R-Q6"
            old = RESULTS / "dd11-start" / "loop" / "R-Q6" / f"cycle-{cycle}.json"
        else:
            at = base / DD16 / "loop" / "R-K12"
            old = RESULTS / "dd16-real" / "loop" / f"cycle-{cycle}.json"
        new, old = rd(at / f"cycle-{cycle}" / "info.json"), rd(old)
        rows.append(
            {
                "cycle": cycle,
                "sigma": [r["residual_sigma_d1_d3"] for r in (new, old)],
                "components": [r["hogbom"]["n"] for r in (new, old)],
                "iterations": [r["solve"]["iterations"] for r in (new, old)],
            }
        )
    return rows


def check(dd16, base, _):
    got, kept = scores(dd16, base), rd(RESULTS / "dd16-real" / "score-M12.json")["arms"]
    rows = {name: compare(got[name], kept[name]) for name in got}
    passed = all(row[-1] for part in rows.values() for row in part)
    write(
        base / "check.json",
        {
            "passes": passed,
            "tolerance": TOLERANCE,
            "floor_jy": FLOOR_JY,
            "rows": rows,
            "cycles": path_taken(base),
            "model_sha256": dd16.sha_file(dd16.model_path(base / DD16, "M12")),
        },
    )
    for name, part in rows.items():
        for what, new, old, allowed, ok in part:
            mark = "ok  " if ok else "FAIL"
            print(f"{mark} {name:2s} {what:28s} {new:.6g} {old:.6g} +-{allowed:.1g}")
    print("REPRODUCED" if passed else "NOT REPRODUCED: no arm that needs M12 may run")
    if not passed:
        raise SystemExit(1)


STAGES = {
    "inputs": inputs,
    "start": start,
    "deep": deep,
    "first": first,
    "second": second,
    "arms": arms,
    "check": check,
}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("base", type=Path)
    parser.add_argument("subms", type=Path)
    parser.add_argument("--only", choices=STAGES, help="run this stage again")
    args = parser.parse_args(argv)
    base = args.base.resolve()
    if base.as_posix() + "/" == OLD:
        parser.error("BASE must be a new directory, not the old outputs root")
    done = base / "stages.json"
    record = rd(done) if done.exists() else {}
    dd16 = load(base)
    for name in [args.only] if args.only else STAGES:
        if name in record and not args.only:
            print(f"{name}: done before")
            continue
        began = time.perf_counter()
        STAGES[name](dd16, base, args.subms.resolve())
        record[name] = {"seconds": time.perf_counter() - began}
        write(done, record)
        print(f"{name}: {record[name]['seconds']:.0f} s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
