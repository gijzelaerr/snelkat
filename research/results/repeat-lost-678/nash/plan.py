# SPDX-License-Identifier: MIT
"""#678, section 4 with amendments 1-4, steps 1-3. See README.md before running."""

import argparse
import json
import math
import os
import re
import shlex
import shutil
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath

RESULTS = Path(__file__).resolve().parents[2]
OUTPUTS = Path("/home/gijs/rang-data/outputs")
INPUT = {
    "uhf": OUTPUTS / "20261226-r667/K/target-flagged.ms",
    "l": OUTPUTS / "20261224-r3rf/R/target.ms",
}
CONFIG = {
    "uhf": RESULTS / "fast-subminor-depth/receipts/cfg-R.yaml",
    "l": RESULTS / "fast-subminor-r3/receipts/selfcal-R.yaml",
}
PIXEL = {"uhf": 4, "l": 3}
NORMAL = ["-no-fast-subminor", "-auto-mask-nmiter", "2"]
ARMS = {
    "reference": ["-no-fast-subminor", "-mgain", "0.3", "-nmiter", "200"],
    # Only for a cut whose reference has a cycle over its limit (amendment 4).
    "reference-2": ["-no-fast-subminor", "-mgain", "0.15", "-nmiter", "200"],
    "default": ["-no-fast-subminor"],
    "fast": ["-fast-subminor", "-mgain", "0.95"],
    "mask": ["-mgain", "0.9", "-auto-mask", "5", "-no-fast-subminor"],
    "masked-fast": ["-mgain", "0.9", "-auto-mask", "5"],
}
REFERENCES = ["reference", "reference-2"]
OFF = [arm for arm in ARMS if arm not in REFERENCES]
LANES, THREADS = 4, 4  # images at once, threads of each (amendment 4)
RECEIPTS = threading.Lock()
# Disk in GiB. GROWTH is the most that a step adds up to the next check of the quota:
# the build, UHF's leftovers, and L at the start; the copy and products of each band.
QUOTA = 9500
GROWTH = {"start": 300, "uhf": 75, "l": 260}
TIMES = (1, 3, 5)
CHANNELS = (1, 3, 5, 7)
CUTS = [f"t{t}-c{c}" for t in TIMES for c in CHANNELS]


def read(path):
    return json.loads(path.read_text())


def save(path, obj):
    with path.open("x") as stream:
        json.dump(obj, stream, indent=2, allow_nan=False)
        stream.write("\n")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def normal_config(band):
    from snel import core_config

    cfg = core_config.load(CONFIG[band])
    args = cfg["image"]["extra_args"]
    if "-auto-mask-nmiter" in args:
        i = args.index("-auto-mask-nmiter")
        del args[i : i + 2]
    args.extend(NORMAL)
    return cfg


def choose_times(times, scans, intervals, track):
    """The first integration that begins at or after each mark (amendment 4).

    A mark inside a scan cuts into it, one in a gap takes the next scan. The
    two minutes of the second time must lie within one scan.
    """
    import numpy as np

    half = intervals / 2 if track == "edges" else 0
    start, end = times - half, times + half
    lo, hi = float(start.min()), float(end.max())
    choices = {}
    for t in TIMES:
        mark = lo + (hi - lo) * t / 6
        later = start >= mark
        require(later.any(), f"no integration begins after {t}/6 of the track")
        begin = float(start[later].min())
        selected = start == begin
        scan = np.unique(scans[selected])
        require(scan.size == 1, f"{t}/6: one integration in scans {scan.tolist()}")
        if t == 3:
            in_scan = scans == scan[0]
            require(
                end[in_scan].max() >= begin + 120,
                f"{t}/6: scan {scan[0]} ends within two minutes of the mark",
            )
            selected = in_scan & (start >= begin) & (start < begin + 120)
        choices[t] = (
            np.flatnonzero(selected),
            {
                "scan": int(scan[0]),
                "mark_s": mark,
                "start_s": begin,
                "last_time_s": float(times[selected].max()),
                "rows": int(selected.sum()),
                "integrations": int(np.unique(times[selected]).size),
            },
        )
    return choices


def flagged_rows(flags, row_flag, rule):
    """One boolean per row and channel. FLAG_ROW always counts."""
    if rule == "stokes-i":
        bad = flags[:, :, 0] | flags[:, :, -1]
    elif rule == "all":
        bad = flags.all(axis=2)
    else:
        bad = flags.any(axis=2)
    return bad | row_flag[:, None]


def choose_channels(freq, width, bad, total, grid, tie):
    import numpy as np

    require(total > 0 and freq.shape == width.shape == bad.shape, "inconsistent band")
    eligible = np.flatnonzero(2 * bad < total)
    require(eligible.size, "no channel has under 50% of rows flagged")
    if grid == "index":
        x, low, high = np.arange(len(freq)), 0, len(freq)
    else:
        x = freq
        low, high = (freq - abs(width) / 2).min(), (freq + abs(width) / 2).max()
    choices = {}
    for c in CHANNELS:
        target = low + (high - low) * c / 8
        distance = abs(x[eligible] - target)
        nearest = eligible[distance == distance.min()]
        k = int(nearest[0 if tie == "lower" else -1])
        choices[c] = {
            "channel": k,
            "target": float(target),
            "frequency_hz": float(freq[k]),
            "flagged": int(bad[k]),
            "assessed": total,
            "tied": nearest.tolist(),
        }
    return choices


def flag_held_out(ms):
    """The held-out channels of both recorded arms, by the script that they used."""
    from snel import core_ms

    sys.path.insert(0, str(RESULTS / "selfcal-caracal-65"))
    import prep

    with core_ms.open_table(ms / "SPECTRAL_WINDOW") as spw:
        (nchan,) = spw.getcol("NUM_CHAN").tolist()
    mask = prep.held_out(nchan)
    prep.flag_channels(ms, mask)
    return {"channels": nchan, "held_out": int(mask.sum())}


def time_windows(table, track):
    return choose_times(
        table.getcol("TIME"),
        table.getcol("SCAN_NUMBER"),
        table.getcol("INTERVAL"),
        track,
    )


def flag_counts(table, rows, rule):
    """Stream the flag cube. Never allocate the full track of FLAG."""
    import numpy as np

    counts = 0
    for start in range(0, len(rows), 8192):
        block = rows[start : start + 8192]
        flags = table.getcol_rows("FLAG", block)
        require(flags.shape[2] in (2, 4), "expected MeerKAT parallel hands")
        mask = flagged_rows(flags, table.getcol_rows("FLAG_ROW", block), rule)
        counts += mask.sum(axis=0, dtype=np.int64)
    return counts


def write_cut(table, dest, rows, channel):
    """Use split's MAIN layout, with CORRECTED_DATA and no averaging."""
    import numpy as np
    from casacore.tables import table as casa_table
    from snel import core_ms, split
    from snel import core_ms_write as writer

    selected = slice(channel, channel + 1)
    data = table.getcol_rows("CORRECTED_DATA", rows, selected)
    ncorr = data.shape[2]
    ws = "WEIGHT_SPECTRUM" in table.colnames()
    if not ws:
        table.check_fallback("WEIGHT_SPECTRUM")
    desc, dm = split._main_desc(1, ncorr, ws)
    desc.append(
        writer.makearrcoldesc(
            "CORRECTED_DATA", 0j, shape=[1, ncorr], valuetype="complex"
        )
    )
    dm[f"*{len(dm) + 1}"] = {
        "TYPE": "TiledColumnStMan",
        "NAME": "TiledCorrectedData",
        "COLUMNS": ["CORRECTED_DATA"],
        "SPEC": {"DEFAULTTILESHAPE": [ncorr, 1, 8192]},
    }
    cols = (
        *split.INT_COLUMNS,
        "TIME",
        "INTERVAL",
        "EXPOSURE",
        "TIME_CENTROID",
        "UVW",
        "FLAG_ROW",
        "WEIGHT",
        "SIGMA",
    )
    with writer.default_ms(str(dest), desc, dm) as out:
        out.addrows(len(rows))
        for name in cols:
            out.putcol(name, table.getcol_rows(name, rows))
        out.putcol("CORRECTED_DATA", data)
        for name in ["DATA", "FLAG"] + (["WEIGHT_SPECTRUM"] if ws else []):
            out.putcol(name, table.getcol_rows(name, rows, selected))
    extra = split._copy_subtables(table.path, dest)
    if extra:
        with writer.open_table(str(dest), readonly=False) as out:
            for name in extra:
                out.putkeyword(name, f"Table: {dest / name}")
    with casa_table(str(dest / "SPECTRAL_WINDOW"), readonly=False, ack=False) as spw:
        for name in ("CHAN_FREQ", "CHAN_WIDTH", "EFFECTIVE_BW", "RESOLUTION"):
            spw.putcell(name, 0, spw.getcell(name, 0)[selected])
        spw.putcell("NUM_CHAN", 0, 1)
        spw.putcell("REF_FREQUENCY", 0, float(spw.getcell("CHAN_FREQ", 0)[0]))
        spw.putcell("TOTAL_BANDWIDTH", 0, abs(float(spw.getcell("CHAN_WIDTH", 0)[0])))
    with core_ms.open_table(dest) as check:
        require(
            check.nrows == len(rows)
            and check.getcol("CORRECTED_DATA").tobytes() == data.tobytes(),
            f"{dest}: corrected visibility readback failed",
        )
        for name in ("FLAG", "WEIGHT_SPECTRUM" if ws else "WEIGHT"):
            wanted = table.getcol_rows(
                name, rows, selected if name != "WEIGHT" else None
            )
            require(
                np.array_equal(check.getcol(name), wanted, equal_nan=True),
                f"{dest}: {name} differs",
            )
    with core_ms.open_table(dest / "SPECTRAL_WINDOW") as spw:
        require(
            spw.getcol("NUM_CHAN").tolist() == [1]
            and spw.getcol("CHAN_FREQ").shape == (1, 1),
            f"{dest}: invalid spectral window",
        )


def make_cuts(directory, options):
    import numpy as np
    from snel import core_ms

    large = directory / "run.ms"
    require(read(directory / "copy.json") == identity(large), "wrong staged copy")
    with core_ms.open_table(large / "SPECTRAL_WINDOW") as spw:
        require(spw.nrows == 1, "expected a single spectral window")
        freq, width = spw.getcol("CHAN_FREQ")[0], spw.getcol("CHAN_WIDTH")[0]
    cuts = {}
    with core_ms.open_table(large) as table:
        for name in ("FIELD_ID", "DATA_DESC_ID"):
            require(not table.getcol(name).any(), f"expected only {name} 0")
        windows = time_windows(table, options.track)
        (directory / "cuts").mkdir()
        channels = None
        for t, (rows, window) in windows.items():
            if channels is None or options.scope == "cut":
                sample = rows if options.scope == "cut" else np.arange(table.nrows)
                bad = flag_counts(table, sample, options.flag)
                channels = choose_channels(
                    freq, width, bad, len(sample), options.grid, options.tie
                )
            for c, choice in channels.items():
                name = f"t{t}-c{c}"
                dest = directory / "cuts" / f"{name}.ms"
                write_cut(table, dest, rows, choice["channel"])
                cuts[name] = dict(
                    ms=str(dest),
                    time_fraction=f"{t}/6",
                    band_fraction=f"{c}/8",
                    **window,
                    **choice,
                )
    save(
        directory / "cuts.json",
        {
            "cuts": cuts,
            "track": options.track,
            "scope": options.scope,
            "flag": options.flag,
            "grid": options.grid,
            "tie": options.tie,
        },
    )


def identity(path):
    require(path.is_dir() and path.resolve() == path, f"expected real directory {path}")
    stat = path.stat()
    return {"path": str(path), "device": stat.st_dev, "inode": stat.st_ino}


def check_cuts(directory):
    cuts = read(directory / "cuts.json")["cuts"]
    require(set(cuts) == set(CUTS), "need all twelve cuts")
    for name, info in cuts.items():
        path = directory / "cuts" / f"{name}.ms"
        require(
            info["ms"] == str(path)
            and path.resolve() == path
            and (path / "table.dat").is_file()
            and (path / "SPECTRAL_WINDOW/table.dat").is_file(),
            f"missing or redirected cut {path}",
        )


def delete_large(directory):
    large = directory / "run.ms"
    check_cuts(directory)
    require(read(directory / "copy.json") == identity(large), "wrong staged copy")
    shutil.rmtree(large)


def time_stats(path):
    lines = path.read_text().splitlines()

    def value(label):
        (line,) = [s for s in lines if s.strip().startswith(label)]
        return line.rsplit(": ", 1)[1]

    wall = 0.0
    for part in value("Elapsed (wall clock)").split(":"):
        wall = wall * 60 + float(part)
    return {
        "wall_s": wall,
        "cpu_s": float(value("User time")) + float(value("System time")),
        "peak_rss_kib": int(value("Maximum resident set size")),
    }


def metrics(run):
    limit = run["lost_share_limit"]
    require(math.isfinite(limit) and limit > 0, "missing or invalid lost share limit")
    shares = []
    over = 0
    runaway = False
    for cycle in run["cycles"]:
        share = cycle["lost_share"]
        # The JSON writer uses null both for no predicted decrease and infinity.
        if share is None:
            runaway |= cycle["over_lost_share"]
        else:
            require(
                (share > limit) == cycle["over_lost_share"], "inconsistent cycle limit"
            )
            shares.append(share)
        over += cycle["over_lost_share"]
    require(
        over == run["major_cycles_over_lost_share"]
        and len(run["cycles"]) == run["major_cycles"],
        "inconsistent report counts",
    )
    return {
        "stop": run["stop"],
        "cycles": run["major_cycles"],
        "cycles_taken_back": run.get("rejected", {}).get("major_cycles", 0),
        "worst_lost_share": "infinite" if runaway else max(shares, default=None),
        "lost_share_limit": limit,
        "residual_mad_sigma": run["residual_mad_sigma"],
        "major_cycles_over_lost_share": over,
    }


def selfcal_images(directory):
    (field,) = read(directory / "selfcal/selfcal/summary.json")["fields"]
    images = [r["image"] for r in field["rounds"]] + [field["final_image"]]
    require(len(images) == 3, "expected two rounds and a final image")
    result = []
    for image in images:
        cmd = image["argv"]
        require(
            cmd.count("-no-fast-subminor") == cmd.count("-auto-mask-nmiter") == 1
            and cmd[cmd.index("-auto-mask-nmiter") + 1] == "2"
            and "-fast-subminor" not in cmd
            and "-repeat-lost-cycles" not in cmd,
            f"unexpected selfcal route: {cmd}",
        )
        nmiter = int(cmd[cmd.index("-nmiter") + 1]) if "-nmiter" in cmd else 20
        report = cmd[cmd.index("-name") + 1] + "-report.json"
        result.append(
            dict(
                command=cmd,
                report=report,
                nmiter=nmiter,
                wall_s=image["wall_seconds"],
                **metrics(read(Path(report))["run"]),
            )
        )
    return result


def show(cmd):
    print(shlex.join(map(str, cmd)), flush=True)


def timed(root, directory, cmd, band, arm, dry, cut=None):
    timing = directory / "time.txt"
    command = list(map(str, ["/usr/bin/time", "-v", "-o", timing, *cmd]))
    with RECEIPTS:
        show(command)
    if dry:
        return
    row = {
        "band": band,
        "arm": arm,
        "cut": cut,
        "command": command,
        "timing": str(timing),
        "rc": None,
        "report": str(directory / "image-report.json") if cut else None,
    }
    try:
        with (directory / "run.log").open("x") as log:
            row["rc"] = subprocess.run(
                command,
                check=False,
                stdout=log,
                stderr=subprocess.STDOUT,
                env=dict(os.environ, LC_ALL="C"),
            ).returncode
        row.update(time_stats(timing))
        require(row["rc"] == 0, f"{directory}: command failed ({row['rc']})")
        if cut is None:
            images = selfcal_images(directory)
            row.update(
                images=images,
                **{
                    k: v
                    for k, v in images[-1].items()
                    if k not in ("command", "wall_s")
                },
            )
        else:
            report = read(Path(row["report"]))
            row.update(metrics(report["run"]), nmiter=report["settings"]["nmiter"])
            require(
                row["nmiter"] == (200 if arm.startswith("reference") else 20),
                f"{directory}: wrong major-cycle budget",
            )
    except Exception as exc:
        row["error"] = str(exc)
        raise
    finally:
        with RECEIPTS, (root / "runs.jsonl").open("a") as stream:
            print(json.dumps(row, allow_nan=False), file=stream)


def selfcal(root, band, options):
    directory = root / band
    cfg = directory / "selfcal.yaml"
    dry = options.dry_run
    source = f"<{band}-input>" if dry else INPUT[band]
    large = f"<{band}-large>" if dry else directory / "run.ms"
    if not dry:
        from snel import core_ms

        check_quota(quota_text(), GROWTH[band])
        directory.mkdir()
        save(cfg, normal_config(band))  # JSON is valid YAML
    else:
        print(f"# {CONFIG[band].as_posix()} -> {cfg}, all images: {' '.join(NORMAL)}")
    # Dereference even an input symlink. No shared inodes or writable opens on the input.
    for cmd in (
        ["cp", "-RL", "-T", "--", source, large],
        ["chmod", "-R", "u+w", "--", large],
    ):
        show(cmd)
        if not dry:
            subprocess.run(cmd, check=True)
    if not dry:
        with core_ms.open_table(large) as table:
            time_windows(table, options.track)  # fail before selfcal if B is impossible
        save(directory / "held-out.json", flag_held_out(large))
    else:
        print(f"# flag the held-out channels (c mod 8 in 3-6) of {large}")
    timed(
        root,
        directory,
        [
            root / "venv-RL/bin/snel",
            "selfcal",
            "--run-dir",
            directory / "selfcal",
            cfg,
            large,
        ],
        band,
        "selfcal",
        dry,
    )
    if not dry:
        save(directory / "copy.json", identity(large))


def b_images(root, band, arms, cuts, dry):
    """LANES images at once: B is judged on their pixels and reports, not their time."""
    directory = root / band
    if not dry:
        check_cuts(directory)
    pixel = PIXEL[band]
    side = str(7200 // pixel)
    jobs = []
    for name in cuts:
        ms = f"<{band}-{name}>" if dry else directory / "cuts" / f"{name}.ms"
        for arm in arms:
            out = directory / "b" / name / arm
            cmd = [
                root / "venv-RL/bin/gemclean",
                "-name",
                out / "image",
                "-j",
                str(THREADS),
                "-data-column",
                "CORRECTED_DATA",
                "-no-update-model-required",
                "-size",
                side,
                side,
                "-scale",
                f"{pixel}asec",
                "-weight",
                "briggs",
                "0",
                "-auto-threshold",
                "3",
                "-niter",
                "60000",
                *ARMS[arm],
                ms,
            ]
            jobs.append((out, cmd, arm, name))

    def run(job):
        out, cmd, arm, name = job
        if not dry:
            out.mkdir(parents=True)
        timed(root, out, cmd, band, arm, dry, name)

    with ThreadPoolExecutor(1 if dry else LANES) as pool:
        futures = [pool.submit(run, job) for job in jobs]
        try:
            for future in futures:
                future.result()
        except BaseException:
            pool.shutdown(cancel_futures=True)
            raise


def b_ref(root, band, options):
    b_images(root, band, ["reference"], CUTS, options.dry_run)
    if options.dry_run:
        print("# reference-2 only for the cuts whose reference is over its limit")
        cuts = CUTS
    else:
        rows = load_rows(root)
        cuts = [
            cut
            for cut in CUTS
            if rows[band, cut, "reference"]["major_cycles_over_lost_share"]
        ]
    b_images(root, band, ["reference-2"], cuts, options.dry_run)


def b_off(root, band, options):
    """The off arms of the cuts that count, unless B can no longer be tested."""
    if options.dry_run:
        print("# only the cuts that their reference keeps, none if B is not testable")
        b_images(root, band, OFF, CUTS, True)
        return
    rows, references, errors = load_images(root, options)
    require(not errors, f"unreadable references: {errors}")
    kept = {b: [] for b in INPUT}
    for b in INPUT:
        for cut in CUTS:
            ref = reference_row(rows, b, cut)
            if ref and not drop_reasons(ref, references[f"{b}/{cut}"]):
                kept[b].append(cut)
    # UHF comes first: L can still add twelve cuts to it, never the other way round.
    total = sum(map(len, kept.values()))
    if len(kept[band]) < 4 or (band == "l" and total < 12):
        counts = {b: len(cuts) for b, cuts in kept.items()}
        save(root / "stopped.json", {"after_references_of": band, "kept": counts})
        print(f"B is not tested: {counts} cuts kept. No off arm of {band} is run.")
        return
    b_images(root, band, OFF, kept[band], False)


def reference_stats(restored, residual, mad, connectivity):
    """`mad` is gemclean's own residual_mad_sigma, or None for the plain rms."""
    import numpy as np

    require(
        restored.ndim == 2 and restored.shape == residual.shape,
        "expected two matching planes",
    )
    require(
        np.isfinite(residual).all() and np.isfinite(restored).all(),
        "non-finite reference",
    )
    sigma = mad
    if sigma is None:
        sigma = float(np.sqrt(np.mean(np.square(residual, dtype=np.float64))))
    require(math.isfinite(sigma) and sigma > 0, f"no noise estimate: {sigma}")
    islands = find_islands(restored > 10 * sigma, connectivity)
    return {"islands": len(islands), "residual_rms": sigma}


def find_islands(mask, connectivity):
    """The pixels (y, x) of each connected component of a sparse mask."""
    import numpy as np

    pixels = {(int(y), int(x)) for y, x in zip(*np.nonzero(mask))}
    neighbours = [(1, 0), (-1, 0), (0, 1), (0, -1)]
    if connectivity == "8":
        neighbours += [(1, 1), (1, -1), (-1, 1), (-1, -1)]
    islands = []
    while pixels:
        stack, island = [pixels.pop()], []
        while stack:
            y, x = stack.pop()
            island.append((y, x))
            for dy, dx in neighbours:
                point = (y + dy, x + dx)
                if point in pixels:
                    pixels.remove(point)
                    stack.append(point)
        islands.append(island)
    return islands


def reference_row(rows, band, cut):
    """The second reference where the first is over its limit, else the first."""
    first = rows.get((band, cut, "reference"))
    if good(first) and first["major_cycles_over_lost_share"]:
        return rows.get((band, cut, "reference-2"))
    return first


def drop_reasons(ref, stats):
    reasons = []
    if ref.get("major_cycles_over_lost_share"):
        reasons.append("reference over limit")
    if stats["islands"] < 5:
        reasons.append("fewer than five islands")
    return reasons


def good(row):
    return bool(row) and row["rc"] == 0 and "error" not in row


def decide(rows, references, stopped=None):
    """A failed/missing image cannot silently reduce the denominator.

    Images that the rules leave out are listed as skipped, with the reason, and
    never as missing. A stopped run is never "tested".
    """
    kept = dict.fromkeys(INPUT, 0)
    dropped, hits, invalid, skipped = {}, [], [], {}
    by_reference = {
        arm: {"mgain": ARMS[arm][2], "cuts": [], "images_over_limit": []}
        for arm in REFERENCES
    }
    last = stopped["after_references_of"] if stopped else None
    for band in INPUT:
        for cut in CUTS:
            name = f"{band}/{cut}"
            present = any(key[:2] == (band, cut) for key in rows)
            if last == "uhf" and band == "l" and not present:
                skipped[name] = "stopped before this band"
                continue
            ref = reference_row(rows, band, cut)
            if not good(ref) or name not in references:
                invalid.append(f"{name}/reference")
                continue
            reasons = drop_reasons(ref, references[name])
            if reasons:
                dropped[name] = reasons
                skipped[name] = "off arms: cut dropped"
                continue
            kept[band] += 1
            group = by_reference[ref["arm"]]
            group["cuts"].append(name)
            if band == last and not any((band, cut, arm) in rows for arm in OFF):
                skipped[name] = "off arms: stopped after the references"
                continue
            for arm in OFF:
                row = rows.get((band, cut, arm))
                if not good(row):
                    invalid.append(f"{name}/{arm}")
                elif row["major_cycles_over_lost_share"]:
                    hits.append(f"{name}/{arm}")
                    group["images_over_limit"].append(f"{name}/{arm}")
    total = sum(kept.values())
    enough = total >= 12 and min(kept.values()) >= 4 and len(hits) >= 3
    tested = enough and not invalid and not stopped
    return {
        "status": "tested" if tested else "not tested",
        "remaining": total,
        "by_band": kept,
        "dropped": dropped,
        "invalid": invalid,
        "skipped": skipped,
        "off_over_limit": len(hits),
        "images_over_limit": hits,
        "by_reference": by_reference,
        "references": references,
    }


def load_rows(root):
    rows = {}
    for line in (root / "runs.jsonl").read_text().splitlines():
        row = json.loads(line)
        if row["arm"] == "selfcal":
            continue
        band, cut, arm = key = (row["band"], row["cut"], row["arm"])
        require(
            band in INPUT and cut in CUTS and arm in ARMS and key not in rows,
            f"unknown or duplicate image {key}",
        )
        rows[key] = row
    return rows


def load_images(root, options):
    from astropy.io import fits

    rows, references, errors = load_rows(root), {}, {}
    for band, cut in {key[:2] for key in rows}:
        ref = reference_row(rows, band, cut)
        if not good(ref):
            continue
        directory = root / band / "b" / cut / ref["arm"]
        try:
            planes = [
                fits.getdata(directory / f"image-{kind}.fits", memmap=False).squeeze()
                for kind in ("image", "residual")
            ]
            references[f"{band}/{cut}"] = {
                "arm": ref["arm"],
                **reference_stats(
                    *planes,
                    ref["residual_mad_sigma"] if options.rms == "mad" else None,
                    options.connectivity,
                ),
            }
        except (OSError, ValueError) as exc:
            errors[f"{band}/{cut}"] = str(exc)
    return rows, references, errors


def count(root, options):
    rows, references, errors = load_images(root, options)
    marker = root / "stopped.json"
    stopped = read(marker) if marker.exists() else None
    result = decide(rows, references, stopped)
    result.update(rms=options.rms, connectivity=options.connectivity, errors=errors)
    if stopped:
        result["stopped"] = stopped
    save(root / "count.json", result)
    print(json.dumps(result, indent=2))


def quota_text():
    return subprocess.run(
        ["quota", "-s", "-w"], check=True, capture_output=True, text=True
    ).stdout


def quota_used(text):
    """The fullest filesystem in GiB, from quota -s -w (one line per filesystem). Fail closed on unreadable usage."""
    usages = []
    for line in text.splitlines():
        fields = line.split()
        if not fields or not (fields[0].startswith("/") or ":/" in fields[0]):
            continue
        match = re.fullmatch(r"(\d+(?:\.\d+)?)([KMGTPE]?)\*?", fields[1])
        require(match, f"cannot parse quota: {line}")
        value, unit = match.groups()
        usages.append(float(value) * 1024 ** ("KMGTPE".index(unit or "K") - 2))
    require(usages, "quota unavailable")
    return max(usages)


def check_quota(text, growth):
    used = quota_used(text)
    require(
        used + growth <= QUOTA,
        f"quota {used:.0f} G + up to {growth} G is over {QUOTA} G",
    )


def make_room(root, band):
    """Keep the calibrated MS for step 4 only where L's growth still fits beside it."""
    if not (root / "stopped.json").exists():
        used = quota_used(quota_text())
        if used + GROWTH["l"] <= QUOTA:
            check_cuts(root / band)
            print(f"{root / band / 'run.ms'} kept for step 4, quota at {used:.0f} G")
            return
    delete_large(root / band)


def clean_up(root):
    """After the count: the large copies serve only step 4, so only a tested B keeps them."""
    result = read(root / "count.json")
    large = [band for band in INPUT if (root / band / "run.ms").exists()]
    if result["status"] == "tested":
        print(f"kept for step 4: {large}")
    elif result["invalid"] or result["errors"]:
        print(f"evidence is missing, so B is undecided; kept: {large}")
    else:
        for band in large:
            delete_large(root / band)
        print(f"B is not tested; deleted: {large}")


RULES = {
    "track": ("centres", "edges"),
    "flag": ("any", "all", "stokes-i"),
    "scope": ("track", "cut"),
    "grid": ("index", "band"),
    "tie": ("lower", "upper"),
    "rms": ("rms", "mad"),
    "connectivity": ("4", "8"),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root")
    parser.add_argument("--dry-run", action="store_true")
    for rule, choices in RULES.items():
        parser.add_argument("--" + rule, choices=choices)
    actions = parser.add_subparsers(dest="action", required=True)
    for command in (
        "selfcal-uhf",
        "selfcal-l",
        "cuts",
        "delete-large",
        "b-ref",
        "b-off",
        "count",
        "clean-up",
    ):
        sub = actions.add_parser(command)
        sub.add_argument("--dry-run", action="store_true", default=argparse.SUPPRESS)
        if command in ("cuts", "delete-large", "b-ref", "b-off"):
            sub.add_argument("band", type=str.lower, choices=INPUT)
    args = parser.parse_args()
    if args.dry_run:
        root = PurePosixPath(args.root or "<run-root>")
    else:
        root = Path(args.root or "")
        require(
            root.parent == OUTPUTS
            and re.fullmatch(r"\d{8}-rl678", root.name)
            and not root.is_symlink(),
            f"unsafe root {root}",
        )
        root = root.resolve(strict=True)
        venv = root / "venv-RL"
        require(
            Path(sys.prefix).samefile(venv)
            and read(venv / "BUILD")["commit"] == read(root / "commits.json")["build"],
            "expected this run's wheel",
        )
        needed = {
            "cuts": ("track", "flag", "scope", "grid", "tie"),
            "b-off": ("rms", "connectivity"),
            "count": ("rms", "connectivity"),
            "selfcal-uhf": ("track",),
            "selfcal-l": ("track",),
        }
        for key in needed.get(args.action, ()):
            if getattr(args, key) is None:
                parser.error(f"--{key} needs a decision before running, see README.md")
    if args.action.startswith("selfcal-"):
        selfcal(root, args.action.split("-")[1], args)
    elif args.action == "b-off":
        b_off(root, args.band, args)
    elif args.action == "b-ref":
        b_ref(root, args.band, args)
    elif args.dry_run:
        if args.action == "cuts":
            for cut in CUTS:
                print(f"# <{args.band}-large> -> <{args.band}-{cut}>")
        elif args.action == "delete-large":
            print(
                f"# delete <{args.band}-large> after checking all 12 cuts, "
                f"or keep it for step 4 where {GROWTH['l']} G more fit in {QUOTA} G"
            )
        elif args.action == "clean-up":
            print("# delete the large copies left, unless B is tested or undecided")
        else:
            print("# count -> count.json")
    elif args.action == "count":
        count(root, args)
    elif args.action == "clean-up":
        clean_up(root)
    elif args.action == "cuts":
        make_cuts(root / args.band, args)
    else:
        make_room(root, args.band)


if __name__ == "__main__":
    main()
