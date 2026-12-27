#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Issue #394 (research/qa-oracle-394.md, amendment 1): the flux correction on
single Gaussians at random sub-pixel centres, split by `snel qa`'s guard.

    python guard394.py

Per beam (FWHM in pixels), thresholds, source width (beams) and noise: the
number of islands with a flux and without, and the median, 16th and 84th
percentiles and largest of the corrected flux over the truth.
"""

import numpy as np
from snel import mask, qa

S, N, DRAWS = 2 * np.sqrt(2 * np.log(2)), 48, 150
PEAKS = (5.01, 5.5, 6, 8, 12, 30)


def text(r):
    if len(r) < 5:
        return f"{len(r):4d}"
    return f"{len(r):4d} " + " ".join(
        f"{x:7.2f}" for x in np.percentile(r, [50, 16, 84, 100])
    )


def one(rng, kern, fwhm, wide, edge, limit, noise):
    ratio, error = [], []
    yy, xx = np.indices((N, N))
    beam_pix = qa.FWHM_AREA * fwhm**2
    sigma = fwhm * wide / S
    for amp in PEAKS:
        for _ in range(DRAWS):
            y, x = N / 2 + rng.uniform(-0.5, 0.5, 2)
            im = amp * np.exp(-((yy - y) ** 2 + (xx - x) ** 2) / (2 * sigma**2))
            if noise:
                n = np.fft.rfft2(rng.normal(size=(N, N))) * kern
                n = np.fft.irfft2(n, s=(N, N))
                im += n / n.std()
            labels, _ = mask.label(im > edge)
            k = labels[round(y), round(x)]
            if not k or im[labels == k].max() <= limit:
                continue
            isl = im[labels == k]
            peak = isl.max()
            ratio.append(isl.sum() / beam_pix / (1 - edge / peak) / (amp * wide**2))
            error.append(qa.expected_flux_error(peak, edge, 1.0, beam_pix))
    return np.array(ratio), np.array(error) <= qa.MAX_FLUX_ERROR


def main():
    rng = np.random.default_rng(394)
    u, v = np.fft.rfftfreq(N), np.fft.fftfreq(N)[:, None]
    print("beam isl pix wide noise | with a flux | without")
    for fwhm in (2.0, 3.0, 4.0, 6.0):
        kern = np.exp(-2 * np.pi**2 * (fwhm / S) ** 2 * (u**2 + v**2))
        for edge, limit in ((3, 5), (4, 5), (5, 5), (3, 3)):
            for wide in (1.0, 2.0):
                for noise in (0, 1):
                    r, ok = one(rng, kern, fwhm, wide, edge, limit, noise)
                    print(fwhm, edge, limit, wide, noise, end=" | ")
                    print(text(r[ok]), "|", text(r[~ok]))


if __name__ == "__main__":
    main()
