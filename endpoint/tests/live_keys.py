"""Supplies the keys the live checks need, and keeps them out of reports.

Shared by each ``examples/<name>/tests/live/conftest.py``. Those checks reach
real services, so neither a plain ``pytest`` nor CI collects them.
``docs/guides/testing.md`` says how to run them.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from pathlib import Path
import os
import re

import pytest

if TYPE_CHECKING:
    from collections.abc import Generator
    from pytest import TestReport


__all__ = (
    "pytest_runtest_makereport",
    "key_or_skip",
    "find_key",
    "KEY_NAMES",
    "redact",
)


KEY_NAMES = ("CONGRESS_API_KEY", "FRED_API_KEY", "STRIPE_API_KEY")
"""The only names read. Any other line of the file is discarded."""

ENV_FILE = Path(__file__).parents[2] / ".env"
"""The workspace's own file, which Git ignores."""


def read_keys() -> dict[str, str]:
    """Return the keys that are set, the environment winning over the file."""
    found: dict[str, str] = {}
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            name, _, value = line.partition("=")
            name = name.strip().removeprefix("export ").strip()
            if name in KEY_NAMES:
                found[name] = value.strip().strip("'\"")
    found.update({
        name: os.environ[name] for name in KEY_NAMES if os.environ.get(name)
    })
    return {name: value for name, value in found.items() if value}


def find_key(name: str) -> str | None:
    """Return one key, or `None` where it is not set."""
    return read_keys().get(name)


def redact(text: str) -> str:
    """Return `text` without any key, or any ``api_key`` in a URL."""
    for value in read_keys().values():
        text = text.replace(value, "[key]")
    return re.sub(r"(api_key=)[^&\s'\"]+", r"\1[key]", text)


def key_or_skip(name: str) -> str:
    """Return one key, skipping the test where it is not set."""
    key = find_key(name)
    if key is None:
        pytest.skip(f"{name} is not set")
    return key


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport() -> Generator[None, TestReport, TestReport]:
    """Remove keys from a failure and from anything a test logged.

    A ``conftest.py`` that imports this applies it to its own directory.
    """
    report = yield
    if report.failed:
        report.longrepr = redact(str(report.longrepr))
    report.sections = [(name, redact(text)) for name, text in report.sections]
    return report
