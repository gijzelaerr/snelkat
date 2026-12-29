# SPDX-License-Identifier: MIT
"""Use unittest without traceback rendering in the isolated wheel environment."""

import unittest


class QuietResult(unittest.TextTestResult):
    def _exc_info_to_string(self, err, test):
        return f"{err[0].__name__}: {err[1]}"


suite = unittest.defaultTestLoader.discover(".", pattern="test_*.py")
result = unittest.TextTestRunner(resultclass=QuietResult, verbosity=2).run(suite)
if not result.wasSuccessful():
    raise AssertionError("test failure")
