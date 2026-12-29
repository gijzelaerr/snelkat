"""M26 FITS and sky-coordinate probes, run with the snelkat interpreter."""
import contextlib
from pathlib import Path
import tempfile


def attempt(tag, fn, *args, **kw):
    try:
        value = fn(*args, **kw)
        print(tag, value)
    except Exception as exc:
        print(tag, type(exc).__name__, str(exc).split("\n")[0])


def image(path):
    return fits.getdata(path, memmap=False)


def planes(h):
    for shape in ((5, 6), (3, 5, 6), (2, 3, 5, 6), (1, 1, 1, 5, 6), (3, 1, 4)):
        x = np.arange(np.prod(shape), dtype="f8").reshape(shape)
        x.flat[:3] = [np.nan, np.inf, -np.inf]
        fits.writeto("src.fits", x, h, overwrite=True)
        data, hdr = m.read_plane(Path("src.fits"))
        old = hdr.tostring()
        result = m.write_mask(Path("out.fits"), data, hdr)
        y = image("out.fits")
        saved = fits.getheader("out.fits")
        print("F1", shape, data.shape, data.dtype, hdr["NAXIS"], data.flat[:4].tolist(),
              data.tobytes() == x.reshape(-1, *shape[-2:])[0].astype(">f8").tobytes(),
              result, hdr.tostring() == old, y.shape, y.dtype,
              y.tobytes() == data.astype(">f4").tobytes(), saved["BUNIT"])
        if len(shape) == 4:
            print("F1 cards", list(saved.items()))
    for numbered, unit in ((True, None), (True, "rms"), (False, ""), (False, "noise")):
        m.write_mask("out.fits", np.eye(3), fits.Header(), numbered, unit)
        print("F2", numbered, unit, fits.getheader("out.fits")["BUNIT"], image("out.fits").shape)
    fits.HDUList([fits.PrimaryHDU(), fits.ImageHDU(np.eye(2))]).writeto("ext.fits")
    fits.writeto("vector.fits", np.arange(4.0))
    for path in ["ext.fits", "vector.fits", "missing.fits"]:
        attempt("F2", m.read_plane, path)
    fits.writeto("int.fits", np.eye(4, dtype="i2"))
    attempt("F2 int", m.mask_file, "int.fits")
    attempt("F2 int mask", m.mask_file, mask_image="int.fits")
    fits.writeto("scaled.fits", np.eye(4, dtype="uint16"))
    attempt("F2 scaled", m.mask_file, mask_image="scaled.fits")


def coordinates(h):
    a = np.arange(20).reshape(4, 5)
    a[1, 1] = -3
    for spec in [0, 1000, "003", "-1", -1, " 1", "1.0", "+2", "abc",
                 "2h00m00s:0d00m00s", "01h59m00s:00d15m00s", "1h58m:0d15m",
                 "29.5d:0.125d", "29.5d:0.375d", "29.5d:0.625d", "29.5d:-0.125d",
                 "02h01m:00d00m", "1h50m:0d", "29.5:0.25", "1h58m,0d15m"]:
        attempt("F3 " + repr(spec), m.island_number, spec, a, h)
    attempt("F3 no WCS", m.island_number, "1h58m:0d15m", a, None)


def files(h):
    a = np.zeros((5, 6), "f4")
    a[1, 2] = 4
    a[3, 3] = 9
    for path in ("a.fits", "b.fit", "c.part.FITS", "d.fits.gz", "nosuffix"):
        fits.writeto(path, a, h)
        print("F4", path, m.mask_file(Path(path), savenoise=True)["mask"],
              m.mask_file(mask_image=path)["mask"])
    print("F4 noise", sorted(str(p) for p in Path().glob("*.noise.fits")))
    print("F4", m.mask_file("a.fits", Path("result.fits"), threshold=3, boxsize=3,
                            number_islands=True, savenoise=True, remove_islands=["1"]))
    print("F4", m.mask_file(mask_image="b.fit", savenoise=True))
    print("F4", image("result.fits").sum(), fits.getheader("a.noise.fits")["BUNIT"],
          Path("result.noise.fits").exists())
    Path("input").mkdir()
    fits.writeto("input/edit.fits", a)
    print("F4", m.mask_file(mask_image="./input/edit.fits", savenoise=True))
    print("F4", sorted(str(p) for p in Path("input").iterdir()))
    attempt("F4", m.mask_file)
    attempt("F4", m.mask_file, "a.fits", mask_image="a.fits")
    attempt("F4", m.mask_file, "a.fits", "missing/out.fits")
    coord = "1h58m:0d15m"
    for opts in [dict(remove_islands=[coord]), dict(extract_islands=[coord]),
                 dict(remove_islands=["4"]), dict(number_islands=True, remove_islands=[coord]),
                 dict(remove_islands=[coord], extract_islands=[coord]),
                 dict(number_islands=True, remove_islands=["1"]),
                 dict(merge=["a.fits"], remove_islands=["1"]),
                 dict(subtract=["a.fits"], remove_islands=[coord]),
                 dict(extract_islands=["17"]), dict(remove_islands=["abc"]),
                 dict(remove_islands=["0"]), dict(extract_islands=["0"]),
                 dict(extract_islands=["1h58m:0d15m", "1h57m:0d45m"])]:
        try:
            rec = m.mask_file(mask_image="a.fits", outfile="f.fits", **opts)
            print("F5", opts, rec["pixels"], np.unique(image("f.fits")).tolist(),
                  fits.getheader("f.fits")["BUNIT"])
        except Exception as exc:
            print("F5", opts, type(exc).__name__, str(exc).split("\n")[0])
    fits.writeto("aux.fits", np.array([[0, 0.2, np.nan, -1, np.inf, 0]] * 5, "f4"))
    fits.writeto("bad.fits", np.ones((1, 6), "f4"))
    fits.writeto("mask.reg", a)
    for opts in (dict(merge=["aux.fits"]), dict(subtract=["aux.fits"]),
                 dict(merge=["bad.fits"]), dict(merge=["mask.reg"]), dict(merge=["none.reg"])):
        try:
            rec = m.mask_file(mask_image="a.fits", outfile="g.fits", **opts)
            print("F6", opts, rec["pixels"], image("g.fits")[1].tolist())
        except Exception as exc:
            print("F6", opts, type(exc).__name__, str(exc).split("\n")[0])
    for opts in [dict(extract_islands=["1"]), dict(number_islands=True, extract_islands=[coord]),
                 dict(merge=["a.fits"], minimum_size=2)]:
        print("F7", opts, m.mask_file("a.fits", "r.fits", **opts), image("r.fits").sum())


def extra(h):
    cube = np.arange(30, dtype="f8").reshape(1, 1, 5, 6)
    h = h.copy()
    h["CTYPE3"], h["CTYPE4"] = "FREQ", "STOKES"
    fits.writeto("cube.fits", cube, h, checksum=True)
    rec = m.mask_file(mask_image="cube.fits", extract_islands=["1h58m:0d15m"])
    print("F8", rec, image(rec["mask"]).sum())
    saved = fits.getheader(rec["mask"])
    old = fits.getheader("cube.fits")
    print("F8 checksums retained", [saved[k] == old[k] for k in ("CHECKSUM", "DATASUM")])
    with fits.open(rec["mask"], memmap=False) as hdus:
        print("F8 verification", hdus[0].verify_checksum(), hdus[0].verify_datasum())
    h.update(dict(BLANK=-1, BSCALE=2, BZERO=1, ORIGIN="M26"))
    m.write_mask("cards.fits", cube[0, 0], h)
    print("F8 cards", list(fits.getheader("cards.fits").keys()))
    for opts in (dict(merge=["missing.fits"]), dict(remove_islands=["bad"])):
        attempt("F8", m.mask_file, "cube.fits", savenoise=True, **opts)
        print("F8 noise, mask", Path("cube.noise.fits").exists(), Path("cube.mask.fits").exists())


if __name__ == "__main__":
    try:
        import numpy as np
        from astropy.io import fits
        import snel.mask as m

        header = fits.Header(dict(CTYPE1="RA---CAR", CTYPE2="DEC--CAR", CRVAL1=30.0,
                                  CRVAL2=0.0, CDELT1=-0.25, CDELT2=0.25, CRPIX1=1.0,
                                  CRPIX2=1.0, BUNIT="Jy/beam", BMAJ=0.5, OBJECT="M26",
                                  DATAMIN=-4.0, DATAMAX=5.0))
        header.add_history("M26 fixture")
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as root:
            with contextlib.chdir(root):
                planes(header)
                coordinates(header)
                files(header)
                extra(header)
    except BaseException as exc:
        print(type(exc).__name__, str(exc).split("\n")[0])
        raise SystemExit(1) from None
