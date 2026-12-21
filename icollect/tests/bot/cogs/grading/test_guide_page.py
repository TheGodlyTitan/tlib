from __future__ import annotations
from typing import TYPE_CHECKING
import re

import pytest

from bot.embeds import GradingGuideEmbed
from bot.ui import (
    GradingGuidePage,
    GradingHomePage,
    GradingScreen,
    GradingView,
)
from bot.ui.buttons import BackButton
from lib.enums import CopyGrade

from .conftest import FakeIcons

if TYPE_CHECKING:
    from typing import Awaitable, Callable
    from discord import Embed
    from database.models import CardCopy
    from api.grading import GradingBoard, GradingService
    from .conftest import (
        FakeInteraction,
        FakeBot,
    )


type LoadBoard = Callable[[int], Awaitable[GradingBoard]]
type MakeOwned = Callable[..., Awaitable[CardCopy]]


# A digit run, with an optional decimal part. Used to read every number
# the guide prints: the thirteen tier values are the only ones allowed
# on it, and a weight wired in from `GradingAPIConfig.grades` would show
# up here as a fourteenth.
NUMBER = re.compile(r"\d+(?:\.\d+)?")

TIERS = [grade for grade in CopyGrade if grade is not CopyGrade.UNGRADED]


@pytest.fixture
def embed() -> GradingGuideEmbed:
    """The guide as rendered, over placeholder icons."""
    return GradingGuideEmbed(FakeIcons())


def build_view(
    bot:       FakeBot,
    player_id: int,
    board:     GradingBoard,
) -> GradingView:
    """A view over a board, as the cog would open one."""
    return GradingView(player_id, bot.icons, bot.api.grading, board)


def columns(embed: Embed) -> list[list[str]]:
    """The two tier columns, each as its rows in render order."""
    return [
        field.value.removeprefix(">>> ").splitlines()
        for field in embed.fields
    ]


def rows(embed: Embed) -> list[str]:
    """Every tier row, left column then right, in render order."""
    return [row for column in columns(embed) for row in column]


def full_text(embed: Embed) -> str:
    """The description and both fields, as one string."""
    parts = [embed.description]

    for field in embed.fields:
        parts += [field.name, field.value]

    return "\n".join(parts)


# ── The Scale ─────────────────────────────────────────────────────────────────
#
# The rows come off `CopyGrade` rather than a list written here, which
# is what stops the page from becoming a second statement of the tier
# order. Every assertion below iterates the enum for the same reason: a
# tier added to it fails these tests rather than passing with thirteen.


def test_the_scale_lists_every_grade_a_card_can_receive(
    embed: GradingGuideEmbed,
) -> None:
    assert len(rows(embed)) == len(CopyGrade) - 1


def test_the_scale_leaves_out_the_ungraded_tier(
    embed: GradingGuideEmbed,
) -> None:
    # Not an outcome a card can receive: `copies.grade` carries a CHECK
    # rejecting its value of zero.
    assert CopyGrade.UNGRADED.short not in full_text(embed)
    assert "Ungraded" not in full_text(embed)


def test_every_row_carries_its_label_and_its_short_code(
    embed: GradingGuideEmbed,
) -> None:
    for grade, line in zip(TIERS, rows(embed), strict=True):
        assert grade.label in line
        assert grade.short in line


def test_the_scale_runs_from_poor_up_to_pristine(
    embed: GradingGuideEmbed,
) -> None:
    printed = [f"{grade.value:.1f}" for grade in TIERS]

    assert CopyGrade.POOR.label     in rows(embed)[0]
    assert CopyGrade.PRISTINE.label in rows(embed)[-1]
    assert [line.split("`")[-2] for line in rows(embed)] == printed


def test_the_scale_is_two_columns_split_down_the_middle(
    embed: GradingGuideEmbed,
) -> None:
    """
    Side by side, which is what `inline` buys.

    The split is derived from the enum rather than written out, so a
    fourteenth tier widens a column instead of falling off the page.
    """
    left, right = columns(embed)

    assert all(field.inline for field in embed.fields)
    assert len(left)  == 7
    assert len(right) == 6
    assert CopyGrade.NEAR_EXCELLENT.label in left[-1]
    assert CopyGrade.EXCELLENT.label      in right[0]


def test_the_description_carries_the_rules_including_cancelling(
    embed: GradingGuideEmbed,
) -> None:
    # A player reads this before they pay, not after, so it sits with
    # the other four rules rather than in a field under the scale.
    assert "not refunded" in embed.description


def test_the_guide_prints_no_number_but_the_tier_values(
    embed: GradingGuideEmbed,
) -> None:
    """
    The one constraint the notes put on this page twice.

    A blunt check, and the one that catches a future edit wiring
    `GradingAPIConfig.grades` into the page: a weight, a percentage or
    an average would all arrive as a number the scale does not carry.
    """
    printed = set(NUMBER.findall(full_text(embed)))

    assert printed == {f"{grade.value:.1f}" for grade in TIERS}


# ── Navigation ────────────────────────────────────────────────────────────────

async def test_the_guide_screen_resolves_the_guide_page(
    bot:        FakeBot,
    registered: int,
    load_board: LoadBoard,
) -> None:
    view = build_view(bot, registered, await load_board(registered))
    view._screen = GradingScreen.GUIDE

    assert isinstance(view._current_page(), GradingGuidePage)


async def test_the_guide_page_offers_one_way_back(
    bot:        FakeBot,
    registered: int,
    load_board: LoadBoard,
) -> None:
    view  = build_view(bot, registered, await load_board(registered))
    items = GradingGuidePage(view, bot.icons).build_items()

    assert len(items) == 1
    assert isinstance(items[0], BackButton)
    assert items[0]._on_click == view.go_home


async def test_the_home_page_carries_the_guide_button(
    bot:        FakeBot,
    registered: int,
    load_board: LoadBoard,
) -> None:
    board = await load_board(registered)
    view  = build_view(bot, registered, board)
    page  = GradingHomePage(view, bot.icons, board)

    guide = [
        item for item in page.build_items()
        if getattr(item, "label", None) == "Guide"
    ]

    assert len(guide) == 1
    assert guide[0]._on_click == view.go_guide


async def test_opening_the_guide_moves_nothing_but_the_screen(
    bot:         FakeBot,
    interaction: FakeInteraction,
    service:     GradingService,
    registered:  int,
    make_owned:  MakeOwned,
    load_board:  LoadBoard,
) -> None:
    """
    Asserted on the board's identity rather than on what it reports.

    `_load` replaces the object when `_stale` is set and leaves it
    alone otherwise, so the same instance surviving the round trip is
    the whole of the claim: the player comes back to the countdown
    they left, one Refresh behind reality, the same as before they
    pressed.
    """
    copy = await make_owned(registered)
    await service.submit(registered, copy.tag)

    board = await load_board(registered)
    view  = build_view(bot, registered, board)

    await view.go_guide(interaction)

    assert view._screen is GradingScreen.GUIDE
    assert view._board  is board
    assert view._stale  is False

    await view.go_home(interaction)

    assert view._screen is GradingScreen.HOME
    assert view._board  is board
    assert view._stale  is False
