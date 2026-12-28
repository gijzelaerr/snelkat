# SPDX-License-Identifier: MIT
"""The old name of `snel.snelclean`: the command `gemclean` and
`python -m snel.gemclean` run SnelClean, after one line on stderr. Options,
output and exit codes are those of `snelclean`. Without `-name` the files are
`gemclean-*`, as they were, for reading (`-predict`) and for writing."""

import sys

from snel import _core, legacy, snelclean


def main(argv=None):
    """`snel.snelclean.main`, after the notice."""
    print(
        f"{legacy.OLD_IMAGER} is now {legacy.IMAGER}; the old name stops working "
        f"in {legacy.IMAGER_UNTIL}",
        file=sys.stderr,
        flush=True,
    )
    args = sys.argv[1:] if argv is None else [str(a) for a in argv]
    # None: SnelClean prints its usage or refuses the options, whatever the name.
    if _core.snelclean_gives_name(args) is False:
        args = ["-name", legacy.OLD_IMAGER, *args]
    return snelclean.main(args)


if __name__ == "__main__":
    sys.exit(main())
