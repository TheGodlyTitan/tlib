from __future__ import annotations
from typing import TYPE_CHECKING

from bot.embeds import GradingBoardEmbed
from bot.ui import (
    GradingHomePage,
    GradingView,
)
from bot.ui.selects.grading import (
    GradingSlotSelect,
    SlotAction,
)

if TYPE_CHECKING:
    from typing import Awaitable, Callable
    from database.models import CardCopy
    from api.grading import GradingBoard, GradingService
    from .conftest import FakeBot, FakeIcons


type MakeOwned = Callable[..., Awaitable[CardCopy]]


def build_view(bot: FakeBot, board: GradingBoard) -> GradingView:
    """A view over a board, as the cog would open one."""
    return GradingView(910_001, bot.icons, bot.api.grading, board)


def select_of(page: GradingHomePage) -> GradingSlotSelect:
    """The one select the home page builds."""
    items = page.build_items()
    found = [item for item in items if isinstance(item, GradingSlotSelect)]
    assert len(found) == 1, f"expected one select, got {len(found)}"
    return found[0]


# ── The Select's Option Labels ────────────────────────────────────────────────
#
# The notes' rule is that option `n` acts on slot `n`, and what the
# option *does* is read off that slot's state. These are the three
# states and the three labels, which is the whole of that rule.


async def test_an_empty_slot_offers_to_add_a_card(
    bot:        FakeBot,
    registered: int,
    load_board: Callable[[int], Awaitable[GradingBoard]],
) -> None:
    board = await load_board(registered)
    page  = GradingHomePage(build_view(bot, board), bot.icons, board)

    labels = [option.label for option in select_of(page).options]

    assert labels == [
        "Slot 1 — Add Card",
        "Slot 2 — Add Card",
        "Slot 3 — Add Card",
    ]


async def test_a_running_slot_offers_to_cancel_it(
    bot:        FakeBot,
    service:    GradingService,
    registered: int,
    make_owned: MakeOwned,
    load_board: Callable[[int], Awaitable[GradingBoard]],
) -> None:
    copy = await make_owned(registered)
    await service.submit(registered, copy.tag)

    board = await load_board(registered)
    page  = GradingHomePage(build_view(bot, board), bot.icons, board)

    labels = [option.label for option in select_of(page).options]

    assert labels[0] == "Slot 1 — Cancel Card"
    assert labels[1] == "Slot 2 — Add Card"


async def test_a_finished_slot_offers_to_claim_it(
    bot:        FakeBot,
    service:    GradingService,
    registered: int,
    make_owned: MakeOwned,
    finish:     Callable[..., Awaitable[None]],
    load_board: Callable[[int], Awaitable[GradingBoard]],
) -> None:
    copy = await make_owned(registered)
    slot = await service.submit(registered, copy.tag)
    await finish(registered, slot.submission.id)

    board = await load_board(registered)
    page  = GradingHomePage(build_view(bot, board), bot.icons, board)

    labels = [option.label for option in select_of(page).options]

    assert labels[0] == "Slot 1 — Claim Card"


async def test_the_select_names_the_card_behind_each_slot(
    bot:        FakeBot,
    service:    GradingService,
    registered: int,
    make_owned: MakeOwned,
    load_board: Callable[[int], Awaitable[GradingBoard]],
) -> None:
    copy = await make_owned(registered, "holo")
    await service.submit(registered, copy.tag)

    board = await load_board(registered)
    page  = GradingHomePage(build_view(bot, board), bot.icons, board)

    first = select_of(page).options[0]

    assert "Charizard" in first.description
    assert copy.tag in first.description


async def test_the_select_offers_one_option_per_configured_slot(
    bot:        FakeBot,
    service:    GradingService,
    registered: int,
    make_owned: MakeOwned,
    load_board: Callable[[int], Awaitable[GradingBoard]],
) -> None:
    """
    The option count is the slot count, filled or not.

    Bounded at 25 by `ICollectConfig`, which is why nothing in the
    select clamps: a board too large to draw fails at config load.
    """
    copy = await make_owned(registered)
    await service.submit(registered, copy.tag)

    board = await load_board(registered)
    page  = GradingHomePage(build_view(bot, board), bot.icons, board)

    assert len(select_of(page).options) == board.capacity == 3


async def test_the_select_resolves_a_value_to_what_it_means(
    bot:        FakeBot,
    service:    GradingService,
    registered: int,
    make_owned: MakeOwned,
    load_board: Callable[[int], Awaitable[GradingBoard]],
) -> None:
    copy = await make_owned(registered)
    await service.submit(registered, copy.tag)

    board  = await load_board(registered)
    page   = GradingHomePage(build_view(bot, board), bot.icons, board)
    select = select_of(page)

    filled = select._by_value["1"]
    empty  = select._by_value["2"]

    assert filled.is_cancel
    assert empty.is_add


def test_a_slot_action_describes_exactly_one_outcome() -> None:
    # The three branches `GradingView.act_on_slot` dispatches on are
    # mutually exclusive, so a pick cannot mean two things.
    empty = SlotAction(slot=None)

    assert [empty.is_add, empty.is_claim, empty.is_cancel] == [
        True, False, False,
    ]


# ── The Board Embed ───────────────────────────────────────────────────────────

async def test_a_finished_slot_renders_its_grade(
    bot:        FakeBot,
    service:    GradingService,
    registered: int,
    make_owned: MakeOwned,
    finish:     Callable[..., Awaitable[None]],
    load_board: Callable[[int], Awaitable[GradingBoard]],
) -> None:
    copy = await make_owned(registered)
    slot = await service.submit(registered, copy.tag)
    await finish(registered, slot.submission.id)

    board       = await load_board(registered)
    description = GradingBoardEmbed(bot.icons, board).description

    assert ":fine:" in description
    assert "Ready to claim." in description


async def test_a_running_slot_renders_a_countdown_and_a_bar(
    bot:        FakeBot,
    service:    GradingService,
    registered: int,
    make_owned: MakeOwned,
    load_board: Callable[[int], Awaitable[GradingBoard]],
) -> None:
    copy = await make_owned(registered)
    await service.submit(registered, copy.tag)

    board       = await load_board(registered)
    description = GradingBoardEmbed(bot.icons, board).description

    assert "Finishes" in description
    # A text bar rather than the emoji one: a board draws a column of
    # these, and an emoji cell costs up to 55 characters of a 4,096
    # character description.
    assert "▱" in description


async def test_the_footer_reports_how_many_slots_are_in_use(
    bot:        FakeBot,
    service:    GradingService,
    registered: int,
    make_owned: MakeOwned,
    load_board: Callable[[int], Awaitable[GradingBoard]],
) -> None:
    copy = await make_owned(registered)
    await service.submit(registered, copy.tag)

    board = await load_board(registered)
    embed = GradingBoardEmbed(bot.icons, board)

    assert embed.footer.text == "1 of 3 slots in use"


async def test_the_board_fits_a_full_set_of_slots_in_one_embed(
    bot:        FakeBot,
    service:    GradingService,
    registered: int,
    make_owned: MakeOwned,
    load_board: Callable[[int], Awaitable[GradingBoard]],
) -> None:
    """
    Three full slots clear Discord's 4,096-character description cap.

    The figure the page size turns on, pinned rather than trusted:
    each row carries three custom emoji, and a custom emoji is up to
    55 characters for one glyph.
    """
    for _ in range(3):
        copy = await make_owned(registered, "holo")
        await service.submit(registered, copy.tag)

    board = await load_board(registered)
    embed = GradingBoardEmbed(bot.icons, board)

    assert board.is_full
    assert len(embed.description) < 4_096


# ── The Home Page's Components ────────────────────────────────────────────────

async def test_the_home_page_carries_a_refresh_and_an_exit(
    bot:        FakeBot,
    registered: int,
    load_board: Callable[[int], Awaitable[GradingBoard]],
) -> None:
    """
    Refresh is not an optimisation here.

    The board carries a countdown, so a slot finishes while the screen
    is open and nothing tells the view. Without the button a finished
    card reads as running until the player reopens the command.
    """
    board = await load_board(registered)
    page  = GradingHomePage(build_view(bot, board), bot.icons, board)

    labels = [
        getattr(item, "label", None) for item in page.build_items()
    ]

    assert "Refresh" in labels
    assert "Exit"    in labels


async def test_the_home_page_carries_the_guide_and_the_history(
    bot:        FakeBot,
    registered: int,
    load_board: Callable[[int], Awaitable[GradingBoard]],
) -> None:
    # The component budget the board sits inside: one select on its own
    # row, and four buttons on the next. Discord allows five of each,
    # so this is the row full.
    board = await load_board(registered)
    page  = GradingHomePage(build_view(bot, board), bot.icons, board)

    labels = {
        getattr(item, "label", None) for item in page.build_items()
    }

    assert "Guide"   in labels
    assert "History" in labels
    assert len(page.build_items()) == 5
