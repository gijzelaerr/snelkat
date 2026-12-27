# SPDX-License-Identifier: MIT
"""#678, B and C on the 24 stored snapshots, as amendment 5 has them.

    python snapshots.py --root RUN_ROOT [--dry-run]

RUN_ROOT is the root of the first run: its cuts, its wheel and its off images are
read, and everything new goes to RUN_ROOT/b5. No selfcal, no large MS. Nothing is
deleted. See README.md, "The second run".
"""

import argparse
import hashlib
import json
import math
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # python -I leaves it out

import plan
from plan import CUTS, INPUT, PIXEL, good, read, require, save

COLUMN = "CORRECTED_DATA"
FLOOR = 3  # times the noise of the Stokes Q image: the level no image cleans below
GAINS = {"reference": "0.3", "reference-2": "0.15", "reference-3": "0.075"}
OFF = {arm: plan.ARMS[arm] for arm in plan.OFF}
MIN_TOTAL, MIN_BAND, MIN_OVER = 12, 4, 3
GROWTH = 30  # GiB
BUILD = "3ad97fdc568539d7c44698ad51437066ea6a43b8"
LABEL = "post hoc"  # amendment 5 was written after the first run was read
KINDS = ("dirty", "psf", "model", "residual", "image")


def command(root, band, cut, out, flags, niter=60000):
    side = str(7200 // PIXEL[band])
    return [
        root / "venv-RL/bin/gemclean",
        *("-name", out / "image", "-j", str(plan.THREADS), "-data-column", COLUMN),
        *("-no-update-model-required", "-size", side, side),
        *("-scale", f"{PIXEL[band]}asec", "-weight", "briggs", "0"),
        *("-niter", str(niter), *flags),
        root / band / "cuts" / f"{cut}.ms",
    ]


def lanes(jobs, work):
    """Four at once. The first failure cancels what has not started."""
    with ThreadPoolExecutor(plan.LANES) as pool:
        futures = [pool.submit(work, *job) for job in jobs]
        try:
            return [future.result() for future in futures]
        except BaseException:
            pool.shutdown(cancel_futures=True)
            raise


def load(new):
    rows = {}
    for line in (new / "runs.jsonl").read_text().splitlines():
        row = json.loads(line)
        key = row["band"], row["cut"], row["arm"]
        require(key not in rows, f"duplicate image {key}")
        rows[key] = row
    return rows


def stored(directory, kind):
    from astropy.io import fits

    return fits.getdata(directory / f"image-{kind}.fits", memmap=False)


def plane(directory):
    return stored(directory, "image").squeeze()


def brightest(restored, sigma):
    """Pixels of every island above 10 sigma, by falling peak."""
    islands = plan.find_islands(restored > 10 * sigma, "8")
    return sorted(islands, key=lambda i: -max(restored[p] for p in i))


def errors(restored, reference, islands):
    """Restored peak within each island over that of the reference, minus 1."""
    result = []
    for island in islands:
        ys, xs = zip(*island)
        value = float(restored[ys, xs].max()) / float(reference[ys, xs].max()) - 1
        result.append(value if math.isfinite(value) else None)
    return result


def flux_ok(errs, peaks, sigma):
    return all(
        e is not None and (abs(e) <= 0.03 or abs(e) * peak <= 3 * sigma)
        for e, peak in zip(errs, peaks)
    )


def no_worse(on, off, peaks, sigma):
    if None in on:
        return False
    if None in off:
        return True
    k = max(range(len(on)), key=lambda i: abs(on[i]))
    allowed = max(map(abs, off)) + max(0.01, sigma / peaks[k])
    return abs(on[k]) <= allowed


def same_bytes(a, b):
    """Not `array_equal`, which passes +0.0 against -0.0 and any two NaNs."""
    return a.shape == b.shape and a.dtype == b.dtype and a.tobytes() == b.tobytes()


def judge_pair(off, on, off_errors, on_errors, identical, peaks, sigma):
    """The reasons why a pair fails. An empty list is a pass."""
    reasons = []
    if on["stop"] == "Diverged":
        reasons.append("on diverged")
    if not off["major_cycles_over_lost_share"]:
        # The option had nothing to do, so it must have done nothing.
        if not identical:
            reasons.append("off within its limit, but on differs")
        return reasons
    return reasons + every_pair(off_errors, on_errors, peaks, sigma)


def every_pair(off_errors, on_errors, peaks, sigma):
    """The two flux conditions. Before amendment 5 every pair had to meet them."""
    reasons = []
    if not flux_ok(on_errors, peaks, sigma):
        reasons.append("flux")
    if not no_worse(on_errors, off_errors, peaks, sigma):
        reasons.append("worse than off")
    return reasons


def references(root, new, floors):
    """Shallower until no cycle is over the limit, at most three times."""
    todo, chosen = [(band, cut) for band in INPUT for cut in CUTS], {}
    for arm, gain in GAINS.items():

        def work(band, cut, arm=arm, gain=gain):
            out = new / band / cut / arm
            out.mkdir(parents=True)
            flags = ["-auto-threshold", "3", "-threshold", repr(floors[band, cut])]
            flags += ["-no-fast-subminor", "-mgain", gain, "-nmiter", "200"]
            cmd = command(root, band, cut, out, flags)
            plan.timed(new, out, cmd, band, arm, False, cut)

        lanes(todo, work)
        rows = load(new)
        for key in todo:
            chosen[key] = rows[(*key, arm)]
        todo = [k for k in todo if chosen[k]["major_cycles_over_lost_share"]]
    return chosen


def noise(root, new):
    def work(band, cut):
        out = new / band / cut / "noise"
        out.mkdir(parents=True)
        cmd = command(root, band, cut, out, ["-pol", "Q"], niter=0)
        plan.timed(new, out, cmd, band, "noise", False, cut)

    lanes([(band, cut) for band in INPUT for cut in CUTS], work)
    floors = {}
    for (band, cut, _), row in load(new).items():
        sigma = row["residual_mad_sigma"]
        require(sigma and math.isfinite(sigma), f"no noise for {band}/{cut}")
        floors[band, cut] = FLOOR * sigma
    return floors


def pairs(root, new, kept, floors):
    """Off and on of one cut and arm in one lane. The first of them alternates."""

    def work(band, cut, arm, flags, on_first):
        for on in (on_first, not on_first):
            name = arm + ("-on" if on else "")
            out = new / band / cut / name
            out.mkdir(parents=True)
            every = ["-auto-threshold", "3", "-threshold", repr(floors[band, cut])]
            repeat = ["-repeat-lost-cycles"] if on else []
            cmd = command(root, band, cut, out, [*every, *flags, *repeat])
            plan.timed(new, out, cmd, band, name, False, cut)

    jobs = []
    for band in INPUT:
        cuts = [cut for b, cut in kept if b == band]
        for i, cut in enumerate(cuts):
            for k, (arm, flags) in enumerate(OFF.items()):
                jobs.append((band, cut, arm, flags, bool((i + k) % 2)))
    lanes(jobs, work)


def eligible(new, chosen):
    kept, dropped = {}, {}
    for (band, cut), ref in chosen.items():
        directory, sigma = new / band / cut / ref["arm"], ref["residual_mad_sigma"]
        restored = plane(directory)
        islands = brightest(restored, sigma)
        reasons = plan.drop_reasons(ref, {"islands": len(islands)})
        if reasons:
            dropped[f"{band}/{cut}"] = reasons
        else:
            five = islands[:5]
            peaks = [float(max(restored[p] for p in island)) for island in five]
            kept[band, cut] = {
                "arm": ref["arm"],
                "mgain": GAINS[ref["arm"]],
                "sigma": sigma,
                "islands": len(islands),
                "five": five,
                "peaks": peaks,
            }
    return kept, dropped


def first_run(root, new, kept, dropped):
    """How wrong the first run's off images are. Read, and not part of any rule."""
    result = []
    for line in (root / "runs.jsonl").read_text().splitlines():
        row = json.loads(line)
        if row["arm"] not in OFF:
            continue
        key = row["band"], row["cut"]
        require(good(row), f"{key}: the first run's {row['arm']} image failed")
        entry = {
            "image": "/".join((*key, row["arm"])),
            "over": row["major_cycles_over_lost_share"],
            "worst_lost_share": row["worst_lost_share"],
            "stop": row["stop"],
        }
        if key in kept:
            ref = kept[key]
            old = plane(root / key[0] / "b" / key[1] / row["arm"])
            truth = plane(new / key[0] / key[1] / ref["arm"])
            errs = errors(old, truth, ref["five"])
            entry["errors"] = errs
            entry["flux_ok"] = flux_ok(errs, ref["peaks"], ref["sigma"])
        else:
            entry["no_reference"] = dropped["/".join(key)]
        result.append(entry)
    return result


def score(new, kept):
    rows, result = load(new), []
    for (band, cut), ref in kept.items():
        directory = new / band / cut
        truth = plane(directory / ref["arm"])
        for arm in OFF:
            off, on = rows[band, cut, arm], rows[band, cut, arm + "-on"]
            errs = [
                errors(plane(directory / name), truth, ref["five"])
                for name in (arm, arm + "-on")
            ]
            identical = all(
                same_bytes(
                    stored(directory / arm, kind),
                    stored(directory / (arm + "-on"), kind),
                )
                for kind in KINDS
            )
            limits = ref["peaks"], ref["sigma"]
            failed = judge_pair(off, on, *errs, identical, *limits)
            result.append(
                {
                    "pair": f"{band}/{cut}/{arm}",
                    "reference_mgain": ref["mgain"],
                    "off_over": off["major_cycles_over_lost_share"],
                    "on_over": on["major_cycles_over_lost_share"],
                    "taken_back": on["cycles_taken_back"],
                    "stops": [off["stop"], on["stop"]],
                    "sigmas": [off["residual_mad_sigma"], on["residual_mad_sigma"]],
                    "identical": identical,
                    "off_errors": errs[0],
                    "on_errors": errs[1],
                    "wall_s": [off["wall_s"], on["wall_s"]],
                    "failed": failed,
                    "failed_old_rule": every_pair(*errs, *limits),
                }
            )
    return result


def testable(kept):
    counts = {band: sum(b == band for b, _ in kept) for band in INPUT}
    return len(kept) >= MIN_TOTAL and min(counts.values()) >= MIN_BAND, counts


def verdict(result):
    over = sum(bool(pair["off_over"]) for pair in result)
    off, on = (sum(pair["wall_s"][i] for pair in result) for i in (0, 1))
    if over < MIN_OVER:
        b = "not tested"
    else:
        b = "fail" if any(pair["failed"] for pair in result) else "pass"
    old = {p["pair"]: p["failed_old_rule"] for p in result if p["failed_old_rule"]}
    return {
        "rule": LABEL,
        "B": b,
        "C": "pass" if on <= 1.1 * off else "fail",
        "wall_ratio": on / off,
        "off_images_over_limit": over,
        "failed": {p["pair"]: p["failed"] for p in result if p["failed"]},
        "failed_old_rule": old,
    }


def table(answer):
    def cells(errs):
        return " ".join("nan" if e is None else f"{100 * e:+.1f}" for e in errs)

    lines = [f"{LABEL}: first run, image, cycles over, worst share, five errors in %"]
    for r in answer["first_run"]:
        worst = r["worst_lost_share"]
        worst = f"{worst:.2f}" if isinstance(worst, float) else worst
        errs = cells(r["errors"]) if "errors" in r else f"none: {r['no_reference']}"
        lines.append(f"{r['image']} {r['over']} {worst} | {errs}")
    lines.append(
        f"{LABEL}: pairs, over off/on, taken back, five errors in % off | on, "
        "failed | failed by the rule before amendment 5"
    )
    for p in answer.get("pairs", []):
        lines.append(
            f"{p['pair']} {p['off_over']}/{p['on_over']} {p['taken_back']} | "
            f"{cells(p['off_errors'])} | {cells(p['on_errors'])} | "
            f"{p['failed']} | {p['failed_old_rule']}"
        )
    return "\n".join(lines)


def check_build(root):
    """The running Python is the first run's venv, with the wheel of the pinned commit."""
    venv = root / "venv-RL"
    receipt = read(venv / "BUILD")
    require(Path(sys.prefix).samefile(venv), f"run this with {venv}/bin/python")
    require(
        receipt["commit"] == read(root / "commits.json")["build"] == BUILD,
        f"not a build of {BUILD}",
    )
    found = list(venv.glob("lib/python3.*/site-packages/snel/_core*.so"))
    require(len(found) == 1, f"{len(found)} snel extensions in {venv}")
    digest = hashlib.sha256(found[0].read_bytes()).hexdigest()
    require(digest == receipt["so_sha256"], f"{found[0]} is not the one of BUILD")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    root = args.root
    if args.dry_run:
        out = root / "b5/BAND/CUT/ARM"
        every = ["-auto-threshold", "3", "-threshold", f"<{FLOOR} x noise>"]
        plan.show(command(root, "l", "CUT", out, ["-pol", "Q"], niter=0))
        for gain in GAINS.values():
            flags = [*every, "-no-fast-subminor", "-mgain", gain, "-nmiter", "200"]
            plan.show(command(root, "l", "CUT", out, flags))
        for flags in OFF.values():
            for repeat in ([], ["-repeat-lost-cycles"]):
                plan.show(command(root, "l", "CUT", out, [*every, *flags, *repeat]))
        return
    require(
        root.parent == plan.OUTPUTS
        and re.fullmatch(r"\d{8}-rl678", root.name)
        and root.resolve() == root,
        f"unsafe root {root}",
    )
    check_build(root)
    plan.check_quota(plan.quota_text(), GROWTH)
    run(root)


def run(root):
    new = root / "b5"
    for band in INPUT:
        plan.check_cuts(root / band)
    new.mkdir()  # never over an earlier run
    floors = noise(root, new)
    chosen = references(root, new, floors)
    kept, dropped = eligible(new, chosen)
    enough, counts = testable(kept)
    answer = {
        "kept": counts,
        "dropped": dropped,
        "references": {
            f"{band}/{cut}": {
                "floor": floors[band, cut],
                **{k: v for k, v in ref.items() if k != "five"},
            }
            for (band, cut), ref in kept.items()
        },
        "first_run": first_run(root, new, kept, dropped),
    }
    if enough:
        pairs(root, new, kept, floors)
        answer["pairs"] = score(new, kept)
        answer.update(verdict(answer["pairs"]))
    else:
        answer.update(rule=LABEL, B="not tested", C="not run")
    save(new / "b5.json", answer)
    text = table(answer)
    (new / "b5.txt").write_text(text + "\n")
    print(text)
    print(
        {k: answer.get(k) for k in ("kept", "dropped", "rule", "B", "C", "wall_ratio")}
    )


if __name__ == "__main__":
    main()
