"""Supplies each API's key, and removes keys from every report.

These checks reach real services, so neither a plain ``pytest`` nor CI
collects them. ``docs/guides/testing.md`` says how to run them.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from keys import (
    find_key,
    redact,
)
import pytest

if TYPE_CHECKING:
    from collections.abc import Generator
    from pytest import TestReport


TEST_PREFIXES = ("sk_test_", "rk_test_")


def key_or_skip(name: str) -> str:
    """Return one key, skipping the test where it is not set."""
    key = find_key(name)
    if key is None:
        pytest.skip(f"{name} is not set")
    return key


@pytest.fixture(scope="session")
def congress_key() -> str:
    return key_or_skip("CONGRESS_API_KEY")


@pytest.fixture(scope="session")
def fred_key() -> str:
    return key_or_skip("FRED_API_KEY")


@pytest.fixture(scope="session")
def stripe_key() -> str:
    key = key_or_skip("STRIPE_API_KEY")
    if not key.startswith(TEST_PREFIXES):
        pytest.skip("STRIPE_API_KEY is not a test-mode key")
    return key


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport() -> Generator[None, TestReport, TestReport]:
    """Remove keys from a failure and from anything a test logged."""
    report = yield
    if report.failed:
        report.longrepr = redact(str(report.longrepr))
    report.sections = [(name, redact(text)) for name, text in report.sections]
    return report
