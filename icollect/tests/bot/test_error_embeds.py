"""
The shared layout every fixed-wording refusal is built from.

`ErrorEmbed` is declarative: thirteen subclasses state four strings and an
icon name and inherit the rest, so a mistake in the base is a mistake in
all thirteen and a mistake in a subclass is a string nothing else reads.
Both are invisible until a player hits that refusal, which is why the
icon-name case below reads the real `ui.yml` rather than a double: a
registry that answers every key would pass a typo straight through.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from pathlib import Path

import discord
import pytest
import yaml

from bot.embeds.errors import (
    RegistrationClosedEmbed,
    DeletionCancelledEmbed,
    UnexpectedErrorEmbed,
    PoolUnavailableEmbed,
    RateLimitedEmbed,
    ComingSoonEmbed,
    ErrorEmbed,
)

if TYPE_CHECKING:
    from typing import Iterable


UI_ICONS = Path(__file__).parents[2] / "config" / "icons" / "ui.yml"

# Every subclass, and whatever it needs beyond `icons` to build.
REFUSALS: dict[type[ErrorEmbed], dict[str, object]] = {
    cls: {"retry_after": 3.25} if cls is RateLimitedEmbed else {}
    for cls in ErrorEmbed.__subclasses__()
}


# ── Doubles ───────────────────────────────────────────────────────────────────

class FakeIconRegistry:
    """Stands in for `IconRegistry` — the embeds only stringify a lookup."""

    def __init__(self) -> None:
        self.requested: list[str] = []

    def get_ui(self, key: str) -> str:
        self.requested.append(key)
        return f":{key}:"


@pytest.fixture
def icons() -> FakeIconRegistry:
    return FakeIconRegistry()


@pytest.fixture
def ui_icon_names() -> Iterable[str]:
    return yaml.safe_load(UI_ICONS.read_text(encoding="utf-8")).keys()


# ── The base layout ───────────────────────────────────────────────────────────

def test_a_refusal_renders_its_heading_lead_and_message(icons) -> None:
    embed = ComingSoonEmbed(icons)

    assert embed.description == (
        "**```Coming Soon```**\n"
        "> - :clock_alert:  **Sorry!** "
        "*This feature is unavailable at this time.*"
    )


def test_a_refusal_without_a_note_renders_no_subtext_line(icons) -> None:
    assert "-#" not in ComingSoonEmbed(icons).description


def test_a_refusal_with_a_note_renders_it_as_subtext(icons) -> None:
    description = RegistrationClosedEmbed(icons).description

    assert description.endswith("\n> -# Please check back later!")


def test_a_refusal_is_red_unless_it_overrides_the_colour(icons) -> None:
    assert ComingSoonEmbed(icons).color == discord.Color.red()
    assert PoolUnavailableEmbed(icons).color == discord.Color.orange()
    assert DeletionCancelledEmbed(icons).color == discord.Color.orange()


# ── The two that take more than icons ─────────────────────────────────────────

def test_rate_limited_substitutes_the_delay_into_its_message(icons) -> None:
    assert "`3.2s`" in RateLimitedEmbed(icons, 3.25).description


def test_an_unexpected_error_renders_an_override_in_place_of_its_own(
    icons,
) -> None:
    embed = UnexpectedErrorEmbed(icons, "The draw was cancelled.")

    assert "*The draw was cancelled.*" in embed.description
    assert "unexpected error occurred" not in embed.description


def test_an_unexpected_error_falls_back_to_its_declared_message(icons) -> None:
    # The override is per-instance. Assigning it to the class would make
    # one caller's wording the wording every later caller gets.
    UnexpectedErrorEmbed(icons, "The draw was cancelled.")

    assert "unexpected error occurred" in UnexpectedErrorEmbed(icons).description


# ── Every subclass ────────────────────────────────────────────────────────────

def test_every_refusal_was_collected() -> None:
    # The parametrised cases below are generated from `__subclasses__`, so
    # an import that stopped reaching `errors.py` would pass them all by
    # never running one.
    assert len(REFUSALS) == 13, sorted(c.__name__ for c in REFUSALS)


@pytest.mark.parametrize(
    ("refusal", "extra"),
    REFUSALS.items(),
    ids=lambda value: value.__name__ if isinstance(value, type) else "",
)
def test_every_refusal_renders_its_icon_heading_and_message(
    refusal: type[ErrorEmbed],
    extra:   dict[str, object],
    icons:   FakeIconRegistry,
) -> None:
    embed = refusal(icons, **extra)

    assert icons.requested == [refusal.icon]
    assert f":{refusal.icon}:" in embed.description
    assert f"```{refusal.heading}```" in embed.description
    assert refusal.lead in embed.description
    assert embed.timestamp is not None


@pytest.mark.parametrize(
    ("refusal", "extra"),
    REFUSALS.items(),
    ids=lambda value: value.__name__ if isinstance(value, type) else "",
)
def test_every_refusal_names_an_icon_that_ui_yml_defines(
    refusal:       type[ErrorEmbed],
    extra:         dict[str, object],
    ui_icon_names: Iterable[str],
) -> None:
    assert refusal.icon in ui_icon_names
