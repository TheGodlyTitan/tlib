from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import (
    datetime,
    UTC,
)

import pytest

from bot.cogs.achievements import AchievementsCogConfig
from api.achievements import (
    AchievementDefinition,
    AchievementEntry,
    AchievementBoard,
)

if TYPE_CHECKING:
    from typing import Any


# The extension shows a board the service already read, so this suite
# needs no database: `AchievementBoard` is a value, and the embed and
# the page are built from one. What the service puts in a board is
# `tests/api/achievements/test_service.py`.
#
# Discord is faked, as in every extension suite: it has no behaviour
# this extension depends on beyond a handful of attributes, and needs
# a gateway to build.


# ── Config ────────────────────────────────────────────────────────────────────

def build_config(**overrides: Any) -> AchievementsCogConfig:
    """
    Build an `AchievementsCogConfig`, overriding the fields a test
    names.

    The switch is the whole section. What the cog draws arrives as a
    board, and the definitions behind one are
    `AchievementsAPIConfig`.

    Parameters
    ----------
    **overrides : `Any`
        Field values merged over the defaults.

    Returns
    -------
    `AchievementsCogConfig`
        The validated config.
    """
    fields: dict[str, Any] = {"enabled": True}
    return AchievementsCogConfig.model_validate(fields | overrides)


# ── Boards ────────────────────────────────────────────────────────────────────

def build_definition(name: str, **overrides: Any) -> AchievementDefinition:
    """
    One definition, as the file writes it.

    Parameters
    ----------
    name : `str`
        The id, which the name and description are derived from.
    **overrides : `Any`
        Any other field on a definition.

    Returns
    -------
    `AchievementDefinition`
        The validated definition.
    """
    return AchievementDefinition.model_validate({
        "id":          name,
        "name":        name.replace("_", " ").title(),
        "description": f"Do the {name} thing",
        "group":       "draw",
        "difficulty":  "easy",
        "trigger": {
            "method":     "count_stat",
            "stat":       "draws_total",
            "comparison": "gte",
            "target":     100,
        },
    } | overrides)


def build_board(
    *names: str,
    earned: int = 0,
    group:  str = "draw",
) -> AchievementBoard:
    """
    A board of entries in one group, the first `earned` of them held.

    One group, because that is what a board of one feature's
    achievements is. A board spanning two is `merge_boards`.

    Parameters
    ----------
    *names : `str`
        The definition ids, in file order.
    earned : `int`
        How many of the leading entries the player holds.
    group : `str`
        The group every entry is listed under.

    Returns
    -------
    `AchievementBoard`
        The board.
    """
    when    = datetime(2026, 10, 17, tzinfo=UTC)
    entries = tuple(
        AchievementEntry(
            build_definition(name, group=group),
            when if position < earned else None,
        )
        for position, name in enumerate(names)
    )

    return AchievementBoard(
        entries = entries,
        earned  = earned,
        total   = len(entries),
    )


def merge_boards(*boards: AchievementBoard) -> AchievementBoard:
    """
    One board carrying every entry of several, in the order given.

    What the service returns once a second feature defines something:
    one board, several groups, counted across the lot.

    Parameters
    ----------
    *boards : `AchievementBoard`
        The boards to join, each of one group.

    Returns
    -------
    `AchievementBoard`
        The joined board.
    """
    entries = tuple(
        entry for board in boards for entry in board.entries
    )

    return AchievementBoard(
        entries = entries,
        earned  = sum(board.earned for board in boards),
        total   = sum(board.total for board in boards),
    )


# ── Discord Doubles ───────────────────────────────────────────────────────────

class FakeAvatar:
    """Stands in for `discord.Asset` — embeds only read `.url`."""

    def __init__(self, url: str) -> None:
        self.url = url


class FakeUser:
    """Stands in for `discord.User`."""

    def __init__(self, id: int, name: str = "Tester") -> None:
        self.id   = id
        self.name = name
        self.display_avatar = FakeAvatar(f"https://cdn.test/{id}.png")


class FakeIcons:
    """Stands in for `IconRegistry` — every lookup is a token."""

    def get_ui(self, key: str) -> str:
        return f":{key}:"

    def get_enum(self, member) -> str:
        return f":{member.name.lower()}:"

    def get(self, key: str) -> str:
        return f":{key}:"

    def get_currency(self, currency) -> str:
        return f":{currency.value}:"


class FakeBot:
    """Stands in for `BotClient`, carrying only what the cog reads."""

    def __init__(self) -> None:
        self.icons      = FakeIcons()
        self.cogs_added: list = []

    async def add_cog(self, cog) -> None:
        self.cogs_added.append(cog)


class FakeResponse:
    """Stands in for `InteractionResponse`. `show_page` only defers."""

    def __init__(self) -> None:
        self.deferred = False

    def is_done(self) -> bool:
        return self.deferred

    async def defer(self, **kwargs) -> None:
        self.deferred = True


class FakeInteraction:
    """
    Stands in for `discord.Interaction`, for the two things a redraw
    does to one.

    Smaller than the settings suite's, which also carries the reply
    sinks and the modal sink. Nothing here replies: a group change and
    a page turn both edit the message already on screen.

    Attributes
    ----------
    response : `FakeResponse`
        Whether it was deferred.
    sent : `list[dict]`
        One entry per redraw, each the embed and view it was given.
    """

    def __init__(self) -> None:
        self.response = FakeResponse()
        self.sent: list[dict] = []

    async def edit_original_response(self, **kwargs) -> None:
        self.sent.append(kwargs)
        return None


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def icons() -> FakeIcons:
    """A `FakeIcons` standing in for the registry."""
    return FakeIcons()


@pytest.fixture
def user() -> FakeUser:
    """The player reading their own page."""
    return FakeUser(700_001)


@pytest.fixture
def bot() -> FakeBot:
    """A `FakeBot` carrying the icon registry the cog reads."""
    return FakeBot()


@pytest.fixture
def config() -> AchievementsCogConfig:
    """An enabled config, which is the switch on."""
    return build_config()
