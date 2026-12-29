# SPDX-License-Identifier: MIT
"""Public model selector used by callers. Separately check actual constructors."""


def attempt(tag, fn, *args, **kw):
    try:
        print(tag, fn(*args, **kw))
    except Exception as exc:
        print(tag, type(exc).__name__, str(exc))


def main():
    from snel.meerkat import katbeam_model

    for band in (None, "L", "UHF", "S", "X", "l", "uhf", ""):
        attempt(("explicit", band), katbeam_model, band)
    for pair in (
        (544, 1088),
        (543.999, 1088),
        (550, 1050),
        (580, 1080),
        (900, 1000),
        (850, 1000),
        (856, 1712),
        (856, 1712.001),
        (1750, 3500),
        (900, 1650),
        (600, 1300),
        (1750, 3400),
        (100, 400),
        (1050, 550),
        (),
    ):
        freq = [f * 1e6 for f in pair]
        attempt(pair, katbeam_model, chan_freq=freq)
    attempt("override", katbeam_model, "UHF", [900e6, 1650e6])


if __name__ == "__main__":
    try:
        main()
    except BaseException as exc:
        print(type(exc).__name__, str(exc))
        raise SystemExit(1) from None
