# SPDX-License-Identifier: MIT
"""Score research/low-rank-beam-624.md: can a loop's K beam updates be made from at most four maps?

    python score.py ARM_DIR REPLAY_DIR OUT.json [EVERY]

ARM_DIR holds what `trace.patch` writes, REPLAY_DIR a `gemclean -replay-dump`.
"""

import json
import sys
from pathlib import Path

import numpy as np
import scipy.fft as sf
from astropy.io import fits

PAIRS = [(1, 1), (1, 2), (1, 3), (1, 4), (2, 1), (2, 2), (3, 1), (4, 1)]
LEVELS = (0.1, 0.01, 0.001)


def kernel_spectrum(path, n):
    """The half spectrum of an odd square kernel, centred on pixel 0."""
    v = np.fromfile(path)
    k = round(len(v) ** 0.5)
    grid = np.zeros((2 * n, 2 * n))
    grid[:k, :k] = v.reshape(k, k)
    return sf.rfft2(
        np.roll(grid, (-(k // 2), -(k // 2)), (0, 1)), workers=-1
    ).real.copy()


def convolved(beam, spectrum, n):
    return sf.irfft2(beam * spectrum, (2 * n, 2 * n), workers=-1)[:n, :n].ravel()


def patterns(gram):
    """Eigenvectors of a Gram matrix, the largest first."""
    return np.linalg.eigh(gram)[1][:, ::-1]


def main():
    arm, replay, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    every = int(sys.argv[4]) if len(sys.argv) > 4 else 4
    beams = None
    spectra, grams, rows = {}, {}, []
    for path in sorted(arm.glob("loop*"))[::every]:
        v = np.fromfile(path)
        scale, level, cycle, kc, n, checked = (
            v[0],
            v[1],
            int(v[2]),
            int(v[3]),
            int(v[4]),
            v[5],
        )
        a, rest = v[6 : 6 + kc], v[6 + kc :]
        pixels = rest[: len(rest) // (kc + 1)].astype(int)
        c = rest[len(pixels) :].reshape(kc, -1)
        if beams is None:
            beams = [
                sf.rfft2(
                    sf.ifftshift(np.squeeze(fits.getdata(p)).astype(float)), workers=-1
                )
                for p in sorted(replay.glob("*psf*"))
            ]
            assert len(beams) == kc
        if scale not in spectra:
            s = (
                kernel_spectrum(arm / f"kernel{scale:.6f}", n)
                if scale
                else np.ones(beams[0].shape)
            )
            half = np.full(s.shape[1], 2.0)
            half[[0, -1]] = 1.0
            weighted = s * s * half
            spectra[scale] = s
            grams[scale] = np.array(
                [[np.vdot(x, y * weighted).real for y in beams] for x in beams]
            )
        s = spectra[scale]

        # Component images as a sum of modes: c = modes @ images, modes orthonormal.
        modes, _, _ = np.linalg.svd(c, full_matrices=False)
        images = modes.T @ c
        rc = images.shape[0]
        forward = []
        for im in images:
            grid = np.zeros((2 * n, 2 * n))
            grid[pixels // n, pixels % n] = im
            forward.append(sf.rfft2(grid, workers=-1) * s)
        # cross[l][q] = beam l convolved with mode image q.
        cross = np.empty((min(rc, 4), kc, n * n))
        exact = np.empty((kc, n * n))
        for k, beam in enumerate(beams):
            total = np.zeros_like(forward[0])
            for q, f in enumerate(forward):
                total += modes[k, q] * f
                if q < 4:
                    cross[q, k] = convolved(beam, f, n)
            exact[k] = convolved(beam, total, n)
        del forward, total, f
        w = np.linalg.norm(c, axis=1)
        w = np.where(w > 0, w, w.max() * 1e-12)
        e = patterns(grams[scale] * np.outer(w, w))

        def error(approx, exact=exact, a=a, kc=kc, level=level):
            """The largest error, in units of the allowance at 1 x the level."""
            d = exact - approx
            return max(np.abs(a @ d).max(), np.abs(d).max() / kc**0.5) / level

        pair_errors = {}
        for rb, q in PAIRS:
            q = min(q, rc)
            project = (e[:, :rb] @ e[:, :rb].T) * (w[None, :] / w[:, None])
            mix = [project @ cross[j] for j in range(q)]
            pair_errors[f"{rb}x{q}"] = error(
                sum(modes[:, j, None] * mix[j] for j in range(q))
            )
        u = patterns(exact @ exact.T)
        ranks = [error(u[:, :r] @ (u[:, :r].T @ exact)) for r in range(1, kc)]
        row = {
            "loop": int(path.name[4:]),
            "cycle": cycle,
            "scale": scale,
            "level": level,
            "components": len(pixels),
            "component_rank": rc,
            "peak_update": float(np.abs(a @ exact).max() / level),
            "pair_errors": pair_errors,
            "best_pair": min(pair_errors.values()),
            "map_rank_errors": ranks,
        }
        if checked:
            made = np.fromfile(arm / "before") - np.fromfile(arm / "after")
            row["check"] = float(np.abs(made - exact[0]).max() / np.abs(exact[0]).max())
        rows.append(row)
        print(
            row["loop"],
            round(scale),
            len(pixels),
            f"{row['best_pair']:.2e}",
            [f"{r:.1e}" for r in ranks],
            row.get("check"),
            flush=True,
        )

    def shares(chosen):
        r = {"loops": len(chosen)}
        for t in LEVELS:
            r[str(t)] = {
                "pair_le4": float(np.mean([x["best_pair"] <= t for x in chosen])),
                "maps_le4": float(
                    np.mean([x["map_rank_errors"][3] <= t for x in chosen])
                ),
                "maps_le6": float(
                    np.mean([x["map_rank_errors"][5] <= t for x in chosen])
                ),
            }
        return r

    result = {
        "all": shares(rows),
        "by_scale": {
            str(round(s)): shares([r for r in rows if r["scale"] == s])
            for s in sorted(spectra)
        },
        "check": [r["check"] for r in rows if "check" in r],
        "rows": rows,
    }
    out.write_text(json.dumps(result, indent=1))
    print(json.dumps({k: result[k] for k in ("all", "by_scale", "check")}))


if __name__ == "__main__":
    main()
