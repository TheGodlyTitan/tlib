"""Supplies the Stripe key, and removes keys from every report."""
from __future__ import annotations

from live_keys import (
    pytest_runtest_makereport as pytest_runtest_makereport,
    key_or_skip,
)
import pytest


TEST_PREFIXES = ("sk_test_", "rk_test_")


@pytest.fixture(scope="session")
def stripe_key() -> str:
    key = key_or_skip("STRIPE_API_KEY")
    if not key.startswith(TEST_PREFIXES):
        pytest.skip("STRIPE_API_KEY is not a test-mode key")
    return key
