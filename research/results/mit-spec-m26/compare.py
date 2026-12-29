"""M26 paired FITS probes. Run with the snelkat interpreter, passing the second Python."""
import contextlib
import hashlib
import importlib.metadata as md
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile


EXPECTED_FILES = "3703ae3ff325042ea4554798f41df25e7473288cdbe18918b381c39cb7840bdc"
EXPECTED_PIXELS = {"infinite": [[4, 6]], "unusual": [[2, i] for i in (1, 2, 3, 5, 6, 7)]}


def error(exc):
    return type(exc).__name__ + " " + str(exc).split("\n")[0]


def upstream():
    import astropy
    import numpy

    print("B", md.version("breizorro"), numpy.__version__, astropy.__version__)
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        command = md.entry_points(group="console_scripts", name="breizorro")["breizorro"].load()
    if len(sys.argv) > 2:
        sys.argv = ["breizorro", "--help"]
        try:
            command()
        except SystemExit as exc:
            if exc.code:
                raise
        return
    for name, args in json.load(sys.stdin):
        with contextlib.chdir(name):
            sys.argv = ["breizorro", *args]
            status = "ok"
            try:
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    command()
            except SystemExit as exc:
                if exc.code:
                    status = error(exc)
            except BaseException as exc:
                status = error(exc)
            if status != "ok":
                print(name, status)


def fixtures(np):
    rng = np.random.default_rng(260302)
    a = rng.normal(size=(96, 112)).astype("f4")
    a[10:15, 10:13] += 12
    a[55, 17] = 9
    a[70:73, 90:93] = 14
    a[71, 91] = 0
    a[34, 79] = -12
    a[36, 78] = 12
    a[0, 12] = a[-1, -1] = 100
    a[1, 4] = 20
    m = np.zeros((12, 13), "f4")
    m[0, 0] = 1
    m[1, 1:3] = 1
    m[2, 3:6] = 1
    m[5:10, 5:10] = 1
    m[6:9, 6:9] = 0
    ids = m.copy()
    ids[1] *= 4
    ids[2] *= 7
    ids[5:] *= 10
    odd = np.zeros((6, 8), "f4")
    odd[2] = [-2, -0.8, 0.4, 1.8, 4, np.nan, np.inf, -np.inf]
    bad = a.copy()
    bad[3, 5:8] = [np.inf, np.nan, -np.inf]
    edge = np.ones((10, 10), "f4")
    flat = np.zeros((10, 10), "f4")
    flat[2, 1:4] = [1, 0, -1]
    tie = -np.ones((6, 10), "f8")
    for i, value in enumerate([6.5 * 0.28960503952475075, 1.8824328]):
        tie[2+i, 2:5] = [np.nextafter(value, 0), value, np.nextafter(value, np.inf)]
    invalid = -np.ones((10, 10), "f4")
    invalid[4, 5:7] = [-np.inf, 20]
    editing = False
    for name, data, options in [
        ("default", a, {}),
        ("noise", a, dict(savenoise=True, threshold=5.0, boxsize=8)),
        ("small", a[:32, :32] * 1e-3, dict(threshold=5.0, boxsize=8, dilate=1)),
        ("odd", a.astype("f8"), dict(threshold=3.5, boxsize=5, savenoise=True)),
        ("pipeline", a[None, None], dict(dilate=1, fill_holes=True)),
        ("border", edge, dict(savenoise=True)),
        ("flat", flat, dict(savenoise=True, boxsize=3)),
        ("zero", flat * 0, dict(savenoise=True)),
        ("nonfinite", bad, dict(boxsize=4, savenoise=True)),
        ("infinite", invalid, dict(boxsize=3, savenoise=True)),
        ("tie", tie, dict(savenoise=True)),
        ("zerothresh", flat, dict(threshold=0.0)),
        ("negative", flat, dict(threshold=-1.0, boxsize=3)),
        ("positive", a[None], dict(boxsize=3, threshold=3.0, minimum_size=2)),
        ("one", flat, dict(boxsize=1, savenoise=True)),
        ("cube", np.stack([a, a * 0])[None], dict(savenoise=True)),
        ("number", a, dict(number_islands=True)),
        ("edit", m, {}),
        ("min2", m, dict(minimum_size=2)),
        ("min3", m, dict(minimum_size=3)),
        ("labels", m, dict(number_islands=True)),
        ("select", ids, dict(remove_islands=[4], extract_islands=[4, 7, 10])),
        ("sky", ids, dict(extract_islands=["1h59m57.6s:0d00m36s"])),
        ("missing", ids, dict(extract_islands=[53])),
        ("idmin", ids, dict(minimum_size=3)),
        ("labeldrop", m, dict(number_islands=True, remove_islands=[1, 3])),
        ("labelmin", m, dict(number_islands=True, minimum_size=3)),
        ("binary", ids, dict(make_binary=True)),
        ("inv", ids, dict(invert=True)),
        ("disc", m, dict(dilate=3)),
        ("erosion", m, dict(erode=1)),
        ("fill", m, dict(fill_holes=True)),
        ("combine", m, dict(merge=["i1.fits"], subtract=["i2.fits"], number_islands=True)),
        ("sequence", m, dict(minimum_size=3, invert=True, dilate=1, erode=2, fill_holes=True)),
        ("unusual", odd, {}),
    ]:
        if name == "edit":
            editing = True
        yield name, data, options, editing


def read(path, fits):
    with fits.open(path, memmap=False) as hdus:
        return hdus[0].data.copy(), hdus[0].header["BITPIX"], hdus[0].header.get("BUNIT")


def compare(base, bbox):
    import astropy
    from astropy.io import fits
    import numpy as np
    import snel
    import snel.mask as mask

    print("S", snel.__version__, np.__version__, astropy.__version__, flush=True)
    cases = []
    header = fits.Header(dict(BUNIT="Jy/beam", BMAJ=0.01, BMIN=0.01, BPA=0.0, CTYPE1="RA---SIN",
                              CTYPE2="DEC--SIN", CRVAL1=30.0, CRVAL2=0.0, CDELT1=-0.01,
                              CDELT2=0.01, CRPIX1=1, CRPIX2=1))
    for name, data, options, editing in fixtures(np):
        folder = base / name
        folder.mkdir()
        with contextlib.chdir(folder):
            fits.writeto("in.fits", data, header)
            if name == "combine":
                for i in [1, 2]:
                    v = np.zeros_like(data)
                    v[2, i:4] = 1
                    fits.writeto(f"i{i}.fits", v, header)
            args = ["-m" if editing else "-r", "in.fits", "-o", "b.fits"]
            for key, val in options.items():
                args.append("--" + key.replace("_", "-"))
                if isinstance(val, list):
                    args.append(",".join(map(str, val)))
                elif val is not True:
                    args.append(str(val))
            cases.append((name, args))
            try:
                record = mask.mask_file(None if editing else "in.fits", "s.fits",
                                        mask_image="in.fits" if editing else None, **options)
                if name in {"default", "min2", "labelmin", "noise"}:
                    print(name, record, flush=True)
                if Path("in.noise.fits").exists():
                    Path("in.noise.fits").rename("snoise.fits")
            except BaseException as exc:
                print(name, "S", error(exc))
    result = subprocess.run([bbox, "-I", "-B", "-W", "ignore", str(Path(__file__).resolve()), "B"],
                            cwd=base, input=json.dumps(cases), text=True, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, check=False)
    print(result.returncode, "\n".join(s for s in result.stdout.splitlines() if " INFO " not in s))
    digest = hashlib.sha256()
    matches, mismatches, noises, total, failures = [], {}, [], 0, []

    def record_bytes(path):
        content = Path(path).read_bytes()
        digest.update(len(content).to_bytes(8, "big"))
        digest.update(content)

    for name, args in cases:
        with contextlib.chdir(base / name):
            try:
                record_bytes("s.fits")
                if "--savenoise" in args:
                    record_bytes("snoise.fits")
                s, sp, su = read("s.fits", fits)
                b, bp, bu = read("b.fits", fits)
                first = b.reshape(-1, *b.shape[-2:])[0]
                delta = np.count_nonzero(s.squeeze() != first)
                positions = np.argwhere(s.squeeze() != first).tolist()
                if positions != EXPECTED_PIXELS.get(name, []):
                    failures.append((name, "mask"))
                total += first.size
                if delta or s.tobytes() != first.astype(">f4").tobytes():
                    mismatches[name] = int(delta)
                else:
                    matches.append(name)
                print(name, np.count_nonzero(s), np.count_nonzero(first), delta,
                      "same32", s.tobytes() == first.astype(">f4").tobytes(),
                      s.shape, sp, su, b.shape, bp, bu)
                if delta:
                    print("  diff", np.argwhere(s.squeeze() != first)[:8].tolist(),
                          np.unique(s), np.unique(first))
                if name == "tie":
                    print("  ties", s[2:4, 2:5].tolist(), first[2:4, 2:5].tolist())
                if "--savenoise" in args:
                    ns, _, _ = read("snoise.fits", fits)
                    nb, bits, unit = read("in.noise.fits", fits)
                    nb = nb.reshape(-1, *nb.shape[-2:])[0]
                    if ns.tobytes() != nb.astype(">f4").tobytes():
                        noises.append(name)
                    print("  noise", bits, unit, (ns.tobytes() == nb.astype(">f4").tobytes()),
                          np.nanmax(np.abs(ns.squeeze() - nb)), ns.flat[0], nb.flat[0],
                          np.isinf(ns).sum(), np.isinf(nb).sum())
            except BaseException as exc:
                print(name, error(exc))
                failures.append((name, "read"))
    print("cases", len(cases), "pixels", total, "matches", len(matches), "differences",
          mismatches, "noise differences", noises)
    print("S full FITS", digest.hexdigest())
    if result.returncode or len(matches) + len(mismatches) != len(cases):
        raise RuntimeError("incomplete paired run")
    if len(matches) != 33 or noises != ["nonfinite", "infinite"] or failures:
        raise ValueError(f"paired results changed: {failures}")
    if digest.hexdigest() != EXPECTED_FILES:
        raise ValueError("S full-file digest changed")
    print("paired gate passed")


if __name__ == "__main__":
    try:
        if sys.argv[1] == "B":
            upstream()
        else:
            with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as root:
                compare(Path(root), sys.argv[1])
    except BaseException as exc:
        print(error(exc))
        sys.exit(1)
