# SPDX-License-Identifier: MIT
"""Offline O12 experiment. Only the equations in sections 1 and 2 are needed."""

from functools import cache
from itertools import pairwise

import numpy as np

ORDERS = (48, 64, 96, 192)
WIDTHS = (6, 10, 16)
RATIOS = range(180, 261, 5)


@cache
def quadrature(order):
    nodes, weights = np.polynomial.legendre.leggauss(order)
    theta = nodes[order // 2 :] * np.pi / 2
    return np.sin(theta), np.cos(theta), weights[order // 2 :] * np.pi / 2


def response(x, width, beta, order):
    # s = W sin(theta)/2. Include the reflected half by evenness (O10).
    sine, cosine, weight = quadrature(order)
    return np.cos(np.pi * width * np.outer(x, sine)) @ (
        width * weight * cosine * np.exp(beta * (cosine - 1))
    )


def axis(x, offsets, width, beta):
    # Factor out the exact fractional phasor before comparing with 1.
    start = np.ceil(offsets) - width // 2
    j = np.arange(width)
    s = start[:, None] - offsets[:, None] + j
    taps = np.exp(beta * (np.sqrt(1 - (2 * s / width) ** 2) - 1))
    spread = taps @ np.exp(2j * np.pi * np.outer(j, x))
    spread *= np.exp(2j * np.pi * np.outer(start - offsets, x))
    return spread / response(x, width, beta, 96)


def convergence(r):
    return [np.max(np.abs(a / b - 1)) for a, b in pairwise(r)]


def scan(width, ratio, sigma=2):
    x = np.arange(-256, 257) / (512 * sigma)
    beta = width * ratio / 100
    r = [response(x, width, beta, order) for order in ORDERS]
    errors = []
    for phase in (0, 1):
        offsets = (2 * np.arange(64) + phase) / 128
        errors.append(np.max(np.abs(axis(x, offsets, width, beta) - 1)))
    return (*errors, *convergence(r))


def field(width, ratio, sigma, shape, center, signs, shift, edge=0.2):
    nx, ny = shape
    beta = width * ratio / 100
    nu, nv = 2 * np.ceil(sigma * np.array(shape) / 2)
    h, k = np.arange(nx) - nx // 2, np.arange(ny) - ny // 2
    l = center[0] + signs[0] * h * 0.008
    m = center[1] + signs[1] * k * 0.005
    r2 = l[:, None] ** 2 + m**2
    q = -r2 / (1 + np.sqrt(1 - r2))
    q0 = (q.min() + q.max()) / 2 if shift else 0
    dw = edge / np.max(np.abs(q - q0))
    x, y, z = h / nu, k / nv, (dw * (q - q0)).ravel()
    products = []
    for order in ORDERS:
        a, b, c = (response(t, width, beta, order) for t in (x, y, z))
        products.append(np.outer(a, b) * c.reshape(shape))
    # New offsets between the scan's samples, permuted independently by axis.
    index = np.arange(64)
    fractions = [(4 * ((j * index + j) % 64) + 1) / 256 for j in (1, 7, 19)]
    a, b, c = (
        axis(t, sign * f, width, beta)
        for t, sign, f in zip((x, y, z), signs, fractions, strict=True)
    )
    err = np.abs(a[:, :, None] * b[:, None, :] * c.reshape(-1, nx, ny) - 1)
    corners = err[:, [0, 0, -1, -1], [0, -1, 0, -1]]
    return (
        dw,
        err.max(),
        corners.max(),
        np.min(abs(products[2])),
        *convergence(products),
    )


def main():
    print("# SPDX-License-Identifier: MIT")
    print("# NumPy", np.__version__)
    print("width beta/W train holdout 48-64 64-96 96-192")
    scores = {}
    results = {}
    for ratio in RATIOS:
        for width in WIDTHS:
            row = scan(width, ratio)
            results[width, ratio] = row
            print(width, ratio / 100, *(f"{x:.12e}" for x in row))
        scores[ratio] = max(results[10, ratio][0] / 1e-6, results[16, ratio][0] / 1e-12)
    winner = min(scores, key=scores.get)
    print("chosen beta/W", winner / 100, "training score", scores[winner])
    print(
        "width sigma nx ny cx cy su sv sw shift dw max corner minR 48-64 64-96 96-192"
    )
    for width, limit in ((10, 1e-7), (16, 1e-13)):
        row = results[width, winner]
        assert max(row[:2]) < limit and row[-1] <= 1e-11
        for sigma in (2, 2.5, 3.5):
            for shape, center, signs, shift in (
                ((24, 24), (0, 0), (1, 1, 1), False),
                ((18, 32), (0.026, -0.011), (-1, 1, -1), True),
                ((34, 14), (-0.017, 0.039), (1, -1, 1), False),
                ((26, 22), (0.013, 0.021), (-1, -1, -1), True),
            ):
                row = field(width, winner, sigma, shape, center, signs, shift)
                print(
                    width,
                    sigma,
                    *shape,
                    *center,
                    *signs,
                    int(shift),
                    *(f"{x:.12e}" for x in row),
                )
                assert row[1] < 3 * limit and row[3] >= 1e-10 and row[-1] <= 1e-11


if __name__ == "__main__":
    main()
