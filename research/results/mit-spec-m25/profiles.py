# SPDX-License-Identifier: MIT
"""Small, deterministic coordinate, Stokes and shape diagnostics. No file I/O."""
import numpy as np


def show(case, func, *args, **kwargs):
    try:
        result = func(*args, **kwargs)
        if isinstance(result, np.ndarray):
            print(case, result.dtype, result.shape, result)
        else:
            print(case, result)
    except Exception as exc:
        print(case, type(exc).__name__, str(exc))


def main():
    from snel import beam_holography as b

    np.set_printoptions(precision=12, threshold=90)
    for half, step in ((1, 0.5), (1, 0.4), (1, 0.47), (1, 0.39), (0, 1), (1, -1), (1, 0)):
        show(("grid", half, step), b.grid, half, step)
    for a in (
        np.eye(2),
        np.array([[1 + 2j, 3], [4j, -2]]),
        np.arange(24).reshape(2, 3, 2, 2).astype(np.complex64),
        np.ones((3, 4)),
        np.ones(4),
        np.array([[np.nan, 1], [0, 2]]),
    ):
        show(("stokes", a.shape), b.stokes_i, a)
    for n in (1, 2, 3, 4):
        q = np.arange(4 * n, dtype=float).reshape(n, 4) ** 2
        show(("gradient", n), b.gradient_magnitude, q, 0.5)
    show("gradient zero", b.gradient_magnitude, q, 0.0)
    r = np.array([0, 0.49, 0.5, 0.51, 1, 1.49, 1.5, 2, 2.99, 3, 3.1, 3.5, 4.0])
    p = np.arange(r.size, dtype=float)
    for step, stop in ((1, 3), (1, 3.25), (0.25, 1), (0.5, 5), (1, 0)):
        show(("bins", step, stop), b.radial_profile, p, r, 0 * r, step_deg=step, rmax_deg=stop)
    p[3] = np.nan
    show("bin nan", b.radial_profile, p, r, 0 * r, step_deg=1, rmax_deg=3)
    show("bins 2d", b.radial_profile, np.arange(9).reshape(3, 3),
         *np.meshgrid([-1, 0, 1], [-1, 0, 1]), step_deg=0.5, rmax_deg=2)
    for case, values in {
        "ok": [1, 0.7, 0.4, 0, 0.1, 0.2, 0.1, 0.01, 0.09, 0.06],
        "scaled": [2, 1.4, 0.8, 0, 0.1, 0.2, 0.1, 0.01, 0.09, 0.06],
        "plateau": [1, 0.5, 0.5, 0, 0, 0.2, 0.2, 0, 0, 0.02],
        "early dip": [1, 0.95, 0.98, 0.3, 0, 0.2, 0.1, 0, 0.1],
        "nan": [1, 0.7, np.nan, 0.3, 0, 0.2, 0.1, 0, 0.1],
        "no half": [1, 0.8, 0.6, 0.8, 0.65, 0.75],
        "no second": [1, 0.6, 0.2, 0.04, 0.05],
        "no peak": [1, 0.3, 0.2, 0.1, 0.05],
        "empty": [],
    }.items():
        show(case, b.lobe_radii, np.arange(len(values)) * 0.25, np.array(values))
    r = np.linspace(0, 3, 3001)
    show("sinc", b.lobe_radii, r, np.sinc(r) ** 2)
    u = np.linspace(-1.5, 1.5, 121)
    x, y = np.meshgrid(u, u)
    dx, dy = x - 0.05, y + 0.1
    for angle in (0, 30, -30, 90):
        c, s = np.cos(np.deg2rad(angle)), np.sin(np.deg2rad(angle))
        rr = ((dx * c + dy * s) / 1.2) ** 2 + ((dy * c - dx * s) / 0.7) ** 2
        g = np.exp(-4 * np.log(2) * rr)
        show(("fit", angle), b.fit_main_lobe, 1.2 * g, x, y)
    for kind, image in (("flat", 1 + 0 * x), ("zero", x * 0), ("negative", x * 0 - 1),
                        ("offset", g + 0.02), ("NaN", np.where(x > 1, np.nan, g)),
                        ("sinc2", np.sinc(np.hypot(dx, dy)) ** 2)):
        show(kind, b.fit_main_lobe, image, x, y)
    for cutoff in (0.01, 0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7):
        image = np.where((g < cutoff) & (x > 0), 0, g)
        show(("trunc", cutoff), b.fit_main_lobe, image, x, y)
    show("flat inputs", b.fit_main_lobe, g.ravel(), x.ravel(), y.ravel())
    show("tiny", b.fit_main_lobe, g[60:62, 60:62], x[60:62, 60:62], y[60:62, 60:62])


if __name__ == "__main__":
    try:
        main()
    except BaseException as exc:
        print(type(exc).__name__, str(exc))
        raise SystemExit(1) from None
