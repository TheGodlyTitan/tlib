"""
`register_core_domains` and the real `config/icons/enums.yml` agreeing with
each other: a section nobody registers, and a registration pointing at no
section, are both silent at runtime.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from pathlib import Path

import pytest
import yaml

from bot.icons.domains import register_core_domains
from lib.enums import CopyGrade

if TYPE_CHECKING:
    from enum import Enum
    from typing import Literal


ROOT  = Path(__file__).resolve().parents[2]
ICONS = ROOT / "config" / "icons"


# ── Doubles ───────────────────────────────────────────────────────────────────

# `IconRegistry` is the real collaborator here, and it is not built:
# loading one fetches a live Discord application's emojis. What this
# module pins is what `register_core_domains` *records*, which is the
# half of the registry that needs no gateway. Loading itself is pinned
# by `test_icons.py` against a domain of its own.

class FakeRegistry:
    """Records `register()` calls, in place of `IconRegistry`."""

    def __init__(self) -> None:
        self.sections: dict[str, type[Enum]] = {}

    def register(
        self,
        enum_cls: type[Enum],
        *,
        path:     Path,
        section:  str | None = None,
        coverage: Literal["exhaustive", "opt_in"] = "exhaustive",
    ) -> None:
        assert section is not None, f"{enum_cls.__name__} registered no section"
        self.sections[section] = enum_cls


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def registered() -> dict[str, type[Enum]]:
    """Every core domain, keyed by the `enums.yml` section it reads."""
    registry = FakeRegistry()
    register_core_domains(registry, ICONS)
    return registry.sections


@pytest.fixture
def configured() -> dict[str, dict]:
    """`config/icons/enums.yml` as it ships."""
    with (ICONS / "enums.yml").open(encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


# ── Both sides of the wiring ──────────────────────────────────────────────────

def test_every_configured_enum_section_is_registered(
    registered: dict[str, type[Enum]],
    configured: dict[str, dict],
) -> None:
    """
    Art configured against no registration renders as the fallback and
    says nothing about it.

    `copy_grade` shipped fourteen live emoji IDs with no registration
    behind them, so every grade drew the fallback while the section sat
    there looking wired up. `IconRegistry.get_enum` logs a warning for
    an unregistered domain, which nobody reads.
    """
    assert set(configured) - set(registered) == set()


def test_every_registered_domain_has_a_configured_section(
    registered: dict[str, type[Enum]],
    configured: dict[str, dict],
) -> None:
    assert set(registered) - set(configured) == set()


# ── Copy grades ───────────────────────────────────────────────────────────────

def test_copy_grade_is_registered_against_its_own_section(
    registered: dict[str, type[Enum]],
) -> None:
    assert registered.get("copy_grade") is CopyGrade


def test_every_copy_grade_has_art_configured(
    configured: dict[str, dict],
) -> None:
    section = configured["copy_grade"]
    missing = [
        member.name for member in CopyGrade
        if not section.get(member.name.lower())
    ]

    assert missing == []
