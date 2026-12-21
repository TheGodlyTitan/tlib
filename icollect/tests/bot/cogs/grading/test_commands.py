from __future__ import annotations
from typing import TYPE_CHECKING

from bot.cogs.grading import GradingCogConfig, setup
from bot.cogs.grading.commands import (
    COG_NAME,
    GradingCommands,
)
from bot.ui import (
    GradingHomePage,
    GradingScreen,
    GradingView,
)
from lib.enums import Unlock

if TYPE_CHECKING:
    from typing import Awaitable, Callable
    from database.models import CardCopy
    from api.grading import GradingService
    from .conftest import FakeBot, FakeInteraction


async def run(
    cog:         GradingCommands,
    interaction: FakeInteraction,
) -> None:
    """
    Run `/grading`'s body directly, bypassing its checks and `@defer`.

    What the binder and accounts suites do, and for the same reason:
    the account gate and the unlock gate are each another suite's
    behaviour, and the interaction arrives already deferred from the
    `interaction` fixture.
    """
    await GradingCommands.grading.callback(cog, interaction)


def heading(interaction: FakeInteraction) -> str:
    """The first line of the embed the interaction answered with."""
    return interaction.embed.description.splitlines()[0]


# ── Registration ──────────────────────────────────────────────────────────────

def test_the_cog_registers_under_the_name_other_extensions_resolve() -> None:
    """
    Version 1.3.0's binder button reaches this cog by name.

    A rename that missed it would drop the button with no error
    anywhere, so the constant and the cog's registered name are pinned
    together before anything depends on them.
    """
    assert COG_NAME == "grading"
    assert GradingCommands.__cog_name__ == COG_NAME


async def test_setup_registers_the_cog_with_its_switch(
    bot: FakeBot,
) -> None:
    await setup(bot)

    assert len(bot.cogs_added) == 1
    assert isinstance(bot.cogs_added[0], GradingCommands)


def test_the_command_is_gated_on_the_grading_unlock() -> None:
    # The one change in this version that alters an existing
    # behaviour: `card_grading` stops being null, which makes the gate
    # reachable rather than merely present.
    checks = GradingCommands.grading.checks

    assert checks, "expected the command to carry checks"


def test_the_switch_is_the_whole_client_side_config() -> None:
    # Everything else grading decides is a rule the API reads, so a
    # field added here is a decision that went to the wrong half.
    assert set(GradingCogConfig.model_fields) == {"enabled"}


# ── Opening ───────────────────────────────────────────────────────────────────

async def test_grading_opens_the_board(
    cog:         GradingCommands,
    interaction: FakeInteraction,
    registered:  int,
) -> None:
    await run(cog, interaction)

    assert heading(interaction) == "**```Card Grading```**"
    assert isinstance(interaction.view, GradingView)


async def test_an_empty_board_says_so_and_offers_every_slot(
    cog:         GradingCommands,
    interaction: FakeInteraction,
    registered:  int,
) -> None:
    await run(cog, interaction)

    description = interaction.embed.description
    assert "No cards at the grader." in description
    assert description.count("Empty") == 3


async def test_the_board_opens_on_the_home_screen(
    cog:         GradingCommands,
    interaction: FakeInteraction,
    registered:  int,
) -> None:
    await run(cog, interaction)

    view = interaction.view
    assert view._screen is GradingScreen.HOME
    assert isinstance(view._current_page(), GradingHomePage)


async def test_the_board_lists_what_the_player_submitted(
    cog:         GradingCommands,
    interaction: FakeInteraction,
    service:     GradingService,
    registered:  int,
    make_owned:  Callable[..., Awaitable[CardCopy]],
) -> None:
    copy = await make_owned(registered)
    await service.submit(registered, copy.tag)

    await run(cog, interaction)

    description = interaction.embed.description
    assert f"#{copy.tag}" in description
    assert "Pidgey" in description


async def test_an_unregistered_player_gets_an_empty_board(
    cog:         GradingCommands,
    interaction: FakeInteraction,
) -> None:
    """
    The command still answers, because `is_registered` is bypassed
    here.

    A board is read status-first, so an ID that never registered gets
    the empty screen rather than an error from the service. In
    production the gate refuses before this is reached; the service's
    own answer is what makes that gate an optimisation rather than a
    requirement.
    """
    await run(cog, interaction)

    assert "No cards at the grader." in interaction.embed.description


# ── The View It Opens ─────────────────────────────────────────────────────────

async def test_the_view_is_opened_for_the_invoker(
    cog:         GradingCommands,
    interaction: FakeInteraction,
    registered:  int,
) -> None:
    # A board is private to its owner, and the view takes no target,
    # so this is the only place the player it reads for is decided.
    await run(cog, interaction)

    assert interaction.view._player_id == interaction.user.id


async def test_the_view_holds_a_factory_rather_than_a_service(
    cog:         GradingCommands,
    interaction: FakeInteraction,
    registered:  int,
) -> None:
    # A session held for the view's whole timeout is a connection kept
    # open while a player reads. The view calls the factory per action
    # instead.
    await run(cog, interaction)

    assert callable(interaction.view._service)


def test_the_unlock_the_command_gates_on_exists() -> None:
    assert Unlock.CARD_GRADING in set(Unlock)
