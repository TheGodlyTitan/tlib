from __future__ import annotations
from typing import TYPE_CHECKING
import contextlib

from discord import ButtonStyle

from bot.cogs.dailies import DailiesCogConfig, setup
from bot.cogs.dailies.commands import (
    COG_NAME,
    DailyCommands,
)
from bot.ui import (
    DailyHomePage,
    DailyView,
)
from bot.ui.buttons import ExitButton

from .conftest import (
    BASE_COIN,
    BASE_XP,
    POOL_ID,
    build_config,
)

if TYPE_CHECKING:
    from database.repositories import DailyRepository
    from .conftest import (
        FakeInteraction,
        FakeBot,
    )


async def run(
    cog:         DailyCommands,
    interaction: FakeInteraction,
) -> None:
    """
    Run `/daily`'s body directly, bypassing its checks and `@defer`.

    What the grading and binder suites do, and for the same reason: the
    account gate is another suite's behaviour, and the interaction
    arrives already deferred from the `interaction` fixture.
    """
    await DailyCommands.daily.callback(cog, interaction)


def heading(interaction: FakeInteraction) -> str:
    """The first line of the embed the interaction answered with."""
    return interaction.embed.description.splitlines()[0]


def claim_button(interaction: FakeInteraction):
    """The Claim button on the view the interaction answered with."""
    for item in interaction.view.children:
        if getattr(item, "label", None) == "Claim":
            return item

    raise AssertionError("expected a Claim button on the view")


# ── Registration ──────────────────────────────────────────────────────────────

def test_the_cog_registers_under_the_extensions_own_name() -> None:
    assert COG_NAME == "dailies"
    assert DailyCommands.__cog_name__ == COG_NAME


async def test_setup_registers_the_cog_with_its_switch(
    bot: FakeBot,
) -> None:
    await setup(bot)

    assert len(bot.cogs_added) == 1
    assert isinstance(bot.cogs_added[0], DailyCommands)


def test_the_switch_is_the_whole_client_side_config() -> None:
    # Every other thing dailies decides is a rule the API reads, so a
    # field added here is a decision that went to the wrong half.
    assert set(DailiesCogConfig.model_fields) == {"enabled"}


# ── Guards ────────────────────────────────────────────────────────────────────

def test_the_command_is_gated_on_registration_and_nothing_else() -> None:
    # Deliberately no `requires_unlock`: a daily reward is what gives a
    # new player a reason to come back, so gating it behind a level
    # means the players it is for cannot reach it.
    predicates = [
        check.__qualname__.split(".")[0]
        for check in DailyCommands.daily.checks
    ]

    assert "is_registered"  in predicates
    assert "requires_unlock" not in predicates


def test_the_cog_answers_the_extension_switch() -> None:
    # `ExtensionGate` is what refuses every command in a cog while the
    # extension is off, and it only does so if it is mixed in ahead of
    # `commands.Cog`.
    assert hasattr(DailyCommands, "interaction_check")


# ── Opening ───────────────────────────────────────────────────────────────────

async def test_daily_opens_the_board(
    cog:         DailyCommands,
    interaction: FakeInteraction,
    registered:  int,
) -> None:
    await run(cog, interaction)

    assert heading(interaction) == "**```Daily Reward```**"
    assert isinstance(interaction.view, DailyView)


async def test_an_unclaimed_board_offers_the_claim_button(
    cog:         DailyCommands,
    interaction: FakeInteraction,
    registered:  int,
) -> None:
    await run(cog, interaction)

    assert not claim_button(interaction).disabled


async def test_a_board_already_claimed_disables_the_claim_button(
    cog:         DailyCommands,
    interaction: FakeInteraction,
    registered:  int,
    bot:         FakeBot,
) -> None:
    async with bot.api.dailies() as service:
        await service.claim(registered)

    await run(cog, interaction)

    assert claim_button(interaction).disabled


async def test_the_claim_button_is_green(
    cog:         DailyCommands,
    interaction: FakeInteraction,
    registered:  int,
) -> None:
    await run(cog, interaction)

    assert claim_button(interaction).style is ButtonStyle.success


async def test_the_board_carries_an_exit_button(
    cog:         DailyCommands,
    interaction: FakeInteraction,
    registered:  int,
) -> None:
    await run(cog, interaction)

    items = interaction.view.children

    assert any(isinstance(item, ExitButton) for item in items)


async def test_the_exit_button_is_the_left_most_component(
    cog:         DailyCommands,
    interaction: FakeInteraction,
    registered:  int,
) -> None:
    await run(cog, interaction)

    items = interaction.view.children

    assert isinstance(items[0], ExitButton)


async def test_the_page_is_the_only_screen_the_view_has(
    cog:         DailyCommands,
    interaction: FakeInteraction,
    registered:  int,
) -> None:
    await run(cog, interaction)

    page = interaction.view._current_page()

    assert isinstance(page, DailyHomePage)


# ── Claiming ──────────────────────────────────────────────────────────────────

async def test_pressing_claim_reveals_what_it_paid(
    cog:         DailyCommands,
    interaction: FakeInteraction,
    registered:  int,
) -> None:
    await run(cog, interaction)

    await claim_button(interaction).callback(interaction)

    reveal = interaction.last_embed.description
    assert reveal.splitlines()[0] == "**```Daily Claimed```**"
    assert f"+{BASE_XP}" in reveal
    assert f"+{BASE_COIN}" in reveal


async def test_pressing_claim_acknowledges_the_press_before_it_claims(
    cog:         DailyCommands,
    interaction: FakeInteraction,
    press:       FakeInteraction,
    bot:         FakeBot,
    registered:  int,
) -> None:
    # Discord discards a component token three seconds after the press,
    # and a claim is the heaviest write the feature has. Deferring only
    # inside `show_page` leaves the whole transaction running on an
    # interaction Discord has not been told about, and past three
    # seconds the board edit and the reveal both go to a dead token —
    # the row is written and nothing is sent.
    acknowledged: list[bool] = []
    factory = bot.api.dailies

    @contextlib.asynccontextmanager
    async def recording():
        acknowledged.append(press.response.deferred)

        async with factory() as service:
            yield service

    bot.api.dailies = recording
    await run(cog, interaction)
    acknowledged.clear()

    await claim_button(interaction).callback(press)

    assert acknowledged == [True]


async def test_an_undeferred_press_still_reveals_what_it_paid(
    cog:         DailyCommands,
    interaction: FakeInteraction,
    press:       FakeInteraction,
    registered:  int,
) -> None:
    # The whole path, on a press in the state Discord actually sends
    # one: acknowledged, board redrawn, reveal under it.
    await run(cog, interaction)

    await claim_button(interaction).callback(press)

    assert press.response.deferred
    assert press.last_embed.description.splitlines()[0] == (
        "**```Daily Claimed```**"
    )


async def test_the_reveal_deletes_itself(
    cog:         DailyCommands,
    interaction: FakeInteraction,
    registered:  int,
) -> None:
    # A reveal that stays pushes the board up the channel, so it is
    # sent with `wait=True` and deleted on a delay.
    await run(cog, interaction)

    await claim_button(interaction).callback(interaction)

    assert interaction.followup.message.deleted_after == DailyView.REVEAL_TTL


async def test_pressing_claim_writes_the_row(
    cog:         DailyCommands,
    interaction: FakeInteraction,
    registered:  int,
    dailies:     DailyRepository,
) -> None:
    await run(cog, interaction)

    await claim_button(interaction).callback(interaction)

    assert await dailies.count_for(registered) == 1


async def test_pressing_claim_redraws_the_board_as_claimed(
    cog:         DailyCommands,
    interaction: FakeInteraction,
    registered:  int,
) -> None:
    # The claim returns the board it wrote, so the screen behind the
    # reveal is already correct without a second read.
    await run(cog, interaction)

    await claim_button(interaction).callback(interaction)

    board = interaction.view._board
    assert board.claimed_today
    assert board.streak == 1


async def test_a_second_press_of_a_stale_button_pays_nothing(
    cog:         DailyCommands,
    interaction: FakeInteraction,
    registered:  int,
    dailies:     DailyRepository,
) -> None:
    # The button is disabled on the redraw, so reaching this needs the
    # first screen's component. The refusal is answered by the board
    # rather than by an embed: it comes back disabled, saying when the
    # next claim opens.
    await run(cog, interaction)
    button = claim_button(interaction)

    await button.callback(interaction)
    await button.callback(interaction)

    assert await dailies.count_for(registered) == 1
    assert interaction.view._board.claimed_today


async def test_a_claim_paying_a_card_names_it_in_the_reveal(
    bot:         FakeBot,
    interaction: FakeInteraction,
    registered:  int,
) -> None:
    bot.app_config.api.dailies = build_config(reward={
        "xp":    BASE_XP,
        "cards": {"pool": POOL_ID, "count": 1},
    })
    cog = DailyCommands(bot, bot.app_config.discord.dailies)

    await run(cog, interaction)
    await claim_button(interaction).callback(interaction)

    assert "Pidgey" in interaction.last_embed.description
