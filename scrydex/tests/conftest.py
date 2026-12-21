"""Session options shared by offline and live runs.

Notes
-----
``tests/README.md`` describes the offline boundary and live request costs.
"""
from __future__ import annotations

import pytest


# The offline ledger checks need nested pytest sessions.
pytest_plugins = ("pytester",)


CREDITS = "--credits"

REFRESH = "--refresh-payloads"


def pytest_addoption(parser: pytest.Parser) -> None:
    """Register the integration credit cap and payload refresh options."""
    # Options must be available before pytest collects integration tests.
    parser.addoption(
        CREDITS,
        type    = int,
        default = None,
        metavar = "N",
        help    = (
            "Cap the integration session at N credits. The declarations "
            "are added up at collection, so a session that would spend "
            "more is refused before a single request is sent."
        ),
    )
    parser.addoption(
        REFRESH,
        action  = "store_true",
        default = False,
        help    = (
            "Re-fetch the recorded payloads in tests/support/payloads/ "
            "and overwrite them. The one expensive mode: it asserts "
            "nothing, and the `git diff` it leaves behind is the drift "
            "report. See tests/README.md."
        ),
    )
