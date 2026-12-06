"""Root pytest configuration: preserve exit code cleanly on Python 3.14+ C-extension teardown."""

from __future__ import annotations

import os
import sys


def pytest_sessionfinish(session, exitstatus: int) -> None:
    session.config._saved_exitstatus = exitstatus


def pytest_unconfigure(config) -> None:
    if sys.version_info >= (3, 14):
        code = int(getattr(config, "_saved_exitstatus", 0))
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(code)
