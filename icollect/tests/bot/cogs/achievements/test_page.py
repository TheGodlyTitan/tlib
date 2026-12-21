from __future__ import annotations
from typing import TYPE_CHECKING

from bot.embeds import AchievementsEmbed
from bot.ui import (
    AchievementGroupSelect,
    AchievementsPage,
    AchievementsView,
)

from api.achievements import AchievementBoard
from lib.enums import AchievementGroup

from .conftest import (
    FakeInteraction,
    merge_boards,
    build_board,
)

if TYPE_CHECKING:
    from .conftest import FakeIcons, FakeUser


def build_page(
    icons: FakeIcons,
    user:  FakeUser,
    board: AchievementBoard,
    page:  int = 0,
    group: AchievementGroup | None = None,
) -> AchievementsPage:
    """
    One page over a board, through the view that holds it.

    The real view, because a page reports its presses back to one and
    `build_items` reads a method off it.

    Parameters
    ----------
    icons : `FakeIcons`
        Stands in for the registry.
    user : `FakeUser`
        The player reading.
    board : `AchievementBoard`
        What they hold.
    page : `int`
        Zero-based page index.
    group : `AchievementGroup` | `None`
        The group on screen. None takes the group the view opens on,
        which is the board's first.

    Returns
    -------
    `AchievementsPage`
        The page.
    """
    view = AchievementsView(icons=icons, board=board, user=user)

    if group is None:
        group = next(iter(board.groups), None)

    return AchievementsPage(view, icons, board, user, group, page)


def build_mixed_board() -> AchievementBoard:
    """
    A board spanning two groups: three draw entries, then one economy.

    Returns
    -------
    `AchievementBoard`
        The board.
    """
    return merge_boards(
        build_board("tier_1", "tier_2", "tier_3", earned=1),
        build_board("spender_1", group="economy"),
    )


def group_select(page: AchievementsPage) -> AchievementGroupSelect | None:
    """
    The group select the page built, or None when it built none.

    Parameters
    ----------
    page : `AchievementsPage`
        The page to look at.

    Returns
    -------
    `AchievementGroupSelect` | `None`
        The select, or None.
    """
    return next(
        (
            item for item in page.build_items()
            if isinstance(item, AchievementGroupSelect)
        ),
        None,
    )


# ── The Embed ─────────────────────────────────────────────────────────────────

def test_the_embed_states_how_many_of_how_many(icons, user) -> None:
    board = build_board("tier_1", "tier_2", "tier_3", earned=1)

    embed = AchievementsEmbed(icons, board, user, board.entries)

    assert "`1` of `3`" in embed.description
    assert f"<@{user.id}>" in embed.description


def test_the_embed_marks_an_earned_entry_apart_from_an_unearned_one(
    icons,
    user,
) -> None:
    board = build_board("tier_1", "tier_2", earned=1)

    embed = AchievementsEmbed(icons, board, user, board.entries)

    assert ":medal:" in embed.description
    assert ":lock:"  in embed.description


def test_the_embed_keeps_the_hint_on_an_unearned_entry(icons, user) -> None:
    # The description is the hint, and withholding it would leave a
    # player nothing to aim at.
    board = build_board("tier_1")

    embed = AchievementsEmbed(icons, board, user, board.entries)

    assert "Do the tier_1 thing" in embed.description


def test_the_embed_says_so_when_nothing_is_defined(icons, user) -> None:
    embed = AchievementsEmbed(icons, AchievementBoard(), user, ())

    assert "Nothing defined yet" in embed.description


# ── Paging ────────────────────────────────────────────────────────────────────

def test_a_board_within_one_page_carries_no_controls(icons, user) -> None:
    # A disabled pair of arrows around "Page 1/1" is three components
    # of pure noise.
    page = build_page(icons, user, build_board("tier_1", "tier_2"))

    assert page.build_items() == []


def test_a_board_past_one_page_is_paginated(icons, user) -> None:
    names = [f"tier_{index}" for index in range(20)]
    page  = build_page(icons, user, build_board(*names))

    assert page.total_pages      == 3
    assert len(page.get_page_rows()) == 8
    assert len(page.build_items())   == 3


def test_a_later_page_shows_the_entries_after_the_first(icons, user) -> None:
    names = [f"tier_{index}" for index in range(20)]
    board = build_board(*names)

    rows = build_page(icons, user, board, page=1).get_page_rows()

    assert [entry.definition.id for entry in rows] == names[8:16]


def test_the_total_stays_the_whole_board_on_every_page(icons, user) -> None:
    # The figure in the heading is the player's standing, not what
    # this page happens to show, so a page turn moves it nowhere.
    names = [f"tier_{index}" for index in range(20)]
    board = build_board(*names, earned=3)

    embed = build_page(icons, user, board, page=2).build_embed()

    assert "`3` of `20`" in embed.description


# ── Groups ────────────────────────────────────────────────────────────────────

def test_a_board_with_one_group_carries_no_group_select(icons, user) -> None:
    # A control whose only option is the group you are on does nothing,
    # which is every board today: all 56 definitions are draw.
    page = build_page(icons, user, build_board("tier_1", "tier_2"))

    assert group_select(page) is None


def test_a_board_with_two_groups_offers_both_in_file_order(
    icons,
    user,
) -> None:
    select = group_select(build_page(icons, user, build_mixed_board()))

    assert [option.value for option in select.options] == ["draw", "economy"]


def test_the_group_on_screen_is_the_selected_option(icons, user) -> None:
    # Marked `default` so the select reads as where you are rather
    # than only as where you could go.
    select = group_select(build_page(icons, user, build_mixed_board()))
    chosen = [option.value for option in select.options if option.default]

    assert chosen == ["draw"]


def test_the_page_opens_on_the_first_group_the_file_defines(
    icons,
    user,
) -> None:
    page = build_page(icons, user, build_mixed_board())

    assert [entry.definition.id for entry in page.get_rows()] == [
        "tier_1",
        "tier_2",
        "tier_3",
    ]


def test_a_group_shows_only_its_own_rows(icons, user) -> None:
    page = build_page(
        icons,
        user,
        build_mixed_board(),
        group = AchievementGroup.ECONOMY,
    )

    assert [entry.definition.id for entry in page.get_rows()] == ["spender_1"]


def test_the_standing_is_the_group_on_screen(icons, user) -> None:
    # The rows below are one group's, so the figures above them are
    # that group's and not the file's.
    page = build_page(
        icons,
        user,
        build_mixed_board(),
        group = AchievementGroup.ECONOMY,
    )

    assert "`0` of `1`" in page.build_embed().description


async def test_changing_group_goes_back_to_the_first_page(
    icons,
    user,
) -> None:
    # Page 3 of a twenty-entry group is past the end of a one-entry
    # one, and a player picking a group did not ask to skip its rows.
    board = merge_boards(
        build_board(*(f"tier_{index}" for index in range(20))),
        build_board("spender_1", group="economy"),
    )
    view = AchievementsView(icons=icons, board=board, user=user)

    await view.set_page(FakeInteraction(), 2)
    await view.set_group(FakeInteraction(), AchievementGroup.ECONOMY)

    rows = view._current_page().get_page_rows()

    assert [entry.definition.id for entry in rows] == ["spender_1"]


# ── Labels ────────────────────────────────────────────────────────────────────

def test_the_heading_names_the_group_it_is_showing(icons, user) -> None:
    description = build_page(
        icons,
        user,
        build_board("tier_1"),
    ).build_embed().description

    assert ":draw:" in description
    assert "**Group:** Draw" in description


def test_a_row_carries_its_difficulty(icons, user) -> None:
    board = build_board("tier_1")

    embed = AchievementsEmbed(
        icons,
        board,
        user,
        board.entries,
        AchievementGroup.DRAW,
    )

    assert ":easy:" in embed.description


def test_an_empty_board_names_no_group(icons, user) -> None:
    # No group on screen, because there is nothing on screen.
    embed = AchievementsEmbed(icons, AchievementBoard(), user, ())

    assert "**Group:**" not in embed.description
