# SPDX-License-Identifier: MIT
"""Step L8 (#208, #210): a line cube made by gemclean in channel batches,
with an optional 3-D mask (research/spectral-line-scope.md section 3).

CARACal 1.2.2 images every channel alone (WSClean `-channels-out n`, no
joining). gemclean does the same within one process but holds every
channel at once (#71). Measured on a small MS (2026-12-14, issue #208):
`-channel-range s e -channels-out (e - s)` gives each channel's dirty, psf,
model, residual and image byte-identical to the one-channel run
`-channel-range c c+1`. So `run` images the selected channels in batches
of `batch`, each batch in its own gemclean process (memory follows the
batch, not the cube), and renames the planes to `<name>-NNNN-<kind>.fits`
(NNNN counts from the first selected channel) for `line cube`.

With a mask cube (one plane per selected channel, e.g. SoFiA-2's), each
batch gets its own planes as one FITS cube, passed as `-fits-mask` (#210):
gemclean cleans output channel k inside plane k, byte-identical to the
one-channel run with that plane (tests/test_line_image.py). The MFS images
of a batch are removed (they describe the batch, not the cube).

A channel with no weighted visibilities (every row flagged, or zero
weight) gets empty planes, as WSClean writes them, where gemclean refuses
the whole batch (#208, gate L-1 row L8): when gemclean names such an
output channel, the batch is imaged again around it and that channel's
planes are written with zero pixels, the header of the nearest imaged
channel at its own frequency, no restoring beam and the visibility counts
0. `line cube` stacks them (and blanks them with `blank_empty`).

`-mf-weighting` (off by default) makes one weight grid of all channels of a
gemclean run, where WSClean makes one of all channels it images. With the
channels in more than one run each run would have its own grid, and a
channel's image would depend on `batch` (#709), so `run` takes the option
only when one run holds every channel with weight, and refuses it otherwise,
before any run that could write the MS. Empty channels at either end are left
out of that run; one between others is refused.
"""

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

KINDS = ("dirty", "psf", "model", "residual", "image")
# gemclean options this step sets itself.
OWNED = ("-name", "-channel-range", "-channels-out", "-fits-mask", "-join-channels")
# One weight grid for all channels of a gemclean run, and one per channel (its
# default without -join-channels); the last one given counts.
MF_WEIGHTING = ("-mf-weighting", "-no-mf-weighting")

# The coordinate cards of a mask's axes 3 and 4.
_AXIS_3_4 = re.compile(
    r"(CTYPE|CRVAL|CDELT|CRPIX|CUNIT|CROTA)[34]"
    r"|(PC|CD)(\d_[34]|[34]_\d|00\d00[34]|00[34]00\d)|P[VS][34]_\d+"
)
MF_REFUSAL = (
    "-mf-weighting makes one weight grid of all channels of a gemclean run, and "
    "{count} channels with batch {batch} take several runs: a channel's image "
    "would depend on the batch. Give a batch of {count} or more (it holds them "
    "all in memory), or leave the option out for weights per channel"
)
MF_EMPTY = (
    "-mf-weighting: channel {channel} has no weighted visibilities and lies between "
    "channels that have; gemclean would image them in two runs with a weight "
    "grid each. Leave the option out, or image the channels on one side of it"
)


def mf_weighting(gemclean_args):
    """Whether these options turn on one weight grid for all channels."""
    given = [str(a) for a in gemclean_args if str(a) in MF_WEIGHTING]
    return given[-1:] == [MF_WEIGHTING[0]]


def check_flagged(ms, field, channels):
    """Refuse `-mf-weighting` on `channels` ((start, stop), ascending frequency
    as gemclean counts them) when the flags of `field` already empty a channel
    between others. It reads FLAG only, so that a caller can ask before it
    changes the MS; `run` finds the channels empty for another reason."""
    from . import core_ms

    with core_ms.open_table(Path(ms) / "SPECTRAL_WINDOW") as sw:
        freq = np.asarray(sw.getcol("CHAN_FREQ")[0], float)
    seen = np.zeros(len(freq), bool)
    with core_ms.open_table(ms) as t:
        for lo in range(0, t.nrows, 65536):
            n = min(65536, t.nrows - lo)
            rows = np.asarray(t.getcol("FIELD_ID", lo, n)) == field
            if rows.any():
                seen |= ~np.asarray(t.getcol("FLAG", lo, n))[rows].all(axis=(0, 2))
    seen = seen[np.argsort(freq)][slice(*channels)]
    good = np.flatnonzero(seen)
    if len(good) and not seen[good[0] : good[-1]].all():
        k = good[0] + int(np.argmin(seen[good[0] :]))
        raise LineImageError(MF_EMPTY.format(channel=channels[0] + k))


class LineImageError(Exception):
    """Refused or failed: the message says why."""


class EmptyChannel(LineImageError):
    """gemclean found no weighted visibilities in output channel `k`."""

    def __init__(self, message, k):
        super().__init__(message)
        self.k = k


# gemclean's refusal of a channel without weighted visibilities (the
# single-polarisation and the per-polarisation wording).
_EMPTY = re.compile(r"output channel (\d+)(?:,| has) [^\n]*no weighted visibilities")
# ... and of a run whose channels hold no weight at all (k unknown).
_NO_WEIGHT = "weights must have a positive sum"


def ms_channels(ms):
    """The channel count of the one spectral window of `ms`."""
    from . import core_ms

    with core_ms.open_table(Path(ms) / "SPECTRAL_WINDOW") as sw:
        if sw.nrows != 1:
            raise LineImageError(f"{ms}: one spectral window expected")
        return int(sw.getcol("NUM_CHAN")[0])


def _chan_freq(ms):
    from . import core_ms

    # gemclean sorts CHAN_FREQ ascending before slicing -channel-range.
    with core_ms.open_table(Path(ms) / "SPECTRAL_WINDOW") as sw:
        return np.sort(np.asarray(sw.getcol("CHAN_FREQ")[0], float))


def _write_empty(template, path, df_hz):
    """An empty plane from the imaged plane `template`: zero pixels, CRVAL3
    moved by `df_hz`, no restoring beam, the visibility counts 0."""
    from astropy.io import fits

    with fits.open(template, memmap=False) as hdul:
        h, data = hdul[0].header.copy(), hdul[0].data
    h["CRVAL3"] = float(h["CRVAL3"]) + df_hz
    for key in ("BMAJ", "BMIN", "BPA"):
        h.remove(key, ignore_missing=True)
    for key in ("WSCNVIS", "WSCIMGWG", "WSCVWSUM", "WSCNITER"):
        if key in h:
            h[key] = 0.0
    fits.PrimaryHDU(np.zeros_like(data), h).writeto(path, overwrite=True)


# The group a warning names, counted within the batch and in gemclean's order.
_GROUP = re.compile(r", (?:channel (?:group )?\d+|polarization group \[[\d, ]*\])")


def _affected(report, count, line=""):
    """The planes of a batch of `count` that gemclean's warning `line` is for
    (issue #678), from the batch's report: those whose CLEAN run diverged,
    those that ended on -nmiter after a repeat, or else those that kept a lost
    cycle. Every plane when that is unknown."""

    def meant(run):
        if " Diverged in report cycle " in line:
            return run["stop"] == "Diverged"
        if " ended on -nmiter " in line:
            repeated = run.get("rejected", {}).get("major_cycles", 0)
            return run["stop"] == "MajorCycles" and repeated
        return run["major_cycles_over_lost_share"]

    try:
        r = json.loads(Path(report).read_text(encoding="utf-8"))
        if "runs" in r:  # per polarisation (or joined ones), then per channel
            runs = [(i % count, o) for i, o in enumerate(r["runs"])]
        elif r["run"]:
            runs = [(0, r["run"])]
        else:
            runs = [(c["index"], c["run"]) for c in r["channels"]]
        found = {k for k, o in runs if meant(o)}
    except (OSError, ValueError, KeyError, TypeError):
        found = None
    return sorted(found) if found else list(range(count))


def _gemclean(args, log, plane=0, count=1):
    """gemclean in its own process (its memory is returned at the end).
    `args` starts with -name. The batch makes `count` planes of the cube from
    `plane` on; gemclean's warnings are repeated with the planes they are for."""
    command = [sys.executable, "-m", "snel.gemclean", *map(str, args)]
    done = subprocess.run(
        command,
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if done.returncode != 0:
        tail = "\n".join((done.stderr or done.stdout).splitlines()[-15:])
        message = f"gemclean exited {done.returncode}:\n{tail}"
        empty = _EMPTY.search(tail)
        if empty:
            raise EmptyChannel(message, int(empty.group(1)))
        if _NO_WEIGHT in tail:
            raise EmptyChannel(message, None)
        raise LineImageError(message)
    warnings = [
        line
        for line in done.stderr.splitlines()
        if line.startswith("warning: gemclean ")
    ]
    for line in warnings:
        found = _affected(f"{args[1]}-report.json", count, line)
        planes = ", ".join(str(plane + k) for k in found)
        log(f"{_GROUP.sub('', line)}; output plane {planes}")
    last = done.stdout.strip().splitlines()[-1:] or [""]
    log(last[0])


def _is_descending_frequency(header):
    ctype = str(header.get("CTYPE3", "")).strip().upper()
    cdelt = float(header.get("CDELT3", 0.0) or 0.0)
    # A matrix can turn the axis: PC multiplies CDELT, CD replaces it.
    for key in ("PC3_3", "PC003003"):
        cdelt *= float(header.get(key, 1.0))
    for key in ("CD3_3", "CD003003"):
        cdelt = float(header.get(key, cdelt))
    if ctype.startswith("FREQ"):
        return cdelt < 0.0
    if ctype.startswith(("VRAD", "VELO", "VOPT")):
        return cdelt > 0.0
    return False


def _mask_planes(mask, count):
    from astropy.io import fits

    with fits.open(mask, memmap=False) as hdul:
        header, data = hdul[0].header, np.asarray(hdul[0].data)
    if data.ndim == 4:
        if data.shape[0] != 1:
            raise LineImageError(f"{mask}: one Stokes plane expected")
        data = data[0]
    if data.ndim != 3 or data.shape[0] != count:
        raise LineImageError(
            f"{mask}: {data.shape[0] if data.ndim == 3 else 1} planes, "
            f"{count} channels selected; give one mask plane per channel"
        )
    if count == 1:  # one plane, whatever its axes are called
        return header, data
    if str(header.get("CTYPE3", "")).strip().upper().startswith("STOKES"):
        raise LineImageError(f"{mask}: its third axis is STOKES, not the channels")
    mixed = [
        key
        for a, b in [(3, j) for j in (1, 2, 4)] + [(j, 3) for j in (1, 2, 4)]
        for key in (f"PC{a}_{b}", f"PC{a:03}{b:03}", f"CD{a}_{b}", f"CD{a:03}{b:03}")
    ]
    turned = [key for key in [*mixed, "CROTA3"] if float(header.get(key, 0.0))]
    if turned or str(header.get("CTYPE3", "")).strip().upper().endswith("-TAB"):
        raise LineImageError(
            f"{mask}: the direction of its channel axis is not known "
            f"({turned[0] if turned else header['CTYPE3']}); give planes along a "
            "plain FREQ axis"
        )
    if _is_descending_frequency(header):
        data = data[::-1]
    return header, data


def _write_planes(header, planes, path):
    """Planes (channel, y, x) of the mask cube as gemclean's -fits-mask reads
    them (NAXIS 4: x, y, frequency, one Stokes plane)."""
    from astropy.io import fits

    h = header.copy()
    for key in ("SIMPLE", "BITPIX", "EXTEND", "BSCALE", "BZERO"):
        h.remove(key, ignore_missing=True)
    for key in [k for k in h if k.startswith("NAXIS")]:
        h.remove(key, ignore_missing=True, remove_all=True)
    # The planes are in ascending frequency whatever the cube's own axis was;
    # gemclean goes by their order and finds the axis by its name.
    for key in list(h):
        if _AXIS_3_4.fullmatch(key):
            h.remove(key)
    h["CTYPE3"], h["CTYPE4"] = "FREQ", "STOKES"
    data = np.asarray(planes)[None]
    hdu = fits.PrimaryHDU((data != 0).astype(np.uint8), h)
    hdu.writeto(path, overwrite=True)


def run(
    ms,
    name,
    gemclean_args,
    channels=None,
    batch=16,
    mask=None,
    log=None,
):
    """Image `channels` ((start, stop), default every channel) of `ms` with
    gemclean in batches; returns {"planes", "batches", "files"}.
    `gemclean_args` are the other gemclean options (size, scale, weight,
    niter, ...), passed unchanged to every batch."""
    say = log or (lambda text: None)
    for opt in OWNED:
        if opt in gemclean_args:
            raise LineImageError(f"{opt} is set by line image; leave it out")
    nchan = ms_channels(ms)
    start, stop = channels if channels is not None else (0, nchan)
    if not 0 <= start < stop <= nchan:
        raise LineImageError(f"channels {start}~{stop - 1}: the MS has 0~{nchan - 1}")
    count = stop - start
    if batch < 1:
        raise LineImageError("batch: 1 or more")
    planes = None
    if mask is not None:
        header, planes = _mask_planes(mask, count)
    shared = mf_weighting(gemclean_args)
    if shared and count > batch:
        raise LineImageError(MF_REFUSAL.format(count=count, batch=batch))

    def weighted(tmp, lo, hi):
        """Whether channels lo..hi - 1 hold any weight: a dirty image of all of
        them, which writes nothing to the MS."""
        args = ["-name", tmp / f"w{lo:05d}", "-channel-range", lo, hi, *gemclean_args]
        try:
            _gemclean([*args, "-niter", 0, "-no-update-model-required", ms], say)
        except EmptyChannel:
            return False
        return True

    name = Path(name)
    name.parent.mkdir(parents=True, exist_ok=True)
    files = {}
    nbatch = 0
    empty = []
    with tempfile.TemporaryDirectory(prefix="snel-line-image-", dir=name.parent) as tmp:
        tmp = Path(tmp)
        todo = [(lo, min(lo + batch, stop)) for lo in range(start, stop, batch)]
        while todo:
            lo, hi = todo.pop(0)
            part = tmp / f"b{lo:05d}-{hi:05d}"
            args = ["-name", part, "-channel-range", lo, hi]
            if hi - lo > 1:
                args += ["-channels-out", hi - lo]
            if planes is not None:
                plane = tmp / f"mask-{lo:05d}.fits"
                _write_planes(header, planes[lo - start : hi - start], plane)
                args += ["-fits-mask", plane]
            say(f"line image: channels {lo}~{hi - 1}")
            nbatch += 1
            try:
                _gemclean([*args, *gemclean_args, ms], say, lo - start, hi - lo)
            except EmptyChannel as exc:
                if exc.k is None and hi - lo > 1:
                    # No weight in the batch, channel not named: one by one.
                    todo[:0] = [(c, c + 1) for c in range(lo, hi)]
                    continue
                k = 0 if exc.k is None else exc.k
                if not 0 <= k < hi - lo:
                    raise
                c = lo + k
                say(f"line image: channel {c} has no weighted visibilities: empty")
                empty.append(c)
                if shared and lo < c < hi - 1:
                    # One grid only if a whole side is empty; ask before a run
                    # that could write the MS.
                    sides = [(lo, c), (c + 1, hi)]
                    held = [r for r in sides if weighted(tmp, *r)]
                    if len(held) == 2:
                        raise LineImageError(MF_EMPTY.format(channel=c)) from None
                    empty += [i for r in sides if r not in held for i in range(*r)]
                    todo[:0] = held
                    continue
                todo[:0] = [r for r in ((lo, c), (c + 1, hi)) if r[0] < r[1]]
                continue
            for k in range(hi - lo):
                for kind in KINDS:
                    src = (
                        tmp / f"{part.name}-{k:04d}-{kind}.fits"
                        if hi - lo > 1
                        else tmp / f"{part.name}-{kind}.fits"
                    )
                    if not src.exists():
                        continue
                    dst = Path(f"{name}-{lo - start + k:04d}-{kind}.fits")
                    shutil.move(src, dst)
                    files[(lo + k, kind)] = dst
        if empty:
            imaged = sorted({c for c, _ in files})
            if not imaged:
                raise LineImageError(
                    f"channels {start}~{stop - 1}: no channel has weighted visibilities"
                )
            freq = _chan_freq(ms)
            for c in sorted(empty):
                near = min(imaged, key=lambda i: (abs(i - c), i))
                for kind in KINDS:
                    if (near, kind) not in files:
                        continue
                    dst = Path(f"{name}-{c - start:04d}-{kind}.fits")
                    _write_empty(files[(near, kind)], dst, freq[c] - freq[near])
                    files[(c, kind)] = dst
    ordered = [files[key] for key in sorted(files)]
    return {
        "planes": count,
        "batches": nbatch,
        "empty": [c - start for c in sorted(empty)],
        "files": [str(f) for f in ordered],
    }
