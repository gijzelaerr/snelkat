# SPDX-License-Identifier: MIT
"""Issue #530, part B, step 3: every source's flux error in the oracle's target image
of run H, predicted from the two arms' calibration tables and the source list.

    python target530.py INPUTS OUT.npz

The oracle's data are the sky seen through CASA⁻¹·snelkat gains. Per antenna, time and
channel the sky sum and its adjoint are matrix products, so no gridder is needed.
Weights are Briggs 0.5 on the image's own uv cells. The flags of the target's data are
not in the archive: the channels without a B solution are kept apart (`gap`), and
reads530.py reads the result.
"""

import json
import sys
from pathlib import Path

import numpy as np
from snel import cal_apply

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tables530 as T

STEP_CHAN, STEP_TIME = 4, 9
NPIX, CELL = 6144, np.radians(3 / 3600)
C = 299792458.0


def mad(x):
    return float(1.4826 * np.median(np.abs(x - np.median(x))))


def uvw(xyz, t, ra, dec):
    """Antenna (u, v, w) in metres at MJD seconds `t` (apparent sidereal time to
    about a second, which only turns the uv coverage by arc seconds)."""
    d = t / 86400 - 51544.5
    gst = np.radians((280.46061837 + 360.98564736629 * d) % 360)
    h = gst - ra
    s, c, sd, cd = np.sin(h), np.cos(h), np.sin(dec), np.cos(dec)
    m = np.array([[s, c, 0], [-sd * c, sd * s, cd], [cd * c, -cd * s, sd]])
    return (xyz - xyz.mean(0)) @ m.T


def gains(block, tab, t, chans):
    """Parallel-hand gains (hand, antenna, channel) of the target's chain K F B, from
    the applier itself: visibilities on the baselines to a made-up unit antenna."""
    n = block.nant
    f = block.fields.index
    fields = [f(T.FCAL), f(T.GCAL[block.name]), f(T.FCAL)]
    a1, a2 = np.triu_indices(n, 1)
    one = np.zeros((a1.size, T.FREQ.size, 4), np.complex64)
    one[..., 0] = one[..., 3] = 1
    v, fl = cal_apply.apply(
        one, np.zeros(one.shape, bool), np.full(a1.size, t), a1, a2, T.FREQ,
        [tab[k] for k in ("K", "F", "B")], interp="linear", direction="corrupt",
        table_fields=fields, nant=n,
    )  # fmt: skip
    return a1, a2, v[:, chans][..., (0, 3)], fl[:, chans].any(-1)


def main(root, dest, name="H"):
    b = T.Block(root, name)
    r = Path(root) / name / "R"
    lists = [
        {(s["x"], s["y"]): s for s in json.loads((r / f).read_text())["compact"]["sources"]}
        for f in ("g3c.json", "row-target.json")
    ]  # fmt: skip
    keys = [k for k in lists[1] if k in lists[0]]
    pick = lambda d, f: np.array([d[k][f] for k in keys], float)
    w3, wt = pick(lists[0], "wsclean_jy"), pick(lists[1], "wsclean_jy")
    snr, rad = pick(lists[1], "snr"), pick(lists[1], "radius_deg")
    x, y = np.array(keys, float).T
    ll, mm = -(x - NPIX / 2) * CELL, (y - NPIX / 2) * CELL
    nn = np.sqrt(1 - ll**2 - mm**2) - 1
    target = next(s[1] for s in b.scans if s[4] > 200)
    ra, dec = b.dir[b.fields.index(target)]
    times = [t0 + (t1 - t0) * i / (n - 1) for _, f, t0, t1, n in b.scans if f == target
             for i in range(STEP_TIME // 2, n, STEP_TIME)]  # fmt: skip
    chans = np.arange(STEP_CHAN // 2, 4096, STEP_CHAN)
    nu, sub = T.FREQ[chans], chans // 512
    gap = (b.tab["snel"]["B"].flags.all((0, 2)) | b.tab["casa"]["B"].flags.all((0, 2)))[
        chans
    ]
    # 962.0-962.6 MHz has solutions, but CASA's are turned by 180 degrees there
    gap |= (nu > 925e6) & (nu < 962.6e6)
    a1, a2 = np.triu_indices(b.nant, 1)
    pos = [uvw(b.xyz, t, ra, dec) for t in times]
    # Briggs 0.5 per sub-band
    du = 1 / (NPIX * CELL)
    dens = np.zeros((8, NPIX, NPIX // 2 + 1), np.float32)

    def cell(p, k):
        uv = (p[a1] - p[a2])[:, :2] * nu[k] / C / du
        uv = np.where(uv[:, :1] < 0, -uv, uv)
        i = np.rint(uv).astype(int)
        return i[:, 1] % NPIX, np.minimum(i[:, 0], NPIX // 2)

    for p in pos:
        for k in range(nu.size):
            np.add.at(dens[sub[k]], cell(p, k), 1)
    f2 = [
        (5 * 10**-0.5) ** 2 / (float((d.astype(float) ** 2).sum()) / d.sum())
        for d in dens
    ]
    err = np.zeros((2, 8, len(keys)))  # [rest, gap]
    own = np.zeros((2, 8))
    norm = np.zeros((2, 8))
    keep = []
    for pas in (0, 1):  # first the mean ratio of each part, then the errors
        for it, (t, p) in enumerate(zip(times, pos, strict=True)):
            if pas == 0:
                _, _, vs, fs = gains(b, b.tab["snel"], t, chans)
                _, _, vc, fc = gains(b, b.tab["casa"], t, chans)
                with np.errstate(all="ignore"):
                    q = (vs / vc).mean(-1)
                q = np.where(fs | fc | ~np.isfinite(q), np.nan, q).astype(np.complex64)
                keep.append(q)
            q = keep[it]
            for k in range(nu.size):
                g, s = int(gap[k]), sub[k]
                w = 1 / (1 + dens[s][cell(p, k)] * f2[s])
                z = q[:, k]
                ok = np.isfinite(z)
                w, z = w * ok, np.where(ok, z, 0)
                if pas == 0:
                    own[g, s] += (w * z.real).sum()
                    norm[g, s] += w.sum()
                    continue
                if not ok.any():
                    continue
                ph = np.exp(
                    -2j * np.pi * nu[k] / C
                    * (np.outer(p[:, 0], ll) + np.outer(p[:, 1], mm) + np.outer(p[:, 2], nn))
                ).astype(np.complex64)  # fmt: skip
                vis = (ph * w3[:, s].astype(np.float32)) @ ph.conj().T
                m = np.zeros((b.nant, b.nant), np.complex64)
                m[a1, a2] = w * (z - own[g, s] / norm[g, s]) * vis[a1, a2]
                # Re sum over baselines of m_pq conj(ph_p) ph_q at each source
                err[g, s] += (ph.conj() * (m @ ph)).sum(0).real
        if pas == 0:
            print("mean oracle/snelkat, rest", np.round(own[0] / norm[0], 4))
            print(
                "mean oracle/snelkat, gap ",
                np.round(own[1] / np.maximum(norm[1], 1e-9), 4),
            )
    np.savez(Path(dest).with_suffix(".npz"), err=err, own=own, norm=norm, w3=w3, wt=wt,
             snr=snr, rad=rad)  # fmt: skip


if __name__ == "__main__":
    main(*sys.argv[1:3])
