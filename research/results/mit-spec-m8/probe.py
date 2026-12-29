"""M8 behavioural observations. Run from the export root with -I -B -W ignore."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic

ROOT = Path(__file__).resolve().parents[3]
EXE = Path(sys.executable).with_name("gemclean.exe")
BASE = "-size 64 64 -scale 4asec -weight natural -bitpix 64 -no-update-model-required -no-restore -j 4"
J = "-channels-out 2 -join-channels"
A = "-abs-auto-mask 0.6 -save-masks"
MS = "-multiscale -multiscale-scales 0,4"
N = 64
C = (32, 32)
B = (19, 43)


def call(args):
    r = subprocess.run([EXE, *args], capture_output=True, encoding="utf8", errors="replace")
    log = r.stdout + r.stderr
    if "Traceback" in log or 'File "' in log or ".py: " in log or "panicked at" in log:
        raise RuntimeError("diagnostic suppressed")
    return r.returncode, log.strip()


def image(p, kind):
    return fits.getdata(str(p) + "-" + kind + ".fits").squeeze()


def run(label, options, source=None, *, verbose=False, prefix=None):
    p = work / (prefix or label)
    args = [*BASE.split(), "-name", str(p), *options.split(), str(source or ms)]
    status, log = call(args)
    if status:
        reason = next((l for l in log.splitlines() if l.startswith("gemclean:")), log.splitlines()[-1])
        print(label, status, reason.replace(str(work), ".")[:280])
        return None
    path = Path(str(p) + ("-replay.json" if "-replay" in args else "-report.json"))
    if not path.exists():
        print(label, log[:1450], [f.name for f in work.glob(label + "-*")])
        return None
    report = json.loads(path.read_text(encoding="utf8"))
    if verbose:
        print(label, log[:2300], sorted(report))
        print([x.name for x in work.glob(p.name + "-*")])
    if label == "wnoseed":
        print([v for v in log.splitlines() if "mask" in v and "warn" in v.lower()])
    return report


def main():
    global g8
    spec = importlib.util.spec_from_file_location("g8", ROOT / "tests/test_g8_gemclean.py")
    g8 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(g8)
    print("fixture", g8.SEED)
    cases()


def num(x):
    return "-" if x is None else f"{x:.7g}"


def show(label, args, *, full=False):
    r = run(label, args)
    if not r:
        return
    path = work / (label + "-mask.json")
    m = json.loads(path.read_text()) if path.exists() else {}
    mask = work / (label + "-masks.fits")
    counts = fits.getdata(mask).sum(axis=(1, 2)).tolist() if mask.exists() else []
    if "runs" in r:
        runs = r["runs"]
    elif r.get("run"):
        runs = [r["run"]]
    else:
        runs = [c["run"] for c in r["channels"]]
    print(label, "mask", *(m.get(k) for k in ("fits_mask_pixels", "fits_outside_picks", "picks")), counts)
    for j, o in enumerate(runs):
        if not o:
            print("no run")
            continue
        print(o["stop"], o["components"], num(o["model_flux"]), num(o["residual_peak_abs"]),
              " ".join(f"{c['components']}{c['stop'][0]}@{num(c['threshold'])}" for c in o["cycles"]))
        if m.get("auto"):
            a = m["auto"][j]
            print("finish/masked/out", a["finishing_iteration"], a["masked_picks"], a["outside_picks"],
                  " ".join(f"{int(c['phase2'])}:{num(c['threshold'])}/{num(c['achieved'])}"
                           f"/{num(c['continued_gain'])}/{num(c['continued_threshold'])}"
                           for c in a["cycles"]))
    if full:
        print(m, r.get("multiscale"))
    return r


def phases():
    for label, opt in {
        "default": "", "lo": "-mgain 0.1", "mid": "-mgain 0.5", "hi": "-mgain 0.8",
        "one": "-mgain 1", "to": "-minor-to-threshold", "stale": "-stale-rule 1",
        "single": "-major-iteration-mode single", "sm": "-major-iteration-mode single -mgain 0.3",
        "nm0": "-auto-mask-nmiter 0", "nm1": "-auto-mask-nmiter 1",
        "nm3": "-auto-mask-nmiter 3", "end": "-nmiter 1", "zero": "-niter 0",
        "budget": "-niter 2", "b5": "-niter 5", "gain": "-gain 0.5",
        "both": "-auto-threshold 2 -threshold 0.2 -auto-mask 3",
        "higher": "-threshold 0.8", "noclean": "-threshold 2",
        "above": "-abs-auto-mask 2", "none": "-abs-auto-mask 0",
        "fraction": "-abs-auto-mask 0.85", "tiny": "-abs-auto-mask 0.05",
        "equal": "-abs-auto-mask 0.59048", "m0": MS, "m1": MS + " -mgain 0.8",
        "m2": MS + " -major-iteration-mode single", "m3": MS + " -niter 2",
        "unjoined": "-channels-out 1", "approx": "-radler-residual",
    }.items():
        join = "" if label == "unjoined" else J
        mg = "" if label in ("default", "single", "stale", "to") else "-mgain 0.3"
        show(label, f"{join} {A} -niter 40 -nmiter 6 {mg} {opt}", full=label == "m0")


def limits():
    for label, opt in {
        "s": "-major-iteration-mode single", "sabs": "-major-iteration-mode single -abs-auto-mask 0.6",
        "sc": "-major-iteration-mode single -mgain 0.3",
        "s0": "-major-iteration-mode single -auto-mask-nmiter 0",
        "s1": "-major-iteration-mode single -auto-mask-nmiter 1",
        "n1": "-nmiter 1", "n2": "-nmiter 2", "n3": "-nmiter 3",
        "f0": "-auto-mask-nmiter 0", "f1": "-auto-mask-nmiter 1",
        "g": "-gain 0.25", "g5": "-gain 0.5", "g7": "-gain 0.7", "g2": "-gain 0.02",
        "A0": "-auto-mask 0", "N": "-auto-mask -2", "AN": "-abs-auto-mask -1",
        "simg": "-mgain 0.8 -auto-mask 3", "T": "-threshold 0.04",
        "Y": "-auto-threshold 2", "Y2": "-auto-threshold 2 -auto-mask 3",
        "Z": "-auto-mask 1 -auto-threshold 5", "ze": "-nmiter 0",
        "g35": "-mgain 0.35", "g4": "-mgain 0.4", "g41": "-mgain 0.41",
        "un": "-mgain 0.1 -auto-mask 2 -nmiter 2",
        "ug": "-mgain 0.1 -auto-mask 2 -nmiter 3", "ms": "-mgain 0.1 -auto-mask 2 -nmiter 3 " + MS,
    }.items():
        show(label, f"{J} -auto-mask 22 -save-masks -niter 80 -nmiter 6 -mgain 0.5 {opt}",
             full=label in ("s", "sabs", "Y", "un"))


def edges():
    for label, opt in {
        "singleF": "-major-iteration-mode single -threshold 0.2",
        "singleS": "-major-iteration-mode single -auto-threshold 5",
        "singleB": "-major-iteration-mode single -auto-threshold 5 -threshold 0.1",
        "skip": "-mgain 0.36 -auto-threshold 5 -threshold 0.2",
        "ss": "-major-iteration-mode single -mgain 0.9 -auto-threshold 1",
        "noA": "-mgain 0.3 -auto-mask-nmiter 0", "noB": "-mgain 0.3 -auto-mask-nmiter 0 -nmiter 1",
        "step5": "-gain 0.5 -mgain 0.9 -threshold 0.01",
        "step7": "-gain 0.7 -mgain 0.9 -threshold 0.01",
        "step8": "-gain 0.8 -mgain 0.9 -threshold 0.01",
        "step9": "-gain 0.9 -mgain 0.95 -threshold 0.01",
        "small": "-gain 0.05 -mgain 0.5 -threshold 0.01",
        "tight": "-threshold 0.55", "tight1": "-threshold 0.59",
        "last": "-niter 5", "last6": "-niter 6", "last7": "-niter 7",
        "last8": "-niter 8", "last9": "-niter 9", "last11": "-niter 11",
        "last15": "-niter 15", "sbudget": "-niter 2 -major-iteration-mode single",
        "g0": "-mgain 0", "g101": "-mgain 1.1", "a0": "-gain 0",
        "mjy": "-abs-auto-mask 600mJy", "ej": "-auto-mask 5 -auto-threshold 5",
    }.items():
        show(label, f"{J} {A} -niter 50 -nmiter 5 -mgain 0.5 {opt}", full=label == "singleB")


def polar():
    with core_ms_write.open_table(ms, readonly=False) as t:
        data = t.getcol("DATA")
        data[:, :4] = [4, -1+2j, -1-2j, 2]
        data[:, 4:] = [2, 3-1j, 3+1j, 6]
        t.putcol("DATA", data)
    for label, opt in {
        "IQUV": "", "QU": "", "UV": "", "IV": "", "IQ": "", "IQU": "", "QUV": "",
        "XX,YY": "", "vI": "", "I": "", "Q,U": J, "iquv": J, "quv": J,
        "xx,yy": J, "iq": J + " -fit-spectral-pol 1", "uV": J + " -auto-mask 3",
        "iV": MS, "iqU": "-channels-out 2", "uq": "independent " + J,
        "Qi": "independent", "ii": "", "YY,XX": "-save-masks -auto-mask 5",
        "uQ": J + " -no-reorder", "I,XX": "",
    }.items():
        name = "pol" + str(list_id(label))
        join = "" if "independent" in opt else "-join-polarizations"
        r = run(name, f"-niter 1 -gain 0.1 -mgain 0.8 -pol {label} {join} {opt.replace('independent','')}")
        if not r:
            print(label, opt)
            continue
        print(label, opt, r.get("polarizations"), r.get("polarization_normalisation"),
              "runs", len(r.get("runs", [])), "ref", r.get("reference_frequency_hz"))
        for o in r.get("runs", []):
            print("peak/sigmaR/flux/Q", *(num(v) for v in (o["cycles"][0]["peak_start"],
                  o["residual_mad_sigma"], o["model_flux"], o["q0"])))
        for entry in r.get("entries", []):
            k, pol = entry["channel"], entry["polarization"]
            base = (f"{k:04d}-" if r["channels_out"] > 1 else "") + pol + "-"
            print(k, pol, num(entry["weight_sum"]), int(entry["beam_of_first_polarization"]),
                  *(num(image(work / name, base + kind)[C]) for kind in ("dirty", "model")))
        if label in ("iquv", "uV"):
            print(sorted(f.name for f in work.glob(name + "-*")))
            if label == "uV":
                print((work / (name + "-mask.json")).read_text())


def list_id(label):
    return "-".join(str(ord(c)) for c in label)


def replay():
    dump = work / "dump"
    run("template", f"{J} -replay-dump {dump} -niter 1 -mgain 0.5")
    run("noSave", f"{J} -replay -niter 12 -mgain 0.3 {A}", dump)
    header = fits.getheader(dump / "replay-0000-dirty.fits")
    print(dict(header))
    for label, a, b, opt in [
        ("raw", [8, -4], [2, 2], ""), ("avg", [8, -4], [1, 1], ""),
        ("signed", [9, -3], [-1, 0], ""), ("cancel", [9, -3], [0, 0], ""),
        ("tie", [1, 1], [-1, -1], ""), ("eq", [1, 1], [0, 0], "-threshold 1"),
        ("neg", [-2, -2], [0, 0], "-threshold 1.9"),
        ("eq2", [1, 1], [0, 0], "-niter 5 -threshold 0.5"),
        ("flat", [8, -4], [0, 0], "-fit-spectral-pol 1"),
        ("line", [8, -4], [0, 0], "-fit-spectral-pol 2"),
        ("over", [8, -4], [0, 0], "-fit-spectral-pol 3"),
        ("poly", [8, -4, 2], [0, 0, 0], "-fit-spectral-pol 2"),
        ("psf", [8, -4], [0, 0], ""), ("zeroW", [8, -4], [0, 0], ""),
        ("psffit", [8, -4], [0, 0], "-fit-spectral-pol 1"),
        ("psfms", [8, -4], [0, 0], MS),
        ("psfmsfit", [8, -4], [0, 0], MS + " -fit-spectral-pol 1"),
        ("slope", [8, -4, 1], [0, 0, 0], "-fit-spectral-pol 2"),
        ("unsigned", [1, 1], [0, 0], "-gain 1 -niter 4 -nmiter 3"),
        ("onepick", [1, 1], [0.25, 0.25], "-gain 1 -niter 4 -nmiter 3 -abs-auto-mask 0.7 -threshold 0.05"),
        ("strict", [1, 1], [0, 0], "-mgain 0.5 -niter 4 -nmiter 1"),
        ("mseq", [1, 1], [0, 0], "-threshold 1 " + MS),
        ("guard", [1, 1], [0.45, 0.45], "-niter 8 -threshold 0.5 -fast-subminor -nmiter 1"),
        ("outside", [1, 1], [0.45, 0.45], "-niter 8 -abs-auto-mask 0.5 -threshold 0.1 -fast-subminor"),
        ("inside", [1, 1], [0.45, 0.45], "-niter 8 -abs-auto-mask 0.5 -threshold 0.1"),
        ("dual", [1, 1], [0.45, 0.45], "-niter 12 -abs-auto-mask 0.6 -threshold 0.1 -mgain 0.8"),
        ("sing", [1, 1], [0.45, 0.45], "-niter 12 -abs-auto-mask 0.6 -threshold 0.1 -mgain 0.8 -major-iteration-mode single"),
        ("badW", [8, -4], [0, 0], ""), ("both0", [8, -4], [0, 0], ""),
        ("badP", [8, -4], [0, 0], ""), ("rank", [8, -4], [0, 0], "-fit-spectral-pol 2"),
        ("deep", [1, 1], [0.45, 0.45], "-niter 12 -gain 0.1 -abs-auto-mask 0.6"),
        ("fast", [1, 1], [0.45, 0.45], "-niter 8 -fast-subminor -threshold 0.5"),
        ("slow", [1, 1], [0.45, 0.45], "-niter 8 -threshold 0.5"),
        ("fastEq", [1, 1], [0.5, 0.5], "-niter 8 -fast-subminor -threshold 0.5"),
        ("patch", [1, 1], [0.45, 0.45], "-niter 8 -patch 1 -threshold 0.5"),
        ("bound", [1, 1], [0.45, 0.45], "-niter 8 -threshold 0.5 -mgain 0.5"),
        ("multi", [8, -4], [0, 0], MS), ("noflip", [-1, -1], [0.5, 0.5], MS + " -no-negative"),
    ]:
        target = work / ("replay" + label)
        target.mkdir()
        for k in range(len(a)):
            d = np.zeros((N, N))
            d[C], d[B] = a[k], b[k]
            h = np.zeros((2*N, 2*N))
            h[N, N] = [2, 4][k] if label.startswith("psf") else 1
            if label == "badP" and k == 1:
                h[N, N] = 0
            if label in ("fast", "slow", "fastEq", "patch", "bound", "guard", "inside", "outside"):
                h[N+B[0]-C[0], N+B[1]-C[1]] = -0.5
                h[N-B[0]+C[0], N-B[1]+C[1]] = -0.5
            header["RPWEIGHT"] = {"zeroW": [1, 0], "badW": [1, -1], "both0": [0, 0]}.get(label, [1, 3, 2])[k]
            header["RPCENTRL"] = 1e9 if label == "rank" else [1e9, 1.2e9, 1.6e9][k]
            header["RPBEAMPX"] = 2.0
            header["RPPATCH"] = 1 if label == "patch" else 64
            for kind, ar in [("dirty", d), ("psf2n", h)]:
                fits.writeto(target / f"replay-{k:04d}-{kind}.fits", ar[None,None], header)
        r = run(label, f"-channels-out {len(a)} -join-channels -replay -niter 1 -mgain 1 -gain 0.5 {opt}", target)
        if r:
            print(label, r["components"], r["cycles"], r["stop"], end=" ")
            for k in range(len(a)):
                m, z = [image(work / label, f"{k:04d}-" + kind) for kind in ("model", "residual")]
                print("M/R", *(num(v) for v in (m[C], m[B], m[B[::-1]], z[C], z[B], z[B[::-1]])), end=" ")
            print()


def masks():
    def make(name, points, shape=(N, N), dtype=np.float32):
        ar = np.zeros(shape, dtype=dtype)
        for p, val in points:
            ar[p] = val
        f = work / (name + ".fits")
        fits.writeto(f, ar)
        return f

    files = {
        "empty": make("empty", []), "neg": make("neg", [(C, -1)]),
        "byte": make("byte", [(C, 2)], dtype=np.uint8), "nan": make("nan", [(C, np.nan)]),
        "inf": make("inf", [(C, np.inf)]), "tiny": make("tiny", [(C, 1e-25)]),
        "off": make("off", [(B, 1)], dtype=np.float64), "edge": make("edge", [((0, 0), 1)]),
        "cube": make("cube", [], (2, N, N)), "short": make("short", [], (32, 32)),
        "one": make("one", [((0, 0, 32, 32), 1)], (1, 1, N, N)),
        "int": make("int", [(C, 1)], dtype=np.int16),
    }
    for name, path in files.items():
        r = show("fit" + name, f"{J} -niter 1 -mgain 0.8 -fits-mask {path}")
        if r and r.get("run"):
            z = image(work / ("fit" + name), "MFS-model")
            print("yx", np.argwhere(z).tolist(), "peak0", [c["peak_start"] for c in r["run"]["cycles"]][:1])
    for label, mask, opt in [
        ("ea", "empty", ""), ("na", "neg", ""), ("oa", "off", ""),
        ("or", "off", "-fits-mask-after-auto"), ("or1", "off", "-fits-mask-after-auto -niter 1"),
        ("or2", "off", "-fits-mask-after-auto -abs-auto-mask 2 -threshold 0.001"),
        ("or3", "off", "-fits-mask-after-auto -mgain 0.1 -nmiter 2"),
        ("os", "off", "-fits-mask-after-auto -major-iteration-mode single -auto-threshold 1"),
        ("msor", "off", MS + " -fits-mask-after-auto"),
        ("msor2", "off", MS + " -fits-mask-after-auto -fits-mask-scales"),
        ("mslim", "neg", MS + " -fits-mask-scales"), ("mscen", "neg", MS),
        ("offneg", "off", MS + " -abs-auto-mask 0 -niter 2"),
    ]:
        r = show(label, f"{J} {A} -niter 20 -mgain 0.5 -fits-mask {files[mask]} {opt}", full=label=="or")
        if r:
            z = fits.getdata(work / (label + "-masks.fits"))
            print("yx", np.argwhere(z).tolist()[:8], "flux at B", num(image(work / label, "MFS-model")[B]))
    print(dict(fits.getheader(work / "na-masks.fits")))
    for label, opt in {
        "after1": "-fits-mask-after-auto", "after2": f"-fits-mask-after-auto -fits-mask {files['neg']}",
        "after3": "-fits-mask-after-auto -auto-mask 3", "save": "-save-masks",
        "bounds": "-fits-mask-scales", "fastM": "-fast-subminor " + MS,
        "rc": "-radler-residual", "rcM": "-radler-residual -auto-mask 3 " + MS,
        "rcS": "-radler-residual -auto-mask 3 -major-iteration-mode single",
        "num": "-auto-mask-nmiter 3", "mode": "-major-iteration-mode single",
        "fast": "-fast-subminor -stale-rule 1", "a0": "-gain 0",
        "empty": "-auto-mask 4 -auto-mask-nmiter -1", "bad": "-major-iteration-mode X",
    }.items():
        show("v" + label, f"{J} -niter 1 -mgain 0.5 {opt}")


def stats():
    for label, opt in {
        "mad": J, "mad1": "", "mad3": "-channels-out 3 -join-channels",
        "mad4": "-double " + J, "mad5": J + " -pol iquv -join-polarizations",
    }.items():
        r = show(label, f"{opt} -mgain 0.5 -auto-mask 22 -auto-threshold 5 -niter 8")
        if not r:
            continue
        p = work / label
        z = image(p, ("MFS-" if opt else "") + ("I-" if "-pol" in opt else "") + "dirty")
        a = json.loads((work / (label + "-mask.json")).read_text())["auto"][0]["cycles"][0]
        s = a["sigma"]
        print("sigma", s, "ratio", s / np.median(abs(z - np.median(z))))
        for x in [z, z.astype(np.float32)]:
            mad = np.median(abs(x - np.median(x)))
            print(x.dtype, "mad", float(mad), "1.4826", float(np.float32(float(mad)*1.4826)),
                  "gauss", float(np.float32(float(mad)*1.482602218505602)),
                  "f32", float(np.float32(mad)*np.float32(1.4826)),
                  float(np.float32(mad)*np.float32(1.482602218505602)))
        if r.get("channels") and opt:
            print([(v.get("input_channels"), v.get("weight_sum")) for v in r["channels"]])
    for label, opt in {
        "no": "", "threshold": "-threshold 0.6", "auto": "-auto-threshold 22",
        "exact": "-threshold 0.9999822369877334", "audit": "-audit",
        "stop": "-stop-tolerance 0", "fit": "-fit-spectral-pol 0",
        "stale": "-stale-rule 1", "misfit": "-mgain-misfit 0.5",
        "lost": "-repeat-lost-cycles", "down": "-gain 1.5",
        "zero": "-gain 0", "negG": "-mgain -0.1",
        "fix": "-mgain 0.9 -auto-mask 22 -threshold 0.05 -resync-every 1",
    }.items():
        r = show("stat" + label, f"{J} -mgain 0.5 -niter 18 -nmiter 2 {opt}")
        if r:
            o = r["run"]
            print("counts",o["resyncs"],"q", o["q0"], o["q_final"], o.get("target_threshold"))
            if label in ("fix","no"):
                print([{k:v for k,v in c.items() if k != "seconds"} for c in o["cycles"]])
    for label, opt in {
        "nja": "-channels-out 2 -auto-mask 5", "njs": "-channels-out 2 -auto-mask 5 -save-masks",
        "nj": "-join-channels", "fit": "-fit-spectral-pol 1",
        "npol": "-pol iq -auto-mask 5 -channels-out 2",
        "local": "-local-rms", "stale": "-auto-mask 5 -stale-rule 1",
        "cert": J+" -stop-rule certified", "nofit": J + " -fit-spectral-log-pol 2",
        "linear": J + " -fit-spectral-pol 3", "nonlin": J + " -squared-channel-joining",
        "mask": MS + " -fits-mask-scales", "ps": "-pol Q " + A,
        "jon": J + " -mgain-misfit 0.3", "bad": J + " -stop-tolerance 0.01",
    }.items():
        show("val" + label, f"-mgain 0.5 -niter 1 {opt}")


def warm():
    for label, extra in [("seed", ""), ("seedM", MS)]:
        run(label, f"{J} {A} -niter 1 -mgain 0.8 {extra}")
        print(label, dict(fits.getheader(work / (label + "-masks.fits"))))
    run("bare", f"{J} -niter 1 -mgain 0.8")
    off = work / "other.fits"
    z = np.zeros((N, N))
    z[B] = 1
    fits.writeto(off, z)
    for label, start, opt in [
        ("continued", "seed", ""), ("noseed", "bare", ""), ("disabled", "seed", "-niter 0"),
        ("conflict", "seed", f"-fits-mask {off}"), ("grow", "seed", f"-fits-mask {off} -abs-auto-mask 0"),
        ("withor", "seed", f"-fits-mask {off} -fits-mask-after-auto"),
        ("fromM", "seedM", MS), ("bad", "seed", MS),
        ("badlist", "seedM", "-multiscale -multiscale-scales 0,6"),
        ("mtop", "seedM", ""), ("single", "seed", "-major-iteration-mode single -auto-threshold 3"),
    ]:
        r = show("w" + label, f"{J} -start-model {work/start} -save-masks -abs-auto-mask 2 "
                 f"-niter 12 -threshold 0.05 -mgain 0.8 {opt}")
        if r:
            p = work / ("w" + label)
            print("centres", *(num(image(p, "MFS-" + k)[C]) for k in ("dirty", "model", "residual")),
                  np.argwhere(fits.getdata(str(p) + "-masks.fits")).tolist()[:10], r.get("start_model"))
    h = fits.getheader(work / "seed-masks.fits")
    for label, key, value in [
        ("offset", "CRVAL1", 0.1), ("size", "CDELT1", -0.01), ("type", "CTYPE3", "OTHER"),
        ("scale", "SCALE000", 0.1), ("missing", "SCALE000", None), ("ns", "NSCALES", 2),
        ("axis", "CRPIX1", 2), ("grid", "CTYPE1", "OTHER"),
        ("byte", "BITPIX", 8), ("pix", "BITPIX", -32),
    ]:
        hd = h.copy()
        if value is None:
            del hd[key]
        else:
            hd[key] = value
        ar = np.zeros((1,N,N), dtype=np.float32 if label == "pix" else np.uint8)
        ar[0, B[0], B[1]] = 255
        fits.writeto(work / "seed-masks.fits", ar, hd, overwrite=True)
        r = show("w" + label, f"{J} -start-model {work/'seed'} -save-masks -abs-auto-mask 2 "
                 "-niter 2 -threshold 0.001 -mgain 0.8")
        if r:
            print(np.argwhere(fits.getdata(work / ("w" + label + "-masks.fits"))).tolist())
    for label, opt in [("scaled", MS), ("limited", MS + " -fits-mask-scales"),
                       ("scaleA", MS + " -fits-mask-after-auto -abs-auto-mask 2 -threshold 0.001"),
                       ("limitA", MS + " -fits-mask-after-auto -fits-mask-scales -abs-auto-mask 2 -threshold 0.001")]:
        r = show(label, f"{J} {A} -abs-auto-mask 0 -fits-mask {off} -niter 1 -mgain 0.8 {opt}")
        if r:
            print("model support",np.count_nonzero(image(work / label, "MFS-model")))


def precision():
    for j in range(8):
        label = "math" + str(j)
        f = np.float32
        opt = ["", "-double", "-weight uniform", "-weight briggs 0", "-channel-range 0 5",
               "-double -weight uniform", "-taper-gaussian 14", "-no-wgridding"][j]
        r = run(label, f"{J} -niter 1 -mgain 0.5 -auto-mask 3 {opt}")
        a = json.loads((work / (label + "-mask.json")).read_text())["auto"][0]["cycles"][0]
        s = a["sigma"]
        x = image(work / label, "MFS-dirty")
        y = x.astype(f)
        m = np.median(abs(y - np.median(y)))
        g = 1.482602218505602
        print(label, s, float(m), "f32mul/f64mul/f32div/f32round64",
              [s == float(k) for k in [m*f(g), f(float(m)*g), m/f(1/g), f(np.median(abs(x-np.median(x)))*g)]])
        if j != 0:
            continue
        r = run("pauto", f"{J} -niter 1 -mgain 0.5 -auto-threshold 22")
        o = r["run"]
        for x, t in [(x, o["cycles"][0]["threshold"]/22), (image(work / "pauto", "MFS-residual"), o["residual_mad_sigma"])]:
            print("plain", t, "median", np.median(x), "abs", np.median(abs(x))*1.4826,
                  "centered", np.median(abs(x - np.median(x)))*1.4826)
            for half in (x.size//2-1, x.size//2):
                med = np.partition(x.ravel(), half)[half]
                dev = np.partition(abs(x.ravel()-med), half)[half]
                print("order", half, med, dev, dev*1.4826, dev*g)
    for i, opts in enumerate(["", "-mgain 0.2", "-mgain 0.5 -auto-mask-nmiter 1", "-mgain 0.41",
                             "-mgain 0.8", "-mgain 0.8 -major-iteration-mode single", "-mgain 0.8 -gain 0.3",
                             "-mgain 0.8 -gain 0.6", "-mgain 0.7 -gain 0.1 -abs-auto-mask 0.45",
                             "-mgain 0.5 -niter 7 -nmiter 2", "-mgain 0.5 -niter 0 -nmiter 0"]):
        r = show(f"trial{i}", f"{J} {A} -mgain 0.3 -niter 60 -nmiter 4 -auto-threshold 1 {opts}")
        if r:
            print([(num(c["peak_start"]), num(c["abs_flux"]), num(c["q_after"])) for c in r["run"]["cycles"]])
    for i, args in enumerate(["-threshold 0.7", "-abs-auto-mask 0.7", "-threshold 2", "-threshold 0.4 -mgain 0.1",
                             "-threshold 0.3 -fast-subminor", "-abs-auto-mask 0.6 -major-iteration-mode single",
                             "-threshold 0.6 -multiscale -multiscale-scales 0,4"]):
        show(f"less{i}", f"{J} -mgain 0.3 -nmiter 4 -niter 5 {args}")


def spectra():
    with core_ms_write.open_table(ms, readonly=False) as t:
        data = t.getcol("DATA")
        data[:, :4] = [4, -1+2j, -1-2j, 2]
        data[:, 4:] = [2, 3-1j, 3+1j, 6]
        t.putcol("DATA", data)
    for j, opts in enumerate(["", "-fit-spectral-pol 1", "-fit-spectral-pol 2", "-fit-spectral-pol 3",
                              "-pol iquv -join-polarizations", "-pol iquv -join-polarizations -fit-spectral-pol 1",
                              "-pol qu -join-polarizations", "-pol xx,yy -join-polarizations",
                              "-pol iquv -join-polarizations -no-reorder", "-pol iquv -join-polarizations -no-mf-weighting",
                              "-pol iquv -join-polarizations -auto-mask 3 -mgain 0.8",
                              "-pol iquv -join-polarizations -auto-threshold 5",
                              "-pol iquv -join-polarizations -no-reorder -fit-spectral-pol 2",
                              "-pol iq -join-polarizations -abs-auto-mask 0.1 -mgain 0.4 -fits-mask %s" % (work / "sp0-MFS-model.fits"),
                              "-pol iq -join-polarizations -radler-residual -auto-mask 3 -mgain 0.4"]):
        label = "sp" + str(j)
        r = run(label, f"-channels-out 3 -join-channels -niter 1 -gain 0.1 {opts}")
        if not r:
            continue
        p = work / label
        multi = "entries" in r
        pols = r.get("polarizations", ["I"])
        count = len(pols)
        o = r["runs"][0] if multi else r["run"]
        c = o["cycles"][0]
        w = np.array([a["weight_sum"] for a in r["entries" if multi else "channels"]]).reshape(3,count)
        w = w / w.sum(axis=0)
        print(label, opts, "norm",r.get("polarization_normalisation"), "ref", r["reference_frequency_hz"])
        print("weights",w[:,0], w[:,-1], "q0,peak,flux,dqPred,absFlux,thr",
              *(num(t) for t in (o["q0"], c["peak_start"], o["model_flux"], c["dq_predicted"], c["abs_flux"], c["threshold"])))
        peak = np.zeros((N,N))
        for i, pol in enumerate(pols):
            suffix = pol + "-" if multi else ""
            d = np.array([image(p, f"{k:04d}-" + suffix + "dirty") for k in range(3)])
            b = np.array([image(p, f"{k:04d}-psf")[C] for k in range(3)])
            m = np.array([image(p, f"{k:04d}-" + suffix + "model")[C] for k in range(3)])
            avg = image(p, "MFS-" + suffix + "dirty")
            peak += np.tensordot(w[:,0], d, axes=1) * (r.get("polarization_normalisation") or 1)
            print(pol, "D", d[:,32,32], "model", m, "maxMFSerr own/first/last",
                  *(num(abs(avg-np.tensordot(w[:,k],d,axes=1)).max()) for k in [i,0,-1]))
            if j == 2:
                freq = np.array([a["central_hz"] for a in r["channels"]])
                print("frequencies",freq, "ref", w[:,0]@freq, "predicted",
                      np.polyval(np.polyfit(freq, d[:,32,32], 1, w=w[:,0]**0.5),freq)*0.1/b,
                      "normalize first", np.polyval(np.polyfit(freq, d[:,32,32]/b, 1, w=w[:,0]**0.5),freq)*0.1)
        print("first combined peak", num(abs(peak).max()), "error",num(abs(peak).max()-c["peak_start"]))
        if j == 10:
            y = peak.astype(np.float32)
            print("sigma", np.median(abs(y - np.median(y)))*np.float32(1.482602218505602),
                  (work / (label + "-mask.json")).read_text())
    for j, opt in enumerate(["", "-pol iq -join-polarizations", "-pol xx,yy -join-polarizations"]):
        with core_ms_write.open_table(ms, readonly=False) as t:
            data[:] = [0,0,0,2] if j == 1 else [-1,0,0,1]
            t.putcol("DATA", data)
        show(f"can{j}", f"{J} -mgain 0.5 -niter 5 -nmiter 3 -threshold 0.000001 {opt}")


def contract():
    status, usage = call(["--help"])
    print("help", status, usage)
    for label, opts in [
        ("both", "-pol iq -join-polarizations -channels-out 2 -auto-mask 22 -mgain 0.5"),
        ("plain0", "-pol Q -mgain 0.5"), ("auto0", "-pol Q -mgain 0.5 -auto-mask 3"),
        ("sigma0", "-auto-mask 22 -auto-threshold 0 -major-iteration-mode single -mgain 0.5"),
        ("neg", "-abs-auto-mask 0.6 -mgain -0.1"), ("stop", "-auto-mask 22 -mgain 0.5 -stop-tolerance 0.1"),
        ("mm", "-abs-auto-mask 0.6 -mgain-misfit 0.2"),
        ("grow", "-abs-auto-mask 0.6 -mgain 0.5 -gain 1.25"),
        ("thr", "-abs-auto-mask 0.6 -minor-to-threshold -threshold 0.2"),
        ("ind", "-channels-out 2 -abs-auto-mask 0.6 -mgain 0.5"),
        ("one", "-abs-auto-mask 0.6 -mgain 0.5"),
        ("empty", "-pol Q -auto-mask 22 -mgain 0.5 " + MS),
        ("stale", J), ("multi", J + " " + MS), ("multimask", J + " " + MS + " -auto-mask 3"),
        ("fit", J + " -fit-spectral-pol 1 -auto-mask 22 -mgain 0.5"),
        ("missing", J + " -pol iq -join-polarizations -mgain 0.5 -auto-mask 3 -fast-subminor"),
        ("tol", J + " -pol iq -join-polarizations -mgain 0.5 -auto-mask 3 -stop-tolerance 0"),
        ("join", J + " -pol iq -join-polarizations -mgain 0.5 -auto-mask 22 -major-iteration-mode single"),
    ]:
        show("ct" + label, f"-niter 16 -nmiter 3 {opts}")


def transitions():
    for j, opts in enumerate([
        "-auto-mask 22 -auto-threshold 1 -mgain 0.5 -major-iteration-mode single -niter 5",
        "-auto-mask 22 -auto-threshold 1 -mgain 0.5 -auto-mask-nmiter 0 -niter 5",
        "-abs-auto-mask 0.6 -auto-threshold 1 -mgain 0.5 -nmiter 1 -niter 5",
        "-abs-auto-mask 0.6 -auto-threshold 1 -mgain 0.5 -nmiter 2 -niter 7",
        "-abs-auto-mask 0.6 -auto-threshold 1 -mgain 0.5 -nmiter 2 -niter 9",
        "-abs-auto-mask 0.6 -auto-threshold 1 -mgain 0.5 -nmiter 2",
        "-abs-auto-mask 0.6 -mgain 0.5 -auto-mask-nmiter 1 -niter 7",
        "-abs-auto-mask 0.6 -mgain 0.5 -auto-mask-nmiter 1 -niter 8",
        "-abs-auto-mask 0.6 -mgain 0.5 -auto-mask-nmiter 1 -threshold 0.4",
        "-abs-auto-mask 0.6 -mgain 0.5 -auto-mask-nmiter 1 -threshold 0.5",
        "-abs-auto-mask 0.6 -mgain 0.5 -auto-mask-nmiter 0 -threshold 0.5",
        "-abs-auto-mask 0.6 -mgain 0.5 -niter 2 -nmiter 1",
        "-abs-auto-mask 0.6 -mgain 0.5 -major-iteration-mode single -auto-mask-nmiter 0 -threshold 0.2",
        "-abs-auto-mask 0.6 -mgain 0.5 -threshold 0.2 -major-iteration-mode single -auto-threshold 0",
        "-abs-auto-mask 0.6 -mgain 0.5 -threshold 0.3 -auto-threshold 1 -resync-every 3",
        "-auto-mask 22 -mgain 0.3 -threshold 0.1 -auto-threshold 1",
        "-abs-auto-mask 0.01 -mgain 0.3 -nmiter 2 -niter 4",
        "-abs-auto-mask 0.01 -mgain 0.3 -nmiter 2 -niter 8",
        "-abs-auto-mask 0.01 -mgain 0.3 -nmiter 2 -niter 9",
        "-abs-auto-mask 0.01 -mgain 0.3 -nmiter 2 -niter 11",
        "-abs-auto-mask 0.01 -mgain 0.3 -nmiter 2 -niter 12",
        "-abs-auto-mask 0.01 -mgain 0.3 -nmiter 2 -niter 13",
        "-abs-auto-mask 0.6 -mgain 0.5 -threshold 0.4 -auto-mask-nmiter 7",
    ]):
        show(f"ts{j}", f"{J} -niter 50 -nmiter 5 {opts}")


def boundary():
    for j, opt in enumerate([
        "-abs-auto-mask 0.67", "-abs-auto-mask 0.69", "-abs-auto-mask 0.66", "-abs-auto-mask 0.65",
        "-abs-auto-mask 0.7", "-abs-auto-mask 0.67 -major-iteration-mode single",
        "-abs-auto-mask 0.67 -fast-subminor", "-abs-auto-mask 0.67 " + MS,
        "-abs-auto-mask 0.6 -mgain 0.40951", "-abs-auto-mask 0.6 -mgain 0.40951001",
        "-abs-auto-mask 0.6 -mgain 0.40951002", "-abs-auto-mask 0.6 -mgain 0.40951003",
        "-abs-auto-mask 0.6 -mgain 0.4095101", "-abs-auto-mask 0.6 -mgain 0.409511",
        "-abs-auto-mask 0.9 -gain 0.1 -mgain 0.4", "-abs-auto-mask 2 -mgain 0.5 -auto-mask-nmiter 0",
        "-abs-auto-mask 2 -mgain 0.5 -auto-mask-nmiter 0 -major-iteration-mode single",
        "-abs-auto-mask 0.6 -gain 0.5 -mgain 1", "-abs-auto-mask 0.6 -gain 1 -mgain 1",
        "-abs-auto-mask 0.6 -gain 0.4 -mgain 0.5 -major-iteration-mode single -auto-threshold 2",
        "-abs-auto-mask 0.6 -mgain 0 -auto-threshold 1", "-abs-auto-mask 0.6 -mgain 0.5 -auto-threshold 2 -niter 0",
        "-abs-auto-mask 2 -mgain 0.3 -nmiter 1", "-abs-auto-mask 0.6 -mgain 0.3 -nmiter 2",
        "-abs-auto-mask 0.6 -mgain 0.5 -nmiter 1 -major-iteration-mode single",
        "-abs-auto-mask 0.6 -mgain 0.5 -auto-mask-nmiter 1 -major-iteration-mode single -auto-threshold 2",
        "-abs-auto-mask 0.6 -mgain 0.3 -fast-subminor -auto-threshold 2",
    ]):
        show(f"bd{j}", f"{J} -mgain 0.3 -niter 24 -nmiter 4 {opt}")
    for j, opt in enumerate(["-niter 6", "-niter 1 -mgain 0.3", "-niter 6 -mgain 0.3 -threshold 0.1",
                             "-niter 10 -mgain 0.3 -auto-mask 5", "-niter 10 -mgain 0.3 -threshold 0.1 " + MS]):
        show(f"be{j}", f"{J} -fits-mask {work/'bd0-MFS-model.fits'} -nmiter 3 {opt}")
    for j, opt in enumerate(["", "-auto-mask 3", "-abs-auto-mask 0.1", "-abs-auto-mask 0.1 -major-iteration-mode single",
                             "-auto-mask 3 " + MS, "-abs-auto-mask 0.1 " + MS]):
        show(f"bz{j}", f"{J} -pol Q -niter 4 -mgain 0.3 -nmiter 3 {opt}")


def sky():
    # Same noiseless three-source recipe as test_lost_cycles_joined_32, on G8.
    with core_ms_write.open_table(ms / "SPECTRAL_WINDOW") as t:
        freq = t.getcol("CHAN_FREQ")[0]
    with core_ms_write.open_table(ms, readonly=False) as t:
        data = t.getcol("DATA")
        data[:] = 0
        u, v, w = t.getcol("UVW").T
        for dx, dy, i, q, su, sv in [
            (-44.8, 38.4, 1.0, 0.2, -0.1, 0.05),
            (38.4, -48.64, 0.6, -0.1, 0.15, 0),
            (12.8, 51.2, 0.4, 0.05, 0.05, -0.02),
        ]:
            x, y = np.deg2rad(np.array([dx, dy]) * 20 / 3600)
            dist = u*x - v*y - w*(np.sqrt(1-x*x-y*y)-1)
            wave = np.exp(-2j*np.pi*dist[:, None]*freq/299792458)
            data += (wave[...,None] * [i+q, su+1j*sv, su-1j*sv, i-q]).astype(data.dtype)
        t.putcol("DATA", data)
    base = J + " -size 128 128 -scale 20asec -weight briggs 0 -niter 110 -nmiter 5 -mgain 0.7 -threshold 0.03"
    auto = " -abs-auto-mask 0.23 -save-masks"
    for j, opt in enumerate([
        "", "-fast-subminor", "-no-fast-subminor", "-patch 2", "-resync-every 3",
        auto, auto+" -fast-subminor", auto+" -radler-residual", auto+" -major-iteration-mode single",
        auto+" -patch 2", auto+" "+MS, auto+" "+MS+" -major-iteration-mode single",
        "-abs-auto-mask 0.23 -pol iquv -join-polarizations",
        "-abs-auto-mask 0.23 -pol iquv -join-polarizations -no-reorder",
        auto+" -mgain 0.2", auto+" -mgain 0.9", auto+" -mgain 0.7 -auto-mask-nmiter 0",
        auto+" -mgain 0.7 -auto-mask-nmiter 1", auto+" -mgain 0.7 -auto-mask-nmiter 4",
        auto+" -mgain 0.7 -major-iteration-mode single -auto-threshold 1",
    ]):
        label = f"sky{j}"
        r = show(label, f"{base} {opt}")
        if not r:
            continue
        o = r["runs"][0] if "runs" in r else r["run"]
        print("resync",o["resyncs"], "terms", o["correction_terms"], "peaks",
              [(num(c["peak_start"]), num(c["q_after"])) for c in o["cycles"]])
        if "save-masks" in opt and "multiscale" not in opt:
            mask = image(work/label, "masks")
            support = np.logical_or(*(image(work/label, f"{k:04d}-model") != 0 for k in range(2)))
            print("model union XOR mask", int(np.sum(support != mask)))
        if j in (2,13):
            ref = "sky0" if j == 2 else "sky12"
            def products(stem):
                return {f.name[len(stem):]: f.read_bytes() for f in work.glob(stem+"-*.fits")}
            x, y = products(ref), products(label)
            print("FITS byte comparison", ref, label, len(x),len(y), x == y)


def check():
    r = run("check", f"{J} -mgain 0.3 -niter 30 {A}", verbose=True)
    print("run",sorted(r["run"]))
    print((work / "check-mask.json").read_text())
    print("cycles", [(c["stop"],c["components"],c["threshold"]) for c in r["run"]["cycles"]])
    y = np.float32(r["run"]["cycles"][0]["peak_start"])
    for k in [1, 2, 3, 4, 5, 7]:
        end = np.float32(float(r["run"]["cycles"][0]["peak_start"])*.9**k)
        print("estimated achieved",k,float(np.float32(1)-end/y))
    for j, opt in enumerate([
        "-abs-auto-mask 0.6 -auto-threshold 5 -mgain 0.3 -gain 0.1 -major-iteration-mode single",
        "-abs-auto-mask 0.6 -auto-threshold 5 -mgain 0.3 -gain 0.1 -major-iteration-mode single " + MS,
        "-abs-auto-mask 0.6 -auto-threshold 5 -mgain 0.5 -gain 0.1 -fast-subminor",
        "-abs-auto-mask 0.6 -mgain 0.5 -gain 0.1 -fast-subminor",
        "-abs-auto-mask 0.6 -auto-threshold 5 -mgain 0.5 -gain 0.1 -auto-mask-nmiter 0",
        "-abs-auto-mask 0.6 -mgain 0.3 -niter 4 " + MS,
        "-abs-auto-mask 0.6 -mgain 0.3 -auto-threshold 2 -niter 5 " + MS,
        "-abs-auto-mask 0.6 -mgain 0.3 -auto-threshold 2 -niter 6 " + MS,
        "-abs-auto-mask 0.6 -mgain 0.3 -auto-threshold 2 -niter 8 " + MS,
        "-abs-auto-mask 0.6 -mgain 0.3 -auto-threshold 2 -niter 9 " + MS,
        "-abs-auto-mask 0.6 -mgain 0.3 -auto-threshold 2 -niter 10 " + MS,
        "-mgain 0.5 -threshold 0.5 -niter 7", "-mgain 0.5 -threshold 0.2 -niter 7",
        "-mgain 0.5 -threshold 0.5 -nmiter 1", "-mgain 0.5 -threshold 2 -niter 0",
        "-auto-mask 22 -mgain 0.5 -auto-threshold 2 -gain 1.5 -nmiter 4",
        "-threshold 0.02 -mgain 0.5 -fits-mask %s" % (work / "check-MFS-model.fits"),
        "-auto-mask 22 -mgain 0.5 -auto-threshold 1 -gain 0.3 " + MS,
        "-auto-mask 22 -mgain 0.5 -gain 0.1 -multiscale -multiscale-scales 4,0,4",
        "-auto-mask 22 -mgain 0.5 -gain 0.1 -multiscale -multiscale-scales 4",
        "-auto-mask 22 -mgain 0.5 -gain 0.1 -multiscale -multiscale-scales 0,4 -multiscale-trace %s" % (work/"trace"),
    ]):
        label = f"ck{j}"
        save = "-save-masks" if j>=18 else ""
        v = show(label, f"{J} -niter 32 -nmiter 5 {save} {opt}")
        if v and save:
            print(dict(fits.getheader(work / (label + "-masks.fits"))))
    trace = work / "trace"
    if trace.exists():
        print("trace", trace.read_text()[:600])
        for line in trace.read_text().splitlines():
            item = json.loads(line)
            print("pass", {k: item[k] for k in ("cycle", "masked", "stage", "loop", "scale", "components") if k in item})


def details():
    from snel import _core

    d = np.zeros((N, N))
    d[B], d[C] = -1, 2
    h = np.zeros((2*N, 2*N))
    h[N, N] = 1
    for j, (allowed, count) in enumerate([(True, 1), (False, 1), (True, 12)]):
        u = np.zeros_like(d, dtype=np.uint8)
        u[B] = 255 if allowed else 0
        m, r = np.zeros_like(d), np.zeros_like(d)
        o = _core.multiscale_image(N, d, h, u, 0.2, 0.5, count, 3, [0.0], 0, 0.6, 0.2, 2.0, 16, m, r)
        print("binding", j, m[B], m[C], r[B], r[C], {k:v for k,v in o.items() if k != "seconds"})

    for j, opts in enumerate([
        "-channels-out 9 -join-channels", "-channels-out 0", "-pol QUV -join-polarizations",
        "-pol Q,XX -join-polarizations", "-pol U,YY -join-polarizations",
        "-auto-mask 0 -auto-threshold 0", "-abs-auto-mask 0 -threshold 0",
        "-auto-mask 22 -auto-mask-nmiter 0 -nmiter 1", "-auto-mask 22 -nmiter 0",
        "-auto-mask 22 -auto-threshold 2 -mgain 0.4 -multiscale -multiscale-scales 0",
        "-auto-mask 22 -auto-threshold 2 -mgain 0.41 -multiscale -multiscale-scales 0",
        "-auto-mask 22 -auto-threshold 2 -mgain 0.39 -multiscale -multiscale-scales 0",
        "-auto-mask 22 -auto-threshold 2 -mgain 0.38 -multiscale -multiscale-scales 0",
        "-auto-mask 22 -auto-threshold 2 -mgain 0.38",
        "-auto-mask 22 -auto-threshold 2 -mgain 0.38 -fast-subminor",
    ]):
        opt = opts if j < 2 else J + " " + opts
        v = show(f"dt{j}", f"-mgain 0.5 -niter 18 -nmiter 3 {opt}")
        if v and "entries" in v:
            print(v["polarizations"], v["polarization_normalisation"])
    with core_ms_write.open_table(ms, readonly=False) as t:
        data = t.getcol("DATA")
        data[:, :4] = [4, -1+2j, -1-2j, 2]
        data[:, 4:] = [2, 3-1j, 3+1j, 6]
        t.putcol("DATA", data)
    for j, opt in enumerate(["-pol iquv -join-polarizations", "-pol xx,yy -join-polarizations", "-pol iq"]):
        label = f"mf{j}"
        v = run(label, f"-niter 3 -channels-out 3 -join-channels -mgain 0.8 {opt}")
        if v:
            w = np.asarray([e["weight_sum"] for e in v["entries"]]).reshape(3,-1)
            for kind in ("dirty", "model", "residual", "psf"):
                name = (v["polarizations"][0] + "-" if kind != "psf" else "") + kind
                p = work/label
                x = np.stack([image(p, f"{k:04d}-" + name) for k in range(3)])
                y = image(p, "MFS-" + name)
                print(label, name, "error first/last",
                      *(num(abs(np.average(x, axis=0, weights=w[:, k])-y).max()) for k in (0,-1)))
    with core_ms_write.open_table(ms, readonly=False) as t:
        flags = t.getcol("FLAG")
        flags[:,4:] = True
        t.putcol("FLAG", flags)
    for j, opt in enumerate(["", "-pol iq -join-polarizations", MS, "-fit-spectral-pol 2"]):
        show(f"flag{j}", f"{J} -niter 8 -mgain 0.5 {opt}")


def factors():
    from itertools import combinations

    for count in range(2,7):
        for pols in combinations(("I", "Q", "U", "V", "XX", "YY"), count):
            label = "b" + "_".join(pols)
            v = run(label, f"-pol {','.join(pols)} -join-polarizations -niter 1 -mgain 0.5")
            if v:
                print(label, v["polarization_normalisation"], v["runs"][0]["components"])


def cases():
    global ms, work
    version = call(["-version"])
    print(version)
    assert version == (0, "gemclean 0.7.0") and snel.__version__ == "0.7.0"
    groups = {f.__name__: f for f in (
        phases, limits, edges, polar, replay, masks, stats, warm,
        precision, spectra, contract, transitions, boundary, sky, check, details, factors,
    )}
    root = work
    for name in sys.argv[1:] or groups:
        group = groups[name]
        work = root / name
        work.mkdir()
        before = monotonic()
        ms = g8.tiny_ms(work / "fixture.ms")
        group()
        print("completed", name, round(monotonic() - before, 2), flush=True)


if __name__ == "__main__":
    try:
        import numpy as np
        from astropy.io import fits
        import snel
        from snel import core_ms_write

        sys.stdout.reconfigure(errors="backslashreplace")
        fits.conf.use_memmap = False
        os.environ["PYTHONWARNINGS"] = "ignore"
        print("snelkat", snel.__version__)
        start = monotonic()
        with TemporaryDirectory(dir=Path(__file__).resolve().parent) as temp:
            work = Path(temp).resolve()
            assert work.parent == Path(__file__).resolve().parent
            main()
        print("seconds", round(monotonic() - start, 2))
    except BaseException as exc:
        print(type(exc).__name__, str(exc).splitlines()[0] if str(exc) else "")
        sys.exit(1)
