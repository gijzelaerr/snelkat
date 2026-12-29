# SPDX-License-Identifier: MIT
"""Run only the specified local scripts. Suppress all traceback and source output."""

import os
import runpy
import sys
from pathlib import Path

try:
    root = Path(__file__).resolve().parent
    sys.path.insert(0, str(root))

    sys.argv.pop(0)
    if sys.argv[0] == "pytest":
        import pytest

        os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
        code = pytest.main(
            ["--tb=no", "--disable-warnings", "-p", "no:cacheprovider", *sys.argv[1:]]
        )
    else:
        runpy.run_path(sys.argv[0], run_name="__main__")
        code = 0
except BaseException as exc:  # noqa: BLE001 - the clean-room runner must hide every traceback
    print(type(exc).__name__, str(exc))
    code = 1
sys.exit(code)
