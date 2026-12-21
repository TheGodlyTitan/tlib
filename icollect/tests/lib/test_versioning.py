from __future__ import annotations
from pathlib import Path
import re

import pytest

from lib.versioning import (
    project_versions,
    Version,
)


ROOT = Path(__file__).resolve().parents[2]

# A `__version__ = "..."` assignment at the top level of a module.
_DECLARED = re.compile(r'^__version__\s*=\s*"([^"]*)"', re.M)


# ── Parsing ───────────────────────────────────────────────────────────────────

def test_a_version_string_round_trips_through_the_parser() -> None:
    assert str(Version.from_str("2.10.3")) == "2.10.3"


def test_a_version_compares_against_a_plain_tuple() -> None:
    # `icollect.version_info` stands in for `sys.version_info`, which a
    # caller compares and unpacks as the tuple it is.
    assert Version.from_str("1.4.0") > (1, 3, 9)
    assert tuple(Version.from_str("1.4.0")) == (1, 4, 0)


@pytest.mark.parametrize("value", ["1.2", "1.2.3.4", "1.2.x", "", "2"])
def test_a_malformed_version_string_is_rejected(value: str) -> None:
    with pytest.raises(ValueError):
        Version.from_str(value)


# ── The Scan ──────────────────────────────────────────────────────────────────

def test_the_scan_reports_the_package_and_not_its_dependencies() -> None:
    versions = project_versions()

    assert "icollect" in versions
    assert "sqlalchemy" not in versions


def test_every_version_declared_in_the_package_parses() -> None:
    # `bot/embeds` declared "3.2", which the boot banner would have
    # raised on at the end of setup_hook. Read off disk rather than out
    # of sys.modules: the module that breaks it is the one this suite
    # happened not to import.
    offenders = [
        (path.relative_to(ROOT).as_posix(), declared)
        for path in (ROOT / "icollect").rglob("*.py")
        for declared in _DECLARED.findall(path.read_text(encoding="utf-8"))
        if not _parses(declared)
    ]

    assert offenders == []


def _parses(value: str) -> bool:
    """Whether `Version.from_str` accepts a declared version string."""
    try:
        Version.from_str(value)
    except ValueError:
        return False
    return True
