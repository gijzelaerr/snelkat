# SPDX-License-Identifier: MIT
"""Issue #394: `snel qa` cross-matches an image's sources with RACS,
NVSS and SUMSS catalogue files. The fixtures in tests/data/qa are small
synthetic cuts in each survey's export layout (VizieR asu-tsv with
sexagesimal positions, a CASDA-style CSV, a PyBDSF `.srl`), built from the
same five sources as the image here, with known offsets and flux scales."""

import json
from pathlib import Path

import numpy as np
import pytest
from snel import core_cli, qa

DATA = Path(__file__).parent / "data" / "qa"
FREQ = 1.284e9
# (RA, Dec, flux Jy) of the image's sources; the fixtures were made from them.
SOURCES = [
    (150.0100, -29.9900, 0.50),
    (149.9850, -30.0120, 0.20),
    (150.0180, -30.0150, 0.08),
    (149.9950, -29.9800, 0.12),
    (149.9800, -29.9950, 0.05),
]
BEAM_ARCSEC = 8.0
PIX_ARCSEC = 2.0


def make_image(path, noise=5e-4, seed=394, residual=None):
    """A SIN image of the five point sources convolved with the beam (Jy/beam)."""
    from astropy.io import fits
    from astropy.wcs import WCS

    n = 256
    w = WCS(naxis=4)
    w.wcs.ctype = ["RA---SIN", "DEC--SIN", "FREQ", "STOKES"]
    w.wcs.crval = [150.0, -30.0, FREQ, 1.0]
    w.wcs.crpix = [n / 2 + 1, n / 2 + 1, 1, 1]
    w.wcs.cdelt = [-PIX_ARCSEC / 3600, PIX_ARCSEC / 3600, 1e6, 1]
    rng = np.random.default_rng(seed)
    img = noise * rng.standard_normal((n, n))
    x, y = w.celestial.world_to_pixel_values(
        [s[0] for s in SOURCES], [s[1] for s in SOURCES]
    )
    sigma = BEAM_ARCSEC / PIX_ARCSEC / (2 * np.sqrt(2 * np.log(2)))
    yy, xx = np.indices((n, n))
    for xi, yi, (_, _, flux) in zip(x, y, SOURCES, strict=True):
        img += flux * np.exp(-((xx - xi) ** 2 + (yy - yi) ** 2) / (2 * sigma**2))
    header = w.to_header()
    header["BMAJ"] = header["BMIN"] = BEAM_ARCSEC / 3600
    header["BPA"] = 0.0
    header["BUNIT"] = "JY/BEAM"
    fits.PrimaryHDU(img[None, None].astype(np.float32), header).writeto(path)
    if residual is not None:
        res = noise * rng.standard_normal((n, n))
        fits.PrimaryHDU(res[None, None].astype(np.float32), header).writeto(residual)
    return path


def test_the_finder_recovers_the_sources(tmp_path):
    img = qa.read_image(make_image(tmp_path / "a-image.fits"))
    assert img.freq_hz == FREQ
    rms = qa.robust_rms(img.data)
    assert 4e-4 < rms < 6e-4
    src = qa.find_sources(img, rms)
    assert len(src) == len(SOURCES)
    truth = qa.Catalogue("truth", FREQ, *map(np.array, zip(*SOURCES)),
                         np.full(5, np.nan))  # fmt: skip
    a, b, sep = qa.crossmatch(src, truth, 2.0)
    assert len(a) == 5 and sep.max() < 0.3
    assert np.allclose(src.flux[a], truth.flux[b], rtol=0.03)


def test_readers_take_each_surveys_layout():
    nvss = qa.read_catalogue(DATA / "nvss.tsv", "nvss")
    assert nvss.name == "NVSS" and nvss.freq_hz == 1.4e9 and len(nvss) == 7
    assert nvss.ra[0] == pytest.approx(150.0100, abs=1e-5)
    assert nvss.dec[0] == pytest.approx(-29.9900 - 1 / 3600, abs=1e-5)
    assert nvss.flux[0] == pytest.approx(0.4706)  # mJy in the file
    sumss = qa.read_catalogue(DATA / "sumss.tsv", "sumss")
    assert sumss.freq_hz == 843e6 and len(sumss) == 5
    racs = qa.read_catalogue(DATA / "racs.csv", "racs")
    assert racs.name == "RACS-low" and racs.freq_hz == 887.5e6
    assert racs.flux_err[0] == pytest.approx(3e-4)
    bdsf = qa.read_pybdsf(DATA / "pybdsf.srl", FREQ)
    assert len(bdsf) == 5 and bdsf.flux[0] == pytest.approx(0.5)
    with pytest.raises(ValueError, match="survey"):
        qa.read_catalogue(DATA / "racs.csv", "first")
    with pytest.raises(ValueError, match="no flux column"):
        qa.read_catalogue(DATA / "racs.csv", "nvss")


def test_offsets_and_flux_ratios_against_each_survey(tmp_path):
    image = make_image(tmp_path / "a-image.fits", residual=tmp_path / "a-residual.fits")
    rec = qa.qa(
        image, residual=tmp_path / "a-residual.fits",
        catalogues=[("nvss", DATA / "nvss.tsv"), ("sumss", DATA / "sumss.tsv"),
                    ("racs", DATA / "racs.csv")],
    )  # fmt: skip
    assert rec["sources"]["count"] == 5 and rec["frequency_hz"] == FREQ
    assert rec["dynamic_range"] == pytest.approx(0.5 / rec["rms_jy"], rel=0.05)
    by = {c["catalogue"]: c for c in rec["catalogues"]}
    nvss = by["NVSS"]
    # The source outside the image is left out; the faint one is unmatched.
    assert nvss["catalogue_sources_in_image"] == 6 and nvss["matched"] == 5
    assert nvss["offset_dec_arcsec"]["median"] == pytest.approx(1.0, abs=0.3)
    assert abs(nvss["offset_ra_arcsec"]["median"]) < 0.3
    assert nvss["flux_ratio"]["median"] == pytest.approx(1.0, abs=0.03)
    sumss = by["SUMSS"]
    assert sumss["offset_ra_arcsec"]["median"] == pytest.approx(0.5, abs=0.3)
    assert sumss["flux_ratio"]["median"] == pytest.approx(1.1, abs=0.03)
    assert by["RACS-low"]["flux_ratio"]["median"] == pytest.approx(0.95, abs=0.03)
    # A PyBDSF list instead of the finder: the fluxes are its own.
    rec = qa.qa(
        image, sources=DATA / "pybdsf.srl", catalogues=[("racs", DATA / "racs.csv")]
    )
    assert rec["sources"]["from"] == "pybdsf"
    assert rec["catalogues"][0]["flux_ratio"]["median"] == pytest.approx(0.95, abs=1e-3)


def test_crossmatch_is_one_to_one_closest_first():
    src = qa.Catalogue("s", 1e9, np.array([10.0, 10.0 + 2 / 3600]), np.array([0.0, 0.0]),
                       np.ones(2), np.ones(2))  # fmt: skip
    cat = qa.Catalogue("c", 1e9, np.array([10.0 + 1.5 / 3600]), np.array([0.0]),
                       np.ones(1), np.ones(1))  # fmt: skip
    a, b, sep = qa.crossmatch(src, cat, 5.0)
    assert list(a) == [1] and list(b) == [0]
    assert sep[0] == pytest.approx(0.5, abs=1e-6)


def test_the_command_writes_json(tmp_path, capsys):
    image = make_image(tmp_path / "a-image.fits")
    out = tmp_path / "qa.json"
    code = core_cli.main(["qa", str(image), "--nvss", str(DATA / "nvss.tsv"),
                          "--out", str(out), "--no-matches"])  # fmt: skip
    assert code == 0
    rec = json.loads(out.read_text(encoding="utf-8"))
    assert rec["catalogues"][0]["matched"] == 5
    assert "matches" not in rec["catalogues"][0]
    assert "NVSS: 5 of 6 matched" in capsys.readouterr().out
    with pytest.raises(SystemExit, match="missing.fits"):
        core_cli.main(["qa", str(tmp_path / "missing.fits")])


def test_the_command_writes_a_receipt_with_the_summary(tmp_path):
    image = make_image(tmp_path / "b-image.fits")
    assert core_cli.main(["qa", str(image), "--racs", str(DATA / "racs.csv")]) == 0
    receipt = tmp_path / "b-image.qa.snel-receipt.json"
    rec = json.loads(receipt.read_text(encoding="utf-8"))
    assert rec["stage"] == "qa" and rec["exit"] == 0
    assert rec["qa"]["catalogues"][0]["matched"] == 5
    assert "matches" not in rec["qa"]["catalogues"][0]
    names = {Path(p["path"]).name for p in rec["inputs"]}
    assert {"b-image.fits", "racs.csv"} <= names
    assert [Path(p["path"]).name for p in rec["outputs"]] == ["b-image.qa.json"]
    # A failed call leaves a receipt with its exit code; --no-receipt none.
    with pytest.raises(SystemExit):
        core_cli.main(["qa", str(image), "--nvss", str(tmp_path / "none.tsv"),
                       "--out", str(tmp_path / "c.qa.json")])  # fmt: skip
    failed = json.loads((tmp_path / "c.qa.snel-receipt.json").read_text("utf-8"))
    assert failed["exit"] == 2 and failed["qa"] is None
    core_cli.main(["--no-receipt", "qa", str(image), "--out", str(tmp_path / "d.json")])
    assert not (tmp_path / "d.qa.snel-receipt.json").exists()


def test_the_mcp_tool_reads_and_writes_nothing(tmp_path):
    from snel import mcp_tools

    image = make_image(tmp_path / "e-image.fits")
    before = sorted(p.name for p in tmp_path.iterdir())
    tools = mcp_tools.Tools(roots=[tmp_path, DATA])
    out = tools.qa(
        image, {"nvss": str(DATA / "nvss.tsv"), "sumss": [str(DATA / "sumss.tsv")]}
    )
    json.dumps(out, allow_nan=False)
    assert [c["matched"] for c in out["catalogues"]] == [5, 5]
    assert "matches" not in out["catalogues"][0]
    assert (
        "matches"
        in tools.qa(image, {"nvss": str(DATA / "nvss.tsv")}, matches=True)[
            "catalogues"
        ][0]
    )
    assert sorted(p.name for p in tmp_path.iterdir()) == before
    with pytest.raises(mcp_tools.ToolError, match="survey 'first'"):
        tools.qa(image, {"first": str(DATA / "nvss.tsv")})
    with pytest.raises(mcp_tools.ToolError, match="outside"):
        mcp_tools.Tools(roots=[DATA]).qa(image)


def test_a_vizier_file_with_several_tables(tmp_path):
    """A query for a whole VizieR catalogue holds sources, then components."""
    head = "RAJ2000\tDEJ2000\tFtot\ndeg\tdeg\tmJy\n---\t---\t---\n"
    parts = "GID\tRAJ2000\tDEJ2000\tFtot\n\tdeg\tdeg\tmJy\n---\t---\t---\t---\n"
    path = tmp_path / "racs.tsv"
    path.write_text(
        "#RESOURCE=x\n#Table\tcut:\n" + head + "150.0\t-30.0\t10.0\n\n"
        "#Table\tregion:\n" + head + "151.0\t-31.0\t20.0\n\n"
        "#Table\tcomponents:\n" + parts + "1\t150.0\t-30.0\t6.0\n",
        encoding="utf-8",
    )
    cat = qa.read_catalogue(path, "racs")
    assert np.allclose(cat.ra, [150.0, 151.0])
    assert np.allclose(cat.flux, [0.010, 0.020])


@pytest.mark.parametrize("second, unit", [(20.0, "mJy"), (0.02, "Jy")])
def test_each_vizier_table_keeps_its_own_units(tmp_path, second, unit):
    """Joined tables were all read in the first one's unit: 1 Jy as 1 mJy."""
    path = tmp_path / "racs.tsv"
    path.write_text(
        "#Table\ta:\nRAJ2000\tDEJ2000\tFtot\te_Ftot\ndeg\tdeg\tmJy\tmJy\n"
        "---\t---\t---\t---\n150.0\t-30.0\t10.0\t1.0\n"
        f'#Table\tb:\nRAJ2000\tDEJ2000\tFtot\te_Ftot\n"h:m:s"\t"d:m:s"\t{unit}\t{unit}\n'
        f"---\t---\t---\t---\n10:04:00\t-31:00:00\t{second}\t{second / 10}\n",
        encoding="utf-8",
    )
    cat = qa.read_catalogue(path, "racs")
    assert np.allclose(cat.ra, [150.0, 151.0]) and np.allclose(cat.dec, [-30, -31])
    assert np.allclose(cat.flux, [0.010, 0.020])
    assert np.allclose(cat.flux_err, [0.001, 0.002])


def test_a_flux_unit_in_some_tables_only_is_refused(tmp_path):
    names, rule = "RAJ2000\tDEJ2000\tFtot\n", "---\t---\t---\n"
    path = tmp_path / "racs.tsv"
    path.write_text(
        f"#Table\ta:\n{names}deg\tdeg\tJy\n{rule}150.0\t-30.0\t1.0\n"
        f"#Table\tb:\n{names}deg\tdeg\t\n{rule}151.0\t-31.0\t1.0\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Ftot has a unit in some"):
        qa.read_catalogue(path, "racs")


def gaussians(tmp_path, sources, fwhm=4.0, noise=0.0, seed=394):
    """An image, in units of its rms, of (x, y, peak, width in beams) sources;
    the noise has the beam's correlation."""
    from astropy.io import fits

    path = make_image(tmp_path / "a-image.fits", noise=0.0)
    with fits.open(path, mode="update") as hdus:
        n = hdus[0].data.shape[-1]
        yy, xx = np.indices((n, n))
        beam = fwhm / (2 * np.sqrt(2 * np.log(2)))
        img = np.zeros((n, n))
        for x, y, peak, width in sources:
            r2 = (xx - x) ** 2 + (yy - y) ** 2
            img += peak * np.exp(-r2 / (2 * (beam * width) ** 2))
        if noise:
            u, v = np.fft.rfftfreq(n), np.fft.fftfreq(n)[:, None]
            white = np.random.default_rng(seed).normal(size=(n, n))
            kernel = np.exp(-2 * np.pi**2 * beam**2 * (u**2 + v**2))
            corr = np.fft.irfft2(np.fft.rfft2(white) * kernel, s=(n, n))
            img += noise * corr / corr.std()
        hdus[0].data[0, 0] = img
        for key in ("BMAJ", "BMIN"):
            hdus[0].header[key] = fwhm * PIX_ARCSEC / 3600
    return qa.read_image(path)


@pytest.mark.parametrize("thresh_isl", [2.0, 3.0, 4.0])
@pytest.mark.parametrize("width", [1.0, 2.0, 3.0])
@pytest.mark.parametrize("snr", [6.0, 10.0, 100.0])
def test_the_flux_counts_the_wings_below_the_island(tmp_path, snr, width, thresh_isl):
    """A Gaussian of any width, unresolved ones too, cut at any level and
    centred anywhere in a pixel: the bare island sum read 1 - 3 / snr of the
    flux at the default 3 sigma (50 % at 6 sigma)."""
    for dx, dy in ((0.0, 0.0), (0.5, 0.0), (0.5, 0.5), (0.2, 0.35)):
        img = gaussians(tmp_path, [(128 + dx, 128 + dy, snr, width)])
        (tmp_path / "a-image.fits").unlink()
        src = qa.find_sources(img, 1.0, thresh_isl=thresh_isl)
        assert len(src) == 1
        if snr == 6.0 and thresh_isl == 4.0:  # the noise on P alone is a third
            assert np.isnan(src.flux[0])
        else:
            assert src.flux[0] == pytest.approx(snr * width**2, rel=0.25)


def test_no_flux_where_the_peak_is_at_the_island_threshold(tmp_path):
    """At 5.01 sigma with both thresholds at 5 one pixel is left, and the
    correction gave 27.6 times the flux. The source stays, without a flux."""
    img = gaussians(tmp_path, [(128, 128, 5.01, 1.0), (60, 60, 50.0, 1.0)])
    src = qa.find_sources(img, 1.0, thresh_isl=5.0, thresh_pix=5.0)
    faint = np.argmin(src.peak)
    assert list(src.npix[[faint]]) == [1] and np.isnan(src.flux[faint])
    assert src.flux[1 - faint] == pytest.approx(50.0, rel=0.05)
    # At the default threshold the same source has one.
    src = qa.find_sources(img, 1.0)
    assert src.flux[np.argmin(src.peak)] == pytest.approx(5.01, rel=0.2)


def test_no_flux_from_one_pixel_of_a_narrow_beam(tmp_path):
    """The second review's case: a beam of 2.4 pixels and a centred source of 8
    sigma, both thresholds at 5. One pixel is left, which gave 3.27 for 8."""
    img = gaussians(tmp_path, [(128, 128, 8.0, 1.0)], fwhm=2.4)
    src = qa.find_sources(img, 1.0, thresh_isl=5.0, thresh_pix=5.0)
    assert list(src.npix) == [1] and np.isnan(src.flux[0])


def test_the_correction_beats_the_bare_sum_on_a_random_scan(capsys):
    """A short run of the note's scan: beams, angles, widths, peaks, positions
    and thresholds of noiseless Gaussians. It records errors, it proves none."""
    import importlib.util

    where = Path(__file__).parents[1] / "research/results/qa-394/scan394.py"
    spec = importlib.util.spec_from_file_location("scan394", where)
    scan = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scan)
    scan.IMAGES = 60
    rows = scan.main(101)
    corrected, bare = rows[:, 0], np.abs(rows[:, -1] - 1)
    assert len(rows) > 1000
    assert np.median(corrected) < 0.01 and np.median(bare) > 0.1
    assert (bare < corrected).mean() < 0.01


def one_source(beam, pa, offset, peak, width=None, at=(128, 128), masked=False):
    """A noiseless Gaussian in an image of rms 1; `width`: its FWHM (pixels)
    when it is not the beam's; `masked`: NaN from the column before it down."""
    from astropy.wcs import WCS

    w = WCS(naxis=2)
    w.wcs.ctype, w.wcs.crval = ["RA---SIN", "DEC--SIN"], [150.0, -30.0]
    w.wcs.cdelt, w.wcs.crpix = [-1 / 3600, 1 / 3600], [128, 128]
    a = np.radians(pa)
    yy, xx = np.indices((256, 256), float)
    dx, dy = xx - at[0] - offset[0], yy - at[1] - offset[1]
    # x grows to the west; position angles run from north to east
    u = (-dx * np.sin(a) + dy * np.cos(a)) / (width or beam[0])
    v = (dx * np.cos(a) + dy * np.sin(a)) / (width or beam[1])
    data = peak * np.exp(-4 * np.log(2) * (u**2 + v**2))
    if masked:
        data[:, : at[0]] = np.nan
    head = {"BMAJ": beam[0] / 3600, "BMIN": beam[1] / 3600, "BPA": pa}
    return qa.Image(data, w, head, FREQ, "one")


@pytest.mark.parametrize(
    "case",
    [
        {"beam": (4.0, 4.0), "offset": (0, 0), "peak": 10.0, "at": (0, 128)},
        {"beam": (4.0, 4.0), "offset": (0, 0), "peak": 10.0, "at": (128, 255)},
        {"beam": (4.0, 4.0), "offset": (0, 0), "peak": 10.0, "masked": True},
        {"beam": (2.4, 1.6), "pa": 30.0, "offset": (0, -0.15), "peak": 6.9},
        {"beam": (0.8, 0.8), "offset": (0.5, 0.5), "peak": 160000.0},
    ],
    ids=["first-column", "last-row", "masked", "narrow-minor-axis", "narrow"],
)
def test_no_flux_for_clipped_masked_or_undersampled_sources(case):
    """The third review's cases: read 0.63-0.67 of the truth before."""
    src = qa.find_sources(one_source(**{"pa": 0.0, **case}), 1.0)
    assert len(src) >= 1 and np.isnan(src.flux).all()


def test_a_masked_pixel_elsewhere_changes_nothing():
    img = one_source((4.0, 4.0), 0.0, (0, 0), 10.0)
    want = qa.find_sources(img, 1.0).flux
    img.data[:, :100] = np.nan
    assert np.isfinite(want).all() and np.array_equal(
        qa.find_sources(img, 1.0).flux, want
    )


@pytest.mark.parametrize(
    "case, true, reads",
    [
        ({"beam": (4.0, 2.0), "pa": 30.0, "offset": (0.15, -0.35), "peak": 5.5}, 5.5, 7.43),
        ({"beam": (2.0, 2.0), "pa": 0.0, "offset": (0.5, 0.5), "peak": 10.2, "width": 2.4}, 14.69, 19.94),
    ],
    ids=["between-the-positions", "wider-than-the-beam"],
)  # fmt: skip
def test_errors_the_estimate_misses_are_on_record(case, true, reads):
    """The third review's cases that keep a flux, 35 and 36 % high: the limit
    of a third is an estimate. No bound is claimed; the values are recorded."""
    src = qa.find_sources(one_source(**case), 1.0)
    assert src.flux[0] == pytest.approx(reads, abs=0.01)
    assert reads > true * (1 + qa.MAX_FLUX_ERROR)


def test_a_faint_blend_reads_high_on_record():
    """Two 4.9 sigma sources 4 pixels apart, beam 4 pixels: 54 % high."""
    img = one_source((4.0, 4.0), 0.0, (0.5, 0.5), 4.9)
    img.data += one_source((4.0, 4.0), 0.0, (4.5, 0.5), 4.9).data
    src = qa.find_sources(img, 1.0)
    assert len(src) == 1 and src.flux[0] == pytest.approx(1.54 * 9.8, rel=0.02)


def test_missing_fluxes_of_a_source_list_are_the_lists(tmp_path, capsys):
    image = make_image(tmp_path / "a-image.fits")
    srl = tmp_path / "s.csv"
    srl.write_text(
        "RA,DEC,Total_flux\n150.01,-29.99,0.5\n149.985,-30.012,nan\n", encoding="utf-8"
    )
    core_cli.main(["--no-receipt", "qa", str(image), "--sources", str(srl)])
    said = capsys.readouterr().out
    assert f"1 of 2 sources have no flux in {srl}" in said
    assert "threshold" not in said


def test_a_source_without_a_flux_is_matched_and_reported(tmp_path, capsys):
    img = gaussians(tmp_path, [(128, 128, 5.2, 1.0)], noise=1.0, seed=1)
    peak = img.data[126:131, 126:131].max()
    ra, dec = img.wcs.pixel_to_world_values(128, 128)
    cat = tmp_path / "racs.csv"
    cat.write_text(f"RA,Dec,Total_flux\n{ra},{dec},5200\n", encoding="utf-8")
    level = str(0.98 * peak / qa.robust_rms(img.data))
    out = tmp_path / "qa.json"
    core_cli.main(["qa", img.path, "--racs", str(cat), "--out", str(out),
                   "--thresh-isl", level, "--thresh-pix", level])  # fmt: skip
    text = out.read_text(encoding="utf-8")
    assert "NaN" not in text
    rec = json.loads(text)
    assert rec["sources"]["flux_not_measured"] == rec["sources"]["count"] >= 1
    match = rec["catalogues"][0]["matches"][0]
    assert match["flux_jy"] is None and match["flux_ratio"] is None
    assert rec["catalogues"][0]["flux_ratio"] is None
    said = capsys.readouterr().out
    assert "no flux ratio" in said and "sources have no flux" in said


@pytest.mark.parametrize("thresh", [(3.0, 5.0), (4.0, 5.0), (5.0, 5.0)])
def test_noisy_sources_have_the_right_flux_on_average(tmp_path, thresh):
    """64 unresolved sources of 12 sigma at random sub-pixel centres in
    correlated noise. The correction reads about 5 % high there
    (research/qa-oracle-394.md); the bare sum reads 25-42 % low."""
    rng = np.random.default_rng(3)
    grid = 16 + 32 * np.stack(np.meshgrid(range(8), range(8)), -1).reshape(-1, 2)
    xy = grid + rng.uniform(-0.5, 0.5, grid.shape)
    img = gaussians(tmp_path, [(x, y, 12.0, 1.0) for x, y in xy], noise=1.0)
    src = qa.find_sources(img, 1.0, *thresh)
    flux = src.flux[src.peak > 8]
    assert len(flux) == 64 and np.isfinite(flux).all()
    assert np.median(flux) == pytest.approx(12.0, rel=0.1)
    assert flux.min() > 6 and flux.max() < 24


@pytest.mark.parametrize("peaks", [(20.0, 20.0), (50.0, 10.0)])
def test_a_blend_has_about_the_sum_of_its_fluxes(tmp_path, peaks):
    """Two sources 1.5 beams apart are one island: the correction, for one
    Gaussian, is only approximate there."""
    img = gaussians(tmp_path, [(125, 128, peaks[0], 1.0), (131.3, 128, peaks[1], 1.0)])
    src = qa.find_sources(img, 1.0)
    assert len(src) == 1
    assert src.flux[0] == pytest.approx(sum(peaks), rel=0.15)
