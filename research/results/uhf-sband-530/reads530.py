# SPDX-License-Identifier: MIT
"""Issue #530: the smaller reads of the two arms' saved UHF tables and source lists.

python reads530.py INPUTS OUT.json [target530 .npz]
"""

import copy
import json
import sys
from pathlib import Path

import numpy as np
import tables530 as T
from snel import cal_apply

SUB = [544 + 68 * k for k in range(8)]


def mad(x):
    return float(1.4826 * np.median(np.abs(x - np.median(x))))


def two(x):
    return [float(np.median(x)), float(np.percentile(x, 95))]


def parallel(b, tabs, fields, t, data=None, direction="corrupt"):
    if data is None:
        data = np.zeros((b.a1.size, T.FREQ.size, 4), np.complex64)
        data[..., 0] = data[..., 3] = 1
    return cal_apply.apply(
        data, np.zeros(data.shape, bool), np.full(b.a1.size, t), b.a1, b.a2, T.FREQ,
        tabs, interp="linear", direction=direction, table_fields=fields, nant=b.nant,
    )  # fmt: skip


def chain(b, which):
    f = b.fields.index
    if which == "fcal":
        return T.FCAL, ("K", "G", "B"), [T.POOLED] * 3
    g = T.GCAL[b.name]
    return g, ("K", "F", "B"), [f(T.FCAL), f(g), f(T.FCAL)]


def coherence(b):
    """The gain calibrator's flux in CASA's data over the truth, if snelkat's tables
    are the truth: the loss where the arms' phases disagree between baselines."""
    field, names, fields = chain(b, "gcal")
    tot, times = 0, b.times(field, 1)
    for _, t in times:
        raw, _ = parallel(b, [b.tab["snel"][n] for n in names], fields, t)
        v, _ = parallel(b, [b.tab["casa"][n] for n in names], fields, t, raw, "correct")
        tot = tot + (v[..., 0] + v[..., 3]).real.mean(0) / 2 / len(times)
    return {
        f"{lo}-{lo + 4}": round(float(tot[(T.FREQ >= lo * 1e6) & (T.FREQ < (lo + 4) * 1e6)].mean()), 4)
        for lo in range(920, 976, 4)
    }  # fmt: skip


def turned(b):
    """Channels at the gap's upper edge where an arm's B is over 90 degrees from its
    own mean 2-8 MHz above: median angle and number of solutions."""
    c0, out = int(np.searchsorted(T.FREQ, 961.9e6)), {}
    for arm in ("snel", "casa"):
        p, f = b.tab[arm]["B"].params, b.tab[arm]["B"].flags
        ref = (p * ~f)[:, c0 + 15 : c0 + 60].sum(1)
        out[arm] = {}
        for k in range(c0 - 3, c0 + 9):
            d = np.degrees(np.abs(np.angle(p[:, k] * ref.conj())))[~f[:, k]]
            if d.size:
                out[arm][f"{T.FREQ[k] / 1e6:.2f}"] = [round(float(np.median(d)), 1), int(d.size)]  # fmt: skip
    return out


def delays(b):
    n = b.nant
    clean = ((T.FREQ > 580e6) & (T.FREQ < 925e6)) | (
        (T.FREQ > 965e6) & (T.FREQ < 1055e6)
    )

    def slopes(t):
        out = np.full((len(t.params), 2), np.nan)
        for r in range(len(t.params)):
            for h in (0, 1):
                ok = clean & ~t.flags[r, :, h]
                if ok.sum() > 500:
                    p = np.unwrap(np.angle(t.params[r, ok, h]))
                    out[r, h] = np.polyfit(T.FREQ[ok], p, 1)[0] / 2 / np.pi * 1e9
        return out

    d = b.tab["snel"]["K"].params[:, 0].real - b.tab["casa"]["K"].params[:, 0].real
    d2 = d.reshape(2, n, 2)
    s = slopes(b.tab["snel"]["B"]).reshape(2, n, 2).mean(0) - slopes(b.tab["casa"]["B"])
    both = (d2.mean(0) + s).ravel()
    return {
        "K_abs_ns": two(np.abs(d)),
        "K_plus_B_slope_abs_ns": two(np.abs(both[np.isfinite(both)])),
        "scan_to_scan_r": float(np.corrcoef(d2[0].ravel(), d2[1].ravel())[0, 1]),
    }


def composites(b):
    n, bs, bc = b.nant, b.tab["snel"]["B"], b.tab["casa"]["B"]
    solved = ~bs.flags.all((0, 2)) & ~bc.flags.all((0, 2))
    p, f = bs.params.reshape(2, n, 4096, 2), bs.flags.reshape(2, n, 4096, 2)
    avg = np.where(f[0], p[1], np.where(f[1], p[0], (p[0] + p[1]) / 2))
    mean = copy.deepcopy(bs)
    mean.main["CPARAM"][:] = np.concatenate([avg, avg])
    mean.main["FLAG"][:] = np.concatenate([f.all(0)] * 2)
    out = {}
    for which in ("fcal", "gcal"):
        field, names, fields = chain(b, which)
        acc = {}
        for scan, t in b.times(field, 3 if which == "fcal" else 1):
            vc, fc = parallel(b, [b.tab["casa"][k] for k in names], fields, t)
            for lab, bb in (("as run", bs), ("mean of B's scans", mean)):
                tabs = [*(b.tab["snel"][k] for k in names[:2]), bb]
                va, fa = parallel(b, tabs, fields, t)
                r = np.abs(va - vc)[..., (0, 3)] / np.abs(vc)[..., (0, 3)]
                r[(fa | fc)[..., (0, 3)]] = np.nan
                for part, ch in (("all", slice(None)), ("with_B", solved)):
                    x = r[:, ch][::3].ravel()
                    acc.setdefault(f"{lab}, {part}", []).append(
                        (scan, x[np.isfinite(x)])
                    )
        out[which] = {k: two(np.concatenate([x for _, x in v])) for k, v in acc.items()}
        out[which]["median per scan, as run, with_B"] = [
            [s, float(np.median(x))] for s, x in acc["as run, with_B"]
        ]
    return out


def gain_power(b):
    """Median over antennas of |snelkat|^2 / |CASA|^2 of G and F per field and time."""
    out = {}
    for n in ("G", "F"):
        s, c = b.tab["snel"][n], b.tab["casa"][n]
        r = np.abs(s.params[:, 0] / c.params[:, 0]) ** 2
        r[s.flags[:, 0] | c.flags[:, 0]] = np.nan
        fid, t = s.column("FIELD_ID"), np.round(s.column("TIME"))
        for k in np.unique(fid):
            out[f"{n} {b.fields[k]}"] = [
                float(np.nanmedian(r[(fid == k) & (t == u)]))
                for u in np.unique(t[fid == k])
            ]
    return out


def lists(root, name):
    r = Path(root) / name / "R"
    d = [
        {(s["x"], s["y"]): s for s in json.loads((r / f).read_text())["compact"]["sources"]}
        for f in ("g3c.json", "row-target.json")
    ]  # fmt: skip
    keys = [k for k in d[1] if k in d[0] and d[1][k]["radius_deg"] <= 1.0]
    pick = lambda x, f: np.array([x[k][f] for k in keys], float)
    snr = pick(d[1], "snr")
    ours, w3, wt = pick(d[1], "rang_jy"), pick(d[0], "wsclean_jy"), pick(d[1], "wsclean_jy")  # fmt: skip
    total = lambda x, m: x[:, m].sum(1)
    every = np.ones(8, bool)
    out = {"n": len(keys), "by_snr": {}, "without_sub_band": {}, "sub_bands": []}
    rows = {
        "3c": total(ours, every) / total(w3, every),
        "target": total(ours, every) / total(wt, every),
        "paired": total(w3, every) / total(wt, every),
    }
    for k, x in rows.items():
        out["by_snr"][k] = {"all": mad(x)}
        for lo, hi in ((10, 15), (15, 25), (25, 50), (50, 100), (100, 1e9)):
            m = (snr >= lo) & (snr < hi)
            out["by_snr"][k][str(lo)] = [int(m.sum()), mad(x[m]), mad(((x - np.median(x)) * snr)[m])]  # fmt: skip
    for j in range(8):
        m = every.copy()
        m[j] = False
        out["without_sub_band"][SUB[j]] = {
            "target": mad(total(ours, m) / total(wt, m)),
            "3c": mad(total(ours, m) / total(w3, m)),
        }
        q, hi = wt[:, j] / w3[:, j], snr >= 100
        out["sub_bands"].append(
            {
                "lo_mhz": SUB[j],
                "ours_minus_wsclean_ujy": 1e6
                * mad(ours[:, j] - w3[:, j] * np.median(ours[:, j] / w3[:, j])),
                "oracle_minus_wsclean_ujy": 1e6
                * mad(wt[:, j] - w3[:, j] * np.median(q)),
                "oracle_over_wsclean_snr100": [
                    float(np.median(q[hi])),
                    mad(q[hi]) / hi.sum() ** 0.5,
                ],
            }
        )
    return out


def predicted(npz):
    from scipy.stats import spearmanr

    z = np.load(npz)
    m = z["rad"] <= 1.0
    out = []
    for j in range(8):
        d = z["wt"][:, j] - z["w3"][:, j] * np.median((z["wt"] / z["w3"])[m, j])
        rec = {"lo_mhz": SUB[j], "read_ujy": 1e6 * mad(d[m])}
        for k, part in enumerate(("rest", "gap")):
            if z["norm"][k, j] <= 0:
                continue
            e = z["err"][k, j] / z["norm"][0, j]
            rec[part] = {
                "mean_oracle_over_snelkat": float(z["own"][k, j] / z["norm"][k, j]),
                "error_ujy": 1e6 * mad(e[m]),
                "rank_correlation": float(spearmanr(e[m], d[m])[0]),
            }
        out.append(rec)
    return out


if __name__ == "__main__":
    root, dest, *npz = sys.argv[1:]
    res = {}
    for name in ("H", "D"):
        b = T.Block(root, name)
        res[name] = {
            "casa_flux_if_snelkat_is_right": coherence(b),
            "B_phase_at_the_gap_edge": turned(b),
            "delays": delays(b),
            "composites": composites(b),
            "gain_power_snelkat_over_casa": gain_power(b),
            "compact": lists(root, name),
        }
    if npz:
        res["H"]["target_predicted"] = predicted(npz[0])
    Path(dest).write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
