# SPDX-License-Identifier: MIT
"""#670. Read per-channel noise before imcontsub reduces it to one max per pixel."""

import json
import re
import sys
from pathlib import Path


def counts(freq, cube, mask):
    import numpy as np
    from snel import line_imcontsub as fit

    if cube.shape != mask.shape or cube.ndim != 3 or len(freq) != len(cube):
        raise ValueError("expected matching (channel, dec, ra) cubes and spectral axis")
    order, segments = 3, 1000.0
    flip = freq[0] > freq[-1]
    if flip:
        freq, cube, mask = freq[::-1], cube[::-1], mask[::-1]
    if not np.all(np.diff(freq) > 0):
        raise ValueError("non-monotone frequency axis")
    _, interior, half = fit.knot_layout(freq, segments)
    if half:
        raise ValueError("this L-1 read requires zero knot jitter")
    # No jitter on this grid. Pixels with no masked data cannot warn. Solve
    # only the others using the production solver and its exact warning rule.
    masked = np.zeros(len(freq), dtype=np.int64)
    lost = np.zeros_like(masked)
    noisy = np.zeros_like(masked)
    shared = {}
    worst = 0.0
    affected = eligible = 0
    dec, ra = np.nonzero((mask != 0).any(axis=0))
    for lo in range(0, len(dec), 512):
        idx = (slice(None), dec[lo : lo + 512], ra[lo : lo + 512])
        data = cube[idx].T.astype(float)
        finite = np.isfinite(data)
        omitted = mask[idx].T != 0
        used = finite & ~omitted
        knots = np.broadcast_to(freq[interior], (len(data), len(interior)))
        model, sigma = fit._solve(
            freq,
            knots,
            order,
            np.where(used, data, 0.0),
            used.astype(float),
            finite,
            shared,
        )
        under_mask = finite & omitted
        unfit = under_mask & np.isnan(model)
        noise = np.where(under_mask & ~unfit, sigma, 0.0)
        hits = noise > fit.NOISE_LIMIT
        masked += under_mask.sum(axis=0)
        lost += unfit.sum(axis=0)
        noisy += hits.sum(axis=0)
        worst = max(worst, float(noise.max()))
        eligible += int(under_mask.any(axis=1).sum())
        affected += int(hits.any(axis=1).sum())
    channels = []
    for i in range(len(freq)):
        j = len(freq) - 1 - i if flip else i
        channels.append(
            {
                "channel": i,
                "hz": float(freq[j]),
                "masked_finite": int(masked[j]),
                "underdetermined": int(lost[j]),
                "noisy": int(noisy[j]),
            }
        )
    summary = {
        "pixels": cube.shape[1] * cube.shape[2],
        "masked_spectra": eligible,
        "noisy": affected,
        "masked_noise": min(worst, np.finfo(float).max),
    }
    return dict(
        **summary,
        warning=fit.noise_warning(summary),
        channels=channels,
        order=order,
        segments_kms=segments,
        seed=0,
        jitter_half_width=half,
        noise_limit=fit.NOISE_LIMIT,
        valid=bool(eligible),
    )


def main(cube):
    from astropy.io import fits
    from snel import line_imcontsub, line_mask

    mask = cube.with_name("mask.fits")
    record = line_mask.make(cube, mask)
    with fits.open(cube) as source, fits.open(mask) as selection:
        result = counts(
            line_imcontsub._spectral_axis(source[0].header),
            source[0].data,
            selection[0].data,
        )
    result.update(mask=record, host="nash, shared")
    with cube.with_name("result.json").open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
    if not result["valid"]:
        raise SystemExit("no finite masked voxels, inconclusive")


if __name__ == "__main__":
    path = Path(sys.argv[1])
    if (
        not re.fullmatch(
            r"/home/gijs/rang-data/outputs/[0-9]{8}-short/670/cube\.fits", str(path)
        )
        or path.resolve(strict=True) != path
    ):
        raise SystemExit("unsafe cube path")
    main(path)
