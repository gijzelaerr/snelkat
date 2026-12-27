# SPDX-License-Identifier: MIT
"""Post hoc for #94: why `k_zero_start` changes nothing in the K cut. Wrong solutions (> 1 ns)
per interval of the FFT start, the zero start and the key, for antenna phases within +- LIMIT
degrees (180 is the cut's own setting).

    python diag94.py LIMIT
"""

import sys

import numpy as np
import sim94
from snel import cal_delay

ARMS = {
    "fft": {},
    "zero": {"initial_estimate": False},
    "key": {"zero_start": True},
}


def main(limit, spread=0.5, kept=2, snr=100.0, nchan=256, nint=4, ndump=2):
    rng = np.random.default_rng([1, int(limit)])
    a1, a2, nant = sim94.A1, sim94.A2, sim94.NANT
    freq = 856e6 + 856e6 / nchan * (np.arange(nchan) + 0.5)
    tau = rng.uniform(-spread, spread, (nint, nant, 2))
    phi = np.radians(rng.uniform(-limit, limit, (nint, nant, 2)))
    n = len(a1) * ndump
    tb = np.repeat(np.arange(nint), n)
    p, q = np.tile(a1, nint * ndump), np.tile(a2, nint * ndump)
    ramp = 2e-9 * np.pi * (freq - freq.mean())[None, :, None]
    phase = phi[:, :, None] + ramp * tau[:, :, None]  # (interval, antenna, chan, hand)
    data = sim94.visibilities(phase[tb, p], phase[tb, q], snr, rng)
    flag = np.zeros((len(tb), nchan), bool)
    sparse = np.zeros((nint, nant), bool)
    for t in range(1, nint, 2):
        sparse[t, rng.choice(np.arange(1, nant), 3, replace=False)] = True
        for a in np.flatnonzero(sparse[t]):
            for bl in np.flatnonzero((a1 == a) | (a2 == a)):
                rows = t * n + bl + len(a1) * np.arange(ndump)
                keep = np.ones(ndump * nchan, bool)
                cells = kept if a1[bl] == 0 else 6 * kept
                keep[rng.choice(keep.size, cells, replace=False)] = False
                flag[rows] |= keep.reshape(ndump, nchan)
    model = np.zeros((1, 1, 4), np.complex64)
    model[..., [0, 3]] = 1
    for name, kw in ARMS.items():
        s = cal_delay.solve(
            data, model, np.ones(data.shape, np.float32),
            np.broadcast_to(flag[..., None], data.shape), np.zeros(len(tb), bool), p, q, tb,
            nant=nant, chan_freq=freq, refant=0, kind="delay_and_offset", **kw,
        )  # fmt: skip
        d = np.asarray(s.delays).reshape(nint, nant, 2)
        bad = np.abs((d - d[:, :1]) - (tau - tau[:, :1])) > 1
        sp = np.broadcast_to(sparse[..., None], bad.shape)
        print(
            f"phase +-{limit:g}, {name}: sparse {(bad & sp).sum((1, 2))}, "
            f"other {(bad & ~sp).sum((1, 2))}",
            flush=True,
        )


if __name__ == "__main__":
    main(float(sys.argv[1]))
