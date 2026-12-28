# SPDX-License-Identifier: MIT
"""Discriminate numerical conventions using independent single-cell observations."""

import numpy as np
from snel import _core


def observe(raw, bad, strict=False):
    t, n, channels = raw.shape
    out = raw.copy()
    used = np.full(t, -1, np.int32)
    flag = np.zeros(raw.shape, np.uint8)
    for index in bad:
        flag[index] = 1
    _core.cal_gain_apply_refant(
        t, n, 1, channels, out.view(np.float64), flag,
        np.zeros((n, 3)), [0], strict, used,
    )
    return out


def match(label, observed, **tests):
    def bits(values):
        return np.ascontiguousarray(values, np.complex128).view(np.uint64).reshape(-1, 2)

    print(label, observed.size, {
        key: int(np.all(bits(value) == bits(observed), axis=1).sum())
        for key, value in tests.items()
    })


def mul(u, v):
    return np.array([complex(a) * complex(b) for a, b in zip(u, v)])


def norm(v):
    m = np.hypot(v.real, v.imag)
    return v.real/m + 1j*(v.imag/m)


def divide(v, b):
    d = b.real*b.real + b.imag*b.imag
    z = mul(v, b.conj())
    return z.real/d + 1j*(z.imag/d)


def axes():
    # Signed zeros reveal whether an identity phase quotient is elided.
    axes = [complex(x, y) for x in [0., -0., 1., -1.] for y in [0., -0., 1., -1.]
            if bool(x) != bool(y)]
    targets = axes + [complex(x, y) for x in [0., -0.] for y in [0., -0.]]
    ref = np.repeat(axes, len(targets))
    test = np.tile(targets, len(axes))

    def quotient(v, z):
        # Keep the two components separate so that zero signs are observable.
        out = np.empty_like(v)
        d = z.real * z.real + z.imag * z.imag
        out.real = (v.real * z.real + v.imag * z.imag) / d
        out.imag = (v.imag * z.real - v.real * z.imag) / d
        return out

    raw = np.array([[ref, test], [ref, test]])
    measured = observe(raw, [])
    match("axes-first", measured[0, 1], direct=quotient(test, ref),
          ratio=quotient(test, quotient(ref, np.ones_like(ref))))
    match("axes-next", measured[1, 1], direct=quotient(test, ref),
          ratio=quotient(test, quotient(ref, measured[0, 0])))
    match("axes-failed", observe(raw, [(0, 0)], strict=True)[0].ravel(),
          unchanged=raw[0].ravel())
    one = np.ones_like(ref)
    for st in (False, True):
        first = observe(raw, [(0, slice(None))], strict=st)[1, 1]
        match("axes-gap-" + str(st), first, direct=quotient(test, ref),
              ratio=quotient(test, quotient(ref, one)))
        after_gap = observe(raw[[0, 1, 1]], [(1, slice(None))], strict=st)
        match("axes-resume-" + str(st), after_gap[2, 1], direct=quotient(test, ref),
              ratio=quotient(test, quotient(ref, after_gap[0, 0])))
    # One extra good channel keeps this antenna eligible at both times.
    probe = np.concatenate([raw, np.ones((2, 2, 1), complex)], axis=-1)
    for tag, prev in [("flag", ref), ("zero", 0j), ("tiny", 1e-10j)]:
        probe[0, 0, :-1] = prev
        bad = [(0, 0, slice(None, -1))] if tag == "flag" else []
        got = observe(probe, bad)[1, 1, :-1]
        match("axes-prev-" + tag, got, direct=quotient(test, ref),
              ratio=quotient(test, quotient(ref, one)))
    probe[0, 0, :-1] = ref
    missing = observe(probe, [(0, 0, slice(None, -1))])[0, 1, :-1]
    match("axes-now-flag", missing, direct=quotient(test, one), untouched=test)


def main():
    axes()
    rng = np.random.default_rng(275)
    shape = (3, 4, 257)
    raw = rng.normal(size=shape) + 1j * rng.normal(size=shape)
    raw[:, 2] = 1
    out = observe(raw, [(1, 0), (2, 0)])
    z = raw[0, 0].conj()
    mag = np.sqrt(z.real * z.real + z.imag * z.imag)
    q = norm(z)
    den = q.real*q.real + q.imag*q.imag
    for j in (0, 2, 3):
        u = mul(raw[0, j], q)
        match(f"first{j}", out[0, j], direct=divide(raw[0, j], q.conj()),
              conj=u, reciprocal=u.real*(1/den)+1j*(u.imag*(1/den)),
              scaled=divide(raw[0, j], z.conj() * (1/mag)))
    for label, bad in [("steady", []), ("strict", []), ("change", [(1, 0), (2, 0)]),
                       ("back", [(0, 0)])]:
        values = observe(raw, bad, strict=label == "strict")
        for t in (1, 2):
            a = int(label == "change" or (label == "back" and t == 1))
            b = raw[t, a]
            p = values[t-1, a]
            q = norm(b)
            u = norm(p)
            v = raw[t, 3]
            match(label + str(t), values[t, 3], now=divide(v, q),
                  two=mul(divide(v, q), u), before=divide(mul(v, u), q),
                  ratio=divide(v, divide(q, u)), phase=divide(v, mul(q, u.conj())),
                  diff=divide(v, norm(divide(b, p))), diff2=divide(v, norm(mul(b, p.conj()))),
                  rev=mul(v, divide(u, q)), two_div=divide(divide(v, q), u.conj()))
    print("hypot vs sqrt", int((mag != np.hypot(z.real, z.imag)).sum()))
    # A flagged component in each of two channels tests each side of a switch.
    partial = observe(raw, [(1, 0), (0, 1, 0), (1, 1, 1)])
    for c in range(2):
        prev = norm(partial[0, 1]) if c else np.ones(257, complex)
        curr = norm(raw[1, 1]) if not c else np.ones(257, complex)
        y = divide(raw[1, 3], divide(curr, prev))
        match(f"partial{c}", partial[1, 3, c:c+1], ratio=y[c:c+1])
    sample = np.array([3+4j, 1+2j, 2-3j, 0j, 1e-200j, 1e200j,
                       complex(np.nan, 1), complex(1, np.inf)])
    tiny = np.array([1e-8, 5e-8, 9.9e-8, 1e-7, 1.01e-7, 1.2e-7, 2e-7, 5e-7, 9.99e-7, 1e-6, 1.001e-6])
    tiny = np.r_[tiny, np.nextafter(2.0**-23, 0.0), 2.0**-23, np.nextafter(2.0**-23, 1.0)]
    stretched = raw[:1].copy()
    stretched[0, 0] *= 1e200
    expected = divide(stretched[0, 3], norm(stretched[0, 0]))
    match("large", observe(stretched, [])[0, 3], hypot=expected)
    for gain in (0.99 * 2.0**-23, 2.0**-23):
        # Both halves are below epsilon. The resulting modulus is not.
        ref = gain * (0.75 + 0.75j)
        print("diagonal", gain, observe(np.array([[[ref], [1+0j]]]), [])[0, 1, 0])
    print("threshold", 2.0**-23)
    print("tiny", observe(np.array([[1j*tiny, np.ones_like(tiny)]]), [])[0, 1].tolist())
    print("extremes", observe(np.array([[sample, np.ones_like(sample)]]), [])[0, 1].tolist())


if __name__ == "__main__":
    main()
