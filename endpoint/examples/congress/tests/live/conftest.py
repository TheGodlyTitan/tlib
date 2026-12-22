"""Supplies the Congress.gov key, and removes keys from every report."""
from __future__ import annotations

from live_keys import (
    pytest_runtest_makereport as pytest_runtest_makereport,
    key_or_skip,
)
import pytest


@pytest.fixture(scope="session")
def congress_key() -> str:
    return key_or_skip("CONGRESS_API_KEY")
