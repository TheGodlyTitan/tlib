from __future__ import annotations
from typing import TYPE_CHECKING

from bot.ui import (
    GradingConfirmPage,
    GradingHomePage,
    GradingScreen,
    GradingView,
)
from bot.ui.modals.grading import (
    CancelGradingModal,
    SubmitCopyModal,
)
from bot.ui.selects.grading import SlotAction
from lib.enums import (
    CopyGrade,
    CopyState,
    Currency,
)

from .conftest import COMMON_COST

if TYPE_CHECKING:
    from typing import Awaitable, Callable
    from database.models import CardCopy
    from database.repositories import (
        BalanceRepository,
        CopyRepository,
    )
    from api.grading import GradingBoard, GradingService
    from .conftest import FakeBot, FakeInteraction


type MakeOwned = Callable[..., Awaitable[CardCopy]]
type LoadBoard = Callable[[int], Awaitable[GradingBoard]]


def build_view(
    bot:       FakeBot,
    player_id: int,
    board:     GradingBoard,
) -> GradingView:
    """A view over a board, as the cog would open one."""
    return GradingView(player_id, bot.icons, bot.api.grading, board)


def heading(interaction: FakeInteraction) -> str:
    """The first line of the most recent embed sent."""
    return interaction.last_embed.description.splitlines()[0]


# ── Screen Resolution ─────────────────────────────────────────────────────────
#
# `_current_page` dispatches on `GradingScreen` rather than on a chain
# of `is not None` tests, so the screens are mutually exclusive by
# construction. Two members is one more than this version needs; 1.1.0
# and 1.2.0 each add a screen carrying no payload, which is why a
# payload-shaped field cannot stand in for the state.


async def test_home_is_the_screen_a_view_opens_on(
    bot:        FakeBot,
    registered: int,
    load_board: LoadBoard,
) -> None:
    view = build_view(bot, registered, await load_board(registered))

    assert view._screen is GradingScreen.HOME
    assert isinstance(view._current_page(), GradingHomePage)


async def test_the_confirm_screen_resolves_the_quote_page(
    bot:        FakeBot,
    service:    GradingService,
    registered: int,
    make_owned: MakeOwned,
    load_board: LoadBoard,
) -> None:
    copy = await make_owned(registered)
    view = build_view(bot, registered, await load_board(registered))

    view._pending = await service.resolve(registered, copy.tag)
    view._screen  = GradingScreen.CONFIRM

    assert isinstance(view._current_page(), GradingConfirmPage)


async def test_a_confirm_screen_with_no_quote_falls_back_to_the_board(
    bot:        FakeBot,
    registered: int,
    load_board: LoadBoard,
) -> None:
    # Not a state any handler produces — `_pending` is set before the
    # screen is — and it renders the board rather than an absent quote.
    view = build_view(bot, registered, await load_board(registered))
    view._screen = GradingScreen.CONFIRM

    assert isinstance(view._current_page(), GradingHomePage)


# ── Taking A Quote ────────────────────────────────────────────────────────────

async def test_picking_an_empty_slot_opens_the_tag_modal(
    bot:        FakeBot,
    fresh:      FakeInteraction,
    registered: int,
    load_board: LoadBoard,
) -> None:
    # A modal is the one response that cannot follow a deferral, so
    # this arrives on an interaction nothing has answered.
    view = build_view(bot, registered, await load_board(registered))

    await view.act_on_slot(fresh, SlotAction(slot=None))

    assert isinstance(fresh.response.modal, SubmitCopyModal)


async def test_a_typed_tag_opens_the_confirm_screen(
    bot:         FakeBot,
    interaction: FakeInteraction,
    registered:  int,
    make_owned:  MakeOwned,
    load_board:  LoadBoard,
) -> None:
    copy = await make_owned(registered)
    view = build_view(bot, registered, await load_board(registered))

    await view._quote(interaction, copy.tag)

    assert view._screen is GradingScreen.CONFIRM
    assert heading(interaction) == "**```Confirm Grading```**"


async def test_the_confirm_screen_names_the_cost_and_the_wait(
    bot:         FakeBot,
    interaction: FakeInteraction,
    registered:  int,
    make_owned:  MakeOwned,
    load_board:  LoadBoard,
) -> None:
    """
    The screen the whole flow exists for.

    A tag names a card the player has not seen the price of, because
    the cost comes off the card's rarity. Nothing else in the game
    takes currency without the figure on screen first.
    """
    copy = await make_owned(registered)
    view = build_view(bot, registered, await load_board(registered))

    await view._quote(interaction, copy.tag)

    description = interaction.last_embed.description
    assert f"{COMMON_COST:,}" in description
    assert "15m 00s" in description
    assert "Pidgey"  in description


async def test_the_confirm_screen_says_a_cancel_does_not_refund(
    bot:         FakeBot,
    interaction: FakeInteraction,
    registered:  int,
    make_owned:  MakeOwned,
    load_board:  LoadBoard,
) -> None:
    # Told twice before the currency moves: here, and in the cancel
    # modal's own field. That is what makes the sunk cost a decision.
    copy = await make_owned(registered)
    view = build_view(bot, registered, await load_board(registered))

    await view._quote(interaction, copy.tag)

    assert "does not refund it" in interaction.last_embed.description


async def test_the_confirm_button_carries_the_figure(
    bot:         FakeBot,
    service:     GradingService,
    registered:  int,
    make_owned:  MakeOwned,
    load_board:  LoadBoard,
) -> None:
    copy    = await make_owned(registered)
    view    = build_view(bot, registered, await load_board(registered))
    pending = await service.resolve(registered, copy.tag)

    page   = GradingConfirmPage(view, bot.icons, pending)
    labels = [getattr(item, "label", None) for item in page.build_items()]

    assert f"Confirm — {COMMON_COST:,}" in labels
    assert "Cancel" in labels


async def test_a_quote_writes_nothing(
    bot:         FakeBot,
    interaction: FakeInteraction,
    balances:    BalanceRepository,
    copies:      CopyRepository,
    registered:  int,
    make_owned:  MakeOwned,
    load_board:  LoadBoard,
) -> None:
    copy   = await make_owned(registered)
    before = await balances.get_balance(registered, Currency.COIN)
    view   = build_view(bot, registered, await load_board(registered))

    await view._quote(interaction, copy.tag)

    assert await balances.get_balance(registered, Currency.COIN) == before
    held = await copies.get_by_tag(registered, copy.tag)
    assert held.state is CopyState.AVAILABLE


async def test_a_refused_quote_leaves_the_screen_on_the_board(
    bot:         FakeBot,
    interaction: FakeInteraction,
    registered:  int,
    load_board:  LoadBoard,
) -> None:
    """
    A refusal answers the modal and never reaches the confirm page.

    The alternative is a confirm screen rendering an error, which puts
    the player on a dead end with a Back button.
    """
    view = build_view(bot, registered, await load_board(registered))

    await view._quote(interaction, "ZZZZZ")

    assert view._screen  is GradingScreen.HOME
    assert view._pending is None
    assert heading(interaction) == "**```No Such Copy```**"


async def test_going_back_clears_the_quote(
    bot:         FakeBot,
    interaction: FakeInteraction,
    registered:  int,
    make_owned:  MakeOwned,
    load_board:  LoadBoard,
) -> None:
    copy = await make_owned(registered)
    view = build_view(bot, registered, await load_board(registered))
    await view._quote(interaction, copy.tag)

    await view.go_home(interaction)

    assert view._screen  is GradingScreen.HOME
    assert view._pending is None


# ── Confirming ────────────────────────────────────────────────────────────────

async def test_confirming_pays_and_returns_to_the_board(
    bot:         FakeBot,
    interaction: FakeInteraction,
    balances:    BalanceRepository,
    registered:  int,
    make_owned:  MakeOwned,
    load_board:  LoadBoard,
) -> None:
    copy   = await make_owned(registered)
    before = await balances.get_balance(registered, Currency.COIN)
    view   = build_view(bot, registered, await load_board(registered))
    await view._quote(interaction, copy.tag)

    await view.confirm(interaction)

    after = await balances.get_balance(registered, Currency.COIN)
    assert before - after == COMMON_COST
    assert view._screen  is GradingScreen.HOME
    assert view._pending is None


async def test_confirming_locks_the_copy(
    bot:         FakeBot,
    interaction: FakeInteraction,
    copies:      CopyRepository,
    registered:  int,
    make_owned:  MakeOwned,
    load_board:  LoadBoard,
) -> None:
    copy = await make_owned(registered)
    view = build_view(bot, registered, await load_board(registered))
    await view._quote(interaction, copy.tag)

    await view.confirm(interaction)

    held = await copies.get_by_tag(registered, copy.tag)
    assert held.state is CopyState.GRADING


async def test_confirming_rereads_the_board_it_returns_to(
    bot:         FakeBot,
    interaction: FakeInteraction,
    registered:  int,
    make_owned:  MakeOwned,
    load_board:  LoadBoard,
) -> None:
    copy = await make_owned(registered)
    view = build_view(bot, registered, await load_board(registered))
    await view._quote(interaction, copy.tag)

    await view.confirm(interaction)

    assert view._board.live == 1
    assert f"#{copy.tag}" in interaction.last_embed.description


async def test_a_stale_quote_is_refused_rather_than_acted_on(
    bot:         FakeBot,
    interaction: FakeInteraction,
    service:     GradingService,
    registered:  int,
    make_owned:  MakeOwned,
    load_board:  LoadBoard,
) -> None:
    """
    The confirm screen can sit for the view's whole timeout.

    `submit` re-runs every check `resolve` ran, which is the reason
    the quote holds no promise: the copy can be committed elsewhere
    while the screen is up, and here it is.
    """
    copy = await make_owned(registered)
    view = build_view(bot, registered, await load_board(registered))
    await view._quote(interaction, copy.tag)

    # Something else takes the copy while the quote is on screen.
    copy.state = CopyState.TRADING

    await view.confirm(interaction)

    assert view._screen is GradingScreen.HOME
    assert heading(interaction) == "**```Card Unavailable```**"


async def test_confirming_with_no_quote_returns_to_the_board(
    bot:         FakeBot,
    interaction: FakeInteraction,
    registered:  int,
    load_board:  LoadBoard,
) -> None:
    # Only reachable by pressing a stale component after Back.
    view = build_view(bot, registered, await load_board(registered))

    await view.confirm(interaction)

    assert view._screen is GradingScreen.HOME


# ── Cancelling ────────────────────────────────────────────────────────────────

async def test_picking_a_running_slot_opens_the_cancel_modal(
    bot:        FakeBot,
    fresh:      FakeInteraction,
    service:    GradingService,
    registered: int,
    make_owned: MakeOwned,
    load_board: LoadBoard,
) -> None:
    copy = await make_owned(registered)
    await service.submit(registered, copy.tag)

    board = await load_board(registered)
    view  = build_view(bot, registered, board)

    await view.act_on_slot(fresh, SlotAction(slot=board.slots[0]))

    assert isinstance(fresh.response.modal, CancelGradingModal)


async def test_the_cancel_modal_names_the_cost_it_spends(
    bot:        FakeBot,
    fresh:      FakeInteraction,
    service:    GradingService,
    registered: int,
    make_owned: MakeOwned,
    load_board: LoadBoard,
) -> None:
    # By the time the embed under the board arrives the currency is
    # already gone, so the field is where the player reads it.
    copy = await make_owned(registered)
    await service.submit(registered, copy.tag)

    board = await load_board(registered)
    view  = build_view(bot, registered, board)

    await view.act_on_slot(fresh, SlotAction(slot=board.slots[0]))

    description = fresh.response.modal.confirm.description
    assert "Pidgey"            in description
    assert f"{COMMON_COST:,}"  in description
    assert "not refunded"      in description


async def test_a_confirmed_cancel_unlocks_the_copy_and_frees_the_slot(
    bot:         FakeBot,
    interaction: FakeInteraction,
    copies:      CopyRepository,
    service:     GradingService,
    registered:  int,
    make_owned:  MakeOwned,
    load_board:  LoadBoard,
) -> None:
    copy = await make_owned(registered)
    slot = await service.submit(registered, copy.tag)
    view = build_view(bot, registered, await load_board(registered))

    await view._cancel(interaction, slot.submission.id, True)

    held = await copies.get_by_tag(registered, copy.tag)
    assert held.state is CopyState.AVAILABLE
    assert view._board.is_empty


async def test_a_declined_cancel_changes_nothing(
    bot:         FakeBot,
    interaction: FakeInteraction,
    copies:      CopyRepository,
    service:     GradingService,
    registered:  int,
    make_owned:  MakeOwned,
    load_board:  LoadBoard,
) -> None:
    """
    A near miss in the field is a no-op, not a refusal.

    The player declined, which is not an error, so the board is
    redrawn and nothing is said about it.
    """
    copy = await make_owned(registered)
    slot = await service.submit(registered, copy.tag)
    view = build_view(bot, registered, await load_board(registered))

    await view._cancel(interaction, slot.submission.id, False)

    held = await copies.get_by_tag(registered, copy.tag)
    assert held.state is CopyState.GRADING
    assert heading(interaction) == "**```Card Grading```**"


async def test_a_cancel_of_a_resolved_submission_is_refused(
    bot:         FakeBot,
    interaction: FakeInteraction,
    service:     GradingService,
    registered:  int,
    make_owned:  MakeOwned,
    load_board:  LoadBoard,
) -> None:
    copy = await make_owned(registered)
    slot = await service.submit(registered, copy.tag)
    await service.cancel(registered, slot.submission.id)

    view = build_view(bot, registered, await load_board(registered))

    await view._cancel(interaction, slot.submission.id, True)

    assert heading(interaction) == "**```Nothing To Do```**"


# ── Claiming ──────────────────────────────────────────────────────────────────

async def test_claiming_reports_the_grade_under_the_board(
    bot:         FakeBot,
    interaction: FakeInteraction,
    service:     GradingService,
    registered:  int,
    make_owned:  MakeOwned,
    finish:      Callable[..., Awaitable[None]],
    load_board:  LoadBoard,
) -> None:
    """
    The notes' "short lived message below the core page".

    The board is edited in place and the grade arrives as a follow-up,
    so the player reads the result without losing the screen.
    """
    copy = await make_owned(registered)
    slot = await service.submit(registered, copy.tag)
    await finish(registered, slot.submission.id)

    board = await load_board(registered)
    view  = build_view(bot, registered, board)

    await view.act_on_slot(interaction, SlotAction(slot=board.slots[0]))

    assert len(interaction.sent) == 2
    assert heading(interaction) == "**```Card Graded```**"
    assert ":fine:" in interaction.last_embed.description


async def test_claiming_writes_the_grade_and_frees_the_slot(
    bot:         FakeBot,
    interaction: FakeInteraction,
    copies:      CopyRepository,
    service:     GradingService,
    registered:  int,
    make_owned:  MakeOwned,
    finish:      Callable[..., Awaitable[None]],
    load_board:  LoadBoard,
) -> None:
    copy = await make_owned(registered)
    slot = await service.submit(registered, copy.tag)
    await finish(registered, slot.submission.id)

    board = await load_board(registered)
    view  = build_view(bot, registered, board)

    await view.act_on_slot(interaction, SlotAction(slot=board.slots[0]))

    held = await copies.get_by_tag(registered, copy.tag)
    assert held.grade is CopyGrade.FINE
    assert held.state is CopyState.AVAILABLE
    assert view._board.is_empty


async def test_claiming_a_running_slot_is_refused(
    bot:         FakeBot,
    interaction: FakeInteraction,
    service:     GradingService,
    registered:  int,
    make_owned:  MakeOwned,
    load_board:  LoadBoard,
) -> None:
    # Only reachable by pressing a stale option: the select labels a
    # running slot Cancel, so a Claim on one came from a board the
    # player has had on screen since it finished — or rather, since it
    # did not.
    copy = await make_owned(registered)
    slot = await service.submit(registered, copy.tag)

    board = await load_board(registered)
    view  = build_view(bot, registered, board)

    await view._claim(interaction, board.slots[0])

    assert heading(interaction) == "**```Still Grading```**"


async def test_a_second_claim_is_refused(
    bot:         FakeBot,
    interaction: FakeInteraction,
    service:     GradingService,
    registered:  int,
    make_owned:  MakeOwned,
    finish:      Callable[..., Awaitable[None]],
    load_board:  LoadBoard,
) -> None:
    """
    A double press grades once.

    The second press finds no live submission, which is what makes the
    claim idempotent without a lock.
    """
    copy = await make_owned(registered)
    slot = await service.submit(registered, copy.tag)
    await finish(registered, slot.submission.id)

    board = await load_board(registered)
    view  = build_view(bot, registered, board)

    await view._claim(interaction, board.slots[0])
    await view._claim(interaction, board.slots[0])

    assert heading(interaction) == "**```Nothing To Do```**"


# ── Refreshing ────────────────────────────────────────────────────────────────

async def test_refresh_is_what_makes_a_finished_slot_say_so(
    bot:         FakeBot,
    interaction: FakeInteraction,
    service:     GradingService,
    registered:  int,
    make_owned:  MakeOwned,
    finish:      Callable[..., Awaitable[None]],
    load_board:  LoadBoard,
) -> None:
    """
    The board's countdown is a snapshot.

    Between a slot finishing and a Refresh, the screen says "running"
    about a card that is ready. The alternative is a background task
    editing live messages, which the project has no machinery for.
    """
    copy = await make_owned(registered)
    slot = await service.submit(registered, copy.tag)

    view = build_view(bot, registered, await load_board(registered))
    assert not view._board.slots[0].is_finished

    await finish(registered, slot.submission.id)
    await view.refresh(interaction)

    assert view._board.slots[0].is_finished


async def test_a_render_that_was_not_asked_to_reload_does_not(
    bot:         FakeBot,
    interaction: FakeInteraction,
    service:     GradingService,
    registered:  int,
    make_owned:  MakeOwned,
    load_board:  LoadBoard,
) -> None:
    """
    Going back is a pass over the board already held, not a query.

    Asserted on the board's identity rather than on anything it
    reports: `_load` replaces the object when `_stale` is set and
    leaves it alone otherwise, so the same instance surviving is the
    whole of the claim.
    """
    copy = await make_owned(registered)
    await service.submit(registered, copy.tag)

    board = await load_board(registered)
    view  = build_view(bot, registered, board)

    await view.go_home(interaction)
    assert view._board is board

    await view.refresh(interaction)
    assert view._board is not board
