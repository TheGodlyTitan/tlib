"""
Throwing a copy away from its page in the binder.

The second control in the binder that writes, and the only one that
destroys a row. What this module pins is the confirm step — that the
question replaces every other control on the screen and that nothing
is spent until it is answered — the payout, and the two places the
button is withheld.

What a discard pays by rarity is `tests/api/draw`'s, through the
service this goes to; the figures asserted here are the ones
`tests/bot/cogs/draw/conftest.py` configures.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from database.repositories import CopyRepository
from bot.ui import (
    PreviousPageButton,
    NextPageButton,
    BackButton,
    CopyPage,
)

from .conftest import FakeUser

if TYPE_CHECKING:
    from api.collection import CopyHolding
    from bot.ui import BinderView
    from .conftest import FakeBot, FakeInteraction


# What `build_config`'s discard table pays for a `tcg_common`, which is
# the only rarity the binder catalog configures. Named rather than
# repeated, so the two assertions that read it cannot drift apart.
COMMON_PAYOUT = 2


async def _open_copy(
    make_copy,
    load_holdings,
    view,
    bot:         FakeBot,
    interaction: FakeInteraction,
) -> tuple[BinderView, CopyHolding]:
    """Open one owned copy's page, with the discard handle passed."""
    copy  = await make_copy("solo")
    built = await view(
        load_holdings,
        service  = bot.api.collection,
        discards = bot.api.draw,
    )
    holding = next(
        row for row in built._rows() if row.copy.tag == copy.tag
    )

    await built.go_copy(interaction, holding)
    return built, holding


def _labels(page: CopyPage) -> list[str]:
    """The labels of whatever the page is currently offering."""
    return [getattr(item, "label", None) for item in page.build_items()]


# ── The Control ───────────────────────────────────────────────────────────────

async def test_the_owners_copy_page_offers_a_discard(
    make_copy,
    load_holdings,
    view,
    bot:         FakeBot,
    interaction: FakeInteraction,
) -> None:
    built, _ = await _open_copy(
        make_copy, load_holdings, view, bot, interaction,
    )
    page = built._current_page()

    assert isinstance(page, CopyPage)
    assert _labels(page) == ["Back", None, None, "Discard"]


async def test_a_binder_with_no_discard_handle_offers_no_discard(
    make_copy,
    load_holdings,
    view,
    interaction: FakeInteraction,
) -> None:
    """
    The handle's absence is what withholds the button.

    `BinderCommands._show` passes it only for the invoker's own
    binder, so somebody else's copy page has to read exactly as it did
    before the control existed rather than refusing on the press.
    """
    copy  = await make_copy("solo")
    built = await view(load_holdings)
    holding = next(
        row for row in built._rows() if row.copy.tag == copy.tag
    )

    await built.go_copy(interaction, holding)
    items = built._current_page().build_items()

    assert len(items) == 3
    assert isinstance(items[0], BackButton)
    assert isinstance(items[1], PreviousPageButton)
    assert isinstance(items[2], NextPageButton)


async def test_somebody_elses_binder_is_handed_no_discard_handle(
    make_copy,
    cog,
    interaction: FakeInteraction,
) -> None:
    await make_copy("solo")
    owner = FakeUser(interaction.user.id, name="Owner")

    interaction.user = FakeUser(owner.id + 1, name="Reader")
    await cog._show(interaction, owner, is_self=False)

    assert interaction.view._discards is None


# ── Confirming ────────────────────────────────────────────────────────────────

async def test_asking_to_discard_leaves_only_cancel_and_confirm(
    make_copy,
    load_holdings,
    view,
    bot:         FakeBot,
    interaction: FakeInteraction,
) -> None:
    """
    The navigation goes too, and so does anything grading contributed.

    Everything else on the page either moves off the copy or writes to
    it, so a player mid-decision is left with the two answers to the
    question and nothing that acts on a copy about to be gone.
    """
    built, _ = await _open_copy(
        make_copy, load_holdings, view, bot, interaction,
    )

    await built.ask_discard(interaction)

    assert _labels(built._current_page()) == ["Cancel", "Confirm"]


async def test_asking_to_discard_spends_nothing(
    make_copy,
    load_holdings,
    view,
    session,
    bot:         FakeBot,
    interaction: FakeInteraction,
) -> None:
    built, holding = await _open_copy(
        make_copy, load_holdings, view, bot, interaction,
    )

    await built.ask_discard(interaction)

    assert await CopyRepository(session).get(holding.copy.id) is not None


async def test_cancelling_puts_the_pages_own_controls_back(
    make_copy,
    load_holdings,
    view,
    session,
    bot:         FakeBot,
    interaction: FakeInteraction,
) -> None:
    built, holding = await _open_copy(
        make_copy, load_holdings, view, bot, interaction,
    )

    await built.ask_discard(interaction)
    await built.cancel_discard(interaction)

    assert _labels(built._current_page()) == ["Back", None, None, "Discard"]
    assert await CopyRepository(session).get(holding.copy.id) is not None


# ── Discarding ────────────────────────────────────────────────────────────────

async def test_confirming_throws_the_copy_away(
    make_copy,
    load_holdings,
    view,
    session,
    bot:         FakeBot,
    interaction: FakeInteraction,
) -> None:
    built, holding = await _open_copy(
        make_copy, load_holdings, view, bot, interaction,
    )

    await built.ask_discard(interaction)
    await built.confirm_discard(interaction)

    assert await CopyRepository(session).get(holding.copy.id) is None


async def test_confirming_pays_the_rarity_and_says_so(
    make_copy,
    load_holdings,
    view,
    bot:         FakeBot,
    interaction: FakeInteraction,
) -> None:
    built, _ = await _open_copy(
        make_copy, load_holdings, view, bot, interaction,
    )

    await built.ask_discard(interaction)
    await built.confirm_discard(interaction)

    receipt = interaction.sent[-1]["embed"].description
    assert "Solo" in receipt
    assert f"+{COMMON_PAYOUT}" in receipt


async def test_the_receipt_follows_the_redraw(
    make_copy,
    load_holdings,
    view,
    bot:         FakeBot,
    interaction: FakeInteraction,
) -> None:
    """
    Ordering, not decoration.

    `show_page` defers and then edits the original response, so a
    receipt sent first would consume the response and leave the edit
    pointing at the receipt instead of at the binder — the reason
    `GradingCommands._submit` orders it the same way.
    """
    built, _ = await _open_copy(
        make_copy, load_holdings, view, bot, interaction,
    )
    interaction.sent.clear()

    await built.ask_discard(interaction)
    await built.confirm_discard(interaction)

    assert len(interaction.sent) == 3
    assert "view" in interaction.sent[-2]
    assert "view" not in interaction.sent[-1]


async def test_a_discarded_copy_lands_back_on_the_table(
    make_copy,
    load_holdings,
    view,
    bot:         FakeBot,
    interaction: FakeInteraction,
) -> None:
    """
    The copy page is gone with the copy.

    Not a branch of its own: the reload drops the row, so the open tag
    no longer resolves and `_current_page` falls back the way it
    already does for a copy traded away mid-session.
    """
    await make_copy("trio")
    built, _ = await _open_copy(
        make_copy, load_holdings, view, bot, interaction,
    )

    await built.ask_discard(interaction)
    await built.confirm_discard(interaction)

    assert built._copy is None
    assert not isinstance(built._current_page(), CopyPage)


async def test_a_copy_gone_before_the_confirm_discards_nothing(
    make_copy,
    load_holdings,
    view,
    session,
    bot:         FakeBot,
    interaction: FakeInteraction,
) -> None:
    """
    A stale Confirm is a redraw, not a refusal.

    The question can sit on screen for the view's whole timeout while
    the copy is traded or discarded elsewhere, so the handler
    re-resolves the open tag rather than trusting the holding the page
    was built from.
    """
    built, holding = await _open_copy(
        make_copy, load_holdings, view, bot, interaction,
    )

    await built.ask_discard(interaction)
    await CopyRepository(session).soft_delete(holding.copy.id)
    built._stale = True
    await built.refresh(interaction)
    interaction.sent.clear()

    await built.confirm_discard(interaction)

    assert len(interaction.sent) == 1
    assert "view" in interaction.sent[0]
