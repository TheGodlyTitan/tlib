"""
The control grading puts on a binder copy, and what picking it does.

Everything the binder cannot decide for itself lives here: whether a
copy may be graded at all, what the option says it costs and how long
it takes, which refusals are answered by withholding the control and
which have to wait for the pick, and the order a pick runs its two
guards in.

`copy_items` reads nothing, because a page builds its components
synchronously. That split is most of the subject: a graded or committed
copy is a fact the holding already carries, so no control is drawn; a
full board and a missing unlock are queries, so the control is drawn
and the pick refuses.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

import pytest

from api.collection import CollectionHoldings
from bot.embeds.helpers import duration
from bot.cogs.grading import GradingCogConfig
from bot.cogs.grading.commands import GradingCommands
from bot.ui import (
    ConfirmSubmitModal,
    GradeCopySelect,
)
from database.repositories import SettingRepository
from lib.enums import (
    CopyGrade,
    CopyState,
    Setting,
    Unlock,
)

from .conftest import (
    COMMON_DURATION,
    COMMON_COST,
    build_leveling_config,
)

if TYPE_CHECKING:
    from typing import Awaitable, Callable
    from api.content import Catalog
    from database.types import AsyncSession
    from database.models import CardCopy
    from api.collection import CopyHolding
    from .conftest import FakeBot, FakeInteraction


# ── Helpers ───────────────────────────────────────────────────────────────────

@pytest.fixture
def holding(
    store: Catalog,
) -> Callable[[CardCopy], CopyHolding]:
    """
    Pair a persisted copy with its cached print, as the binder would.

    Through `CollectionHoldings.build` rather than by constructing a
    `CopyHolding` directly, so what this suite hands `copy_items` is
    assembled the same way the copy page's own row was.
    """
    def pair(copy: CardCopy) -> CopyHolding:
        return CollectionHoldings.build([copy], store).copies[0]

    return pair


@pytest.fixture
def redraw() -> Callable[[], tuple[Callable, list]]:
    """
    Build a stand-in for the binder's `refresh`, and the log it writes.

    Discord is faked throughout this suite and the host's redraw is no
    different: what `BinderView.refresh` does is the binder suite's
    subject, and all this one needs to know is whether it was awaited.
    """
    def make() -> tuple[Callable, list]:
        calls: list = []

        async def refresh(interaction) -> None:
            calls.append(interaction)

        return refresh, calls

    return make


# ── When No Control Is Drawn ──────────────────────────────────────────────────

def test_a_switched_off_extension_offers_no_control(
    bot:      FakeBot,
    holding,
    redraw,
) -> None:
    """
    `ExtensionGate` answers this for a command, and `copy_items` is
    not one, so the switch has to be read here or a disabled extension
    would still put a control on every copy.
    """
    cog = GradingCommands(bot, GradingCogConfig(enabled=False))
    refresh, _ = redraw()

    assert cog.copy_items(object(), refresh) == []


async def test_a_graded_copy_offers_no_control(
    cog:        GradingCommands,
    make_owned: Callable[..., Awaitable[CardCopy]],
    registered: int,
    holding,
    redraw,
) -> None:
    copy = await make_owned(registered, grade=CopyGrade.MINT)
    refresh, _ = redraw()

    assert cog.copy_items(holding(copy), refresh) == []


@pytest.mark.parametrize(
    "state",
    [
        CopyState.TRADING,
        CopyState.LISTED,
        CopyState.GRADING,
        CopyState.SHOWCASED,
    ],
    ids=lambda state: state.value,
)
async def test_a_copy_committed_elsewhere_offers_no_control(
    state:      CopyState,
    cog:        GradingCommands,
    make_owned: Callable[..., Awaitable[CardCopy]],
    registered: int,
    holding,
    redraw,
) -> None:
    """
    Every non-AVAILABLE state, not only `GRADING`.

    `CopyState.is_actionable` admits `SHOWCASED` as well, which is the
    reason this reads the state rather than that property: a showcased
    copy can be acted on in general and cannot be sent to the grader,
    because `submit` refuses anything the column does not call
    available.
    """
    copy = await make_owned(registered, state=state)
    refresh, _ = redraw()

    assert cog.copy_items(holding(copy), refresh) == []


# ── The Control ───────────────────────────────────────────────────────────────

async def test_an_available_ungraded_copy_offers_one_control(
    cog:        GradingCommands,
    make_owned: Callable[..., Awaitable[CardCopy]],
    registered: int,
    holding,
    redraw,
) -> None:
    copy = await make_owned(registered)
    refresh, _ = redraw()
    items = cog.copy_items(holding(copy), refresh)

    assert len(items) == 1
    assert isinstance(items[0], GradeCopySelect)


async def test_the_one_option_resolves_back_to_the_copy_it_was_drawn_for(
    cog:        GradingCommands,
    make_owned: Callable[..., Awaitable[CardCopy]],
    registered: int,
    holding,
    redraw,
) -> None:
    """
    The value is the copy's tag, which is what makes a stale pick
    harmless: `RowSelect` drops a value it never offered rather than
    resolving it to the wrong copy.
    """
    copy = await make_owned(registered)
    refresh, _ = redraw()
    select = cog.copy_items(holding(copy), refresh)[0]

    option, = select.options
    assert option.label == "Grade"
    assert option.value == copy.tag


async def test_the_description_carries_the_cost_and_the_wait(
    cog:        GradingCommands,
    make_owned: Callable[..., Awaitable[CardCopy]],
    registered: int,
    holding,
    redraw,
) -> None:
    """
    Both figures, where the button it replaced carried only the cost.

    A player comparing two copies reads what each costs and how long
    each takes without picking anything, and both are named once more
    inside the confirmation.
    """
    copy = await make_owned(registered)
    refresh, _ = redraw()
    select = cog.copy_items(holding(copy), refresh)[0]

    option, = select.options
    assert f"{COMMON_COST:,}" in option.description
    assert duration(COMMON_DURATION) in option.description


async def test_the_description_carries_the_default_cost_off_the_table(
    cog:        GradingCommands,
    bot:        FakeBot,
    make_owned: Callable[..., Awaitable[CardCopy]],
    registered: int,
    holding,
    redraw,
) -> None:
    """
    A rarity the cost table does not list is still priced.

    The default is required on `CostConfig` precisely so that 45 of
    `CardRarity`'s members are not free to grade, and the option is one
    of the two places a player reads the figure.
    """
    copy = await make_owned(registered, print_="holo")
    refresh, _ = redraw()
    select = cog.copy_items(holding(copy), refresh)[0]

    default = bot.app_config.api.grading.costs.default
    option, = select.options
    assert f"{default:,}" in option.description


# ── The Pick ──────────────────────────────────────────────────────────────────

async def test_the_pick_refuses_an_unregistered_invoker_first(
    cog:        GradingCommands,
    make_owned: Callable[..., Awaitable[CardCopy]],
    registered: int,
    holding,
    redraw,
    fresh:      FakeInteraction,
) -> None:
    """
    Before the modal, and before the unlock read.

    A modal is a response to the interaction, so a refusal sent after
    one has nowhere to go; and `check_unlock` reconciles a progression
    whose foreign key an unregistered ID cannot satisfy, which is the
    ordering `WishlistCommands._open_from_profile` states.
    """
    copy = await make_owned(registered)
    refresh, calls = redraw()

    fresh.user.id = registered + 1
    await cog._open_confirm(
        fresh, holding(copy), on_submitted=refresh,
    )

    assert fresh.response.modal is None
    assert fresh.sent
    assert calls == []


async def test_the_pick_refuses_a_locked_invoker_second(
    bot:        FakeBot,
    cog:        GradingCommands,
    make_owned: Callable[..., Awaitable[CardCopy]],
    registered: int,
    holding,
    redraw,
    fresh:      FakeInteraction,
) -> None:
    """
    A registered player below the level reads the refusal rather than
    missing the control.

    The unlock cannot be checked during a render, so `copy_items`
    draws the control for everybody and `FeatureLockedEmbed` names the
    level on the pick. That is how every other level-gated entry
    point in the bot behaves.
    """
    copy = await make_owned(registered)
    refresh, calls = redraw()

    curve = build_leveling_config()
    curve.unlocks[Unlock.CARD_GRADING] = 99
    bot.app_config.api.leveling = curve

    await cog._open_confirm(
        fresh, holding(copy), on_submitted=refresh,
    )

    assert fresh.response.modal is None
    assert fresh.sent
    assert calls == []


async def test_the_pick_opens_the_confirmation_naming_both_figures(
    cog:        GradingCommands,
    make_owned: Callable[..., Awaitable[CardCopy]],
    registered: int,
    holding,
    redraw,
    fresh:      FakeInteraction,
) -> None:
    copy = await make_owned(registered)
    refresh, _ = redraw()

    await cog._open_confirm(
        fresh, holding(copy), on_submitted=refresh,
    )
    modal = fresh.response.modal

    assert isinstance(modal, ConfirmSubmitModal)
    assert f"{COMMON_COST:,}" in modal.confirm.text
    assert duration(COMMON_DURATION) in modal.confirm.text


async def test_the_confirmation_offers_the_dont_ask_again_tick(
    cog:        GradingCommands,
    make_owned: Callable[..., Awaitable[CardCopy]],
    registered: int,
    holding,
    redraw,
    fresh:      FakeInteraction,
) -> None:
    """
    It opens unticked for everybody.

    `Checkbox.default` is what a modal is sent with, so a tick that
    carried over would turn the confirmation off for a player who
    only read the screen.
    """
    copy = await make_owned(registered)
    refresh, _ = redraw()

    await cog._open_confirm(
        fresh, holding(copy), on_submitted=refresh,
    )
    tick = fresh.response.modal.silence

    assert tick.text == "Don't Ask Again"
    assert tick.component.value is False


async def test_the_pick_submits_at_once_with_the_confirmation_off(
    cog:        GradingCommands,
    make_owned: Callable[..., Awaitable[CardCopy]],
    registered: int,
    session:    AsyncSession,
    copies,
    holding,
    redraw,
    fresh:      FakeInteraction,
) -> None:
    """
    `CONFIRM_GRADING` off replaces the modal with the submission.

    Both guards above still run, so what the setting removes is the
    typed word and nothing else.
    """
    copy = await make_owned(registered)
    refresh, calls = redraw()
    await SettingRepository(session).set_setting(
        registered, Setting.CONFIRM_GRADING, False,
    )

    await cog._open_confirm(
        fresh, holding(copy), on_submitted=refresh,
    )

    assert fresh.response.modal is None
    assert len(calls) == 1

    row = await copies.get_by_tag(registered, copy.tag)
    assert row.state is CopyState.GRADING
    assert "Card Sent" in fresh.last_embed.description


async def test_a_banned_invoker_is_refused_with_the_confirmation_off(
    cog:        GradingCommands,
    make_owned: Callable[..., Awaitable[CardCopy]],
    registered: int,
    accounts,
    session:    AsyncSession,
    copies,
    holding,
    redraw,
    fresh:      FakeInteraction,
) -> None:
    """
    The setting removes the modal, not the guards in front of it.

    Turning the confirmation off is the one path that can reach
    `_submit` without a modal in between, so the account check has to
    run ahead of the setting rather than ahead of the modal.
    """
    copy = await make_owned(registered)
    refresh, calls = redraw()
    await SettingRepository(session).set_setting(
        registered, Setting.CONFIRM_GRADING, False,
    )
    await accounts.ban(registered, reason="testing", banned_by=1)

    await cog._open_confirm(
        fresh, holding(copy), on_submitted=refresh,
    )

    assert fresh.sent
    assert calls == []

    row = await copies.get_by_tag(registered, copy.tag)
    assert row.state is CopyState.AVAILABLE


# ── The Submission ────────────────────────────────────────────────────────────

async def test_a_declined_confirmation_sends_the_card_nowhere(
    cog:        GradingCommands,
    make_owned: Callable[..., Awaitable[CardCopy]],
    registered: int,
    copies,
    redraw,
    fresh:      FakeInteraction,
) -> None:
    """
    It still acknowledges the submission.

    An unanswered modal reads as a failed interaction, and a bare
    defer on one leaves the binder exactly as it was for no query —
    which is the right answer to a player who declined, since
    declining is not an error.
    """
    copy = await make_owned(registered)
    refresh, calls = redraw()

    await cog._submit(
        fresh, (False, False), tag=copy.tag, on_submitted=refresh,
    )

    assert fresh.response.deferred
    assert fresh.sent == []
    assert calls == []

    row = await copies.get_by_tag(registered, copy.tag)
    assert row.state is CopyState.AVAILABLE


async def test_a_confirmed_submission_redraws_the_host_then_reports(
    cog:        GradingCommands,
    make_owned: Callable[..., Awaitable[CardCopy]],
    registered: int,
    copies,
    redraw,
    interaction: FakeInteraction,
) -> None:
    """
    The redraw is awaited once, and before the receipt.

    `refresh` defers and edits the original response, which for a
    modal sent from a component is the message that component sat on.
    A receipt sent first would consume the response and leave the edit
    pointing at the receipt instead of the binder.
    """
    copy = await make_owned(registered)
    refresh, calls = redraw()

    await cog._submit(
        interaction, (True, False), tag=copy.tag, on_submitted=refresh,
    )

    assert len(calls) == 1

    row = await copies.get_by_tag(registered, copy.tag)
    assert row.state is CopyState.GRADING

    assert "Card Sent" in interaction.last_embed.description
    assert f"#{copy.tag}" in interaction.last_embed.description


async def test_a_refused_submission_never_redraws_the_host(
    cog:        GradingCommands,
    make_owned: Callable[..., Awaitable[CardCopy]],
    registered: int,
    service,
    redraw,
    interaction: FakeInteraction,
) -> None:
    """
    The copy is re-resolved by tag inside `submit`, so one committed
    between the render and the pick is refused there rather than
    acted on — and a refusal leaves the binder's page alone.
    """
    copy = await make_owned(registered)
    await service.submit(registered, copy.tag)

    refresh, calls = redraw()
    await cog._submit(
        interaction, (True, False), tag=copy.tag, on_submitted=refresh,
    )

    assert calls == []
    assert interaction.sent
    assert "Card Sent" not in interaction.last_embed.description


async def test_a_ticked_submission_turns_the_asking_off(
    cog:        GradingCommands,
    make_owned: Callable[..., Awaitable[CardCopy]],
    registered: int,
    session:    AsyncSession,
    copies,
    redraw,
    interaction: FakeInteraction,
) -> None:
    copy = await make_owned(registered)
    refresh, _ = redraw()

    await cog._submit(
        interaction, (True, True), tag=copy.tag, on_submitted=refresh,
    )

    row = await copies.get_by_tag(registered, copy.tag)
    assert row.state is CopyState.GRADING

    value = await SettingRepository(session).get_value(
        registered, Setting.CONFIRM_GRADING,
    )
    assert value is False


async def test_a_declined_submission_still_honours_the_tick(
    cog:        GradingCommands,
    make_owned: Callable[..., Awaitable[CardCopy]],
    registered: int,
    session:    AsyncSession,
    copies,
    redraw,
    fresh:      FakeInteraction,
) -> None:
    """
    The tick is a preference, not part of the confirmation.

    A player who ticked it and typed nothing asked for two different
    things, and leaving the card where it is answers only one.
    """
    copy = await make_owned(registered)
    refresh, calls = redraw()

    await cog._submit(
        fresh, (False, True), tag=copy.tag, on_submitted=refresh,
    )

    assert calls == []

    row = await copies.get_by_tag(registered, copy.tag)
    assert row.state is CopyState.AVAILABLE

    value = await SettingRepository(session).get_value(
        registered, Setting.CONFIRM_GRADING,
    )
    assert value is False
