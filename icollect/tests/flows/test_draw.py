from __future__ import annotations
from typing import TYPE_CHECKING

import pytest
import pytest_asyncio

from database.repositories import (
    DrawHistoryRepository,
    BalanceRepository,
    LevelRepository,
    CopyRepository,
)
from bot.cogs.leveling.commands import LevelingCommands
from api.leveling import LevelingService
from bot.cogs import leveling

from .conftest import (
    load,
    run,
)

if TYPE_CHECKING:
    from .conftest import (
        FakeInteraction,
        FakeUser,
        FakeBot,
        Env,
    )


# `flow` by hand, for the reason given in `test_boot.py`.
pytestmark = pytest.mark.flow


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def registered(env: Env, user: FakeUser) -> int:
    """
    The invoking player, registered through the real provider.

    Registered rather than built by a factory, because what every
    draw below reads is the balance and level rows registration
    created.
    """
    balances = env.config.api.accounts.registration.starting_balances

    async with env.api.accounts() as service:
        await service.register(user.id, balances)

    return user.id


# ── One Draw ──────────────────────────────────────────────────────────────────

async def test_a_draw_issues_a_copy_the_player_owns(
    env:        Env,
    registered: int,
) -> None:
    async with env.draws() as draws:
        result = await draws.draw(registered)

    async with env.database.get_session() as session:
        owned = await CopyRepository(session).get_by_player(registered)

    assert [copy.id for copy in owned] == [result.copy.id]
    assert owned[0].print_id == result.print.id


async def test_a_draw_rolls_a_print_the_booted_catalog_holds(
    env:        Env,
    registered: int,
) -> None:
    async with env.draws() as draws:
        result = await draws.draw(registered)

    assert env.catalog.print(result.print.id) is not None
    assert env.catalog.card(result.card.id) is not None
    assert result.pool_id == env.config.api.draw.pool_id


async def test_a_draw_stages_its_log_row_rather_than_writing_it(
    env:        Env,
    registered: int,
) -> None:
    async with env.draws() as draws:
        result = await draws.draw(registered)

    async with env.database.get_session() as session:
        assert await DrawHistoryRepository(session).count_by_player(
            registered,
        ) == 0

    staged = env.buffer.entries(player_id=registered)
    assert [entry.print_id for entry in staged] == [result.print.id]


async def test_the_flush_job_writes_what_the_draws_staged(
    env:        Env,
    registered: int,
) -> None:
    async with env.draws() as draws:
        result = await draws.draw(registered)

    assert await env.flush_draws() == 1

    async with env.database.get_session() as session:
        history = DrawHistoryRepository(session)

        assert await history.count_by_player(registered) == 1
        assert (await history.get_last_draw(registered)).print_id == (
            result.print.id
        )


# ── What A Draw Pays ──────────────────────────────────────────────────────────

async def test_a_draw_credits_the_currency_it_reports(
    env:        Env,
    registered: int,
) -> None:
    opening = env.config.api.accounts.registration.starting_balances

    async with env.draws() as draws:
        result = await draws.draw(registered)

    async with env.database.get_session() as session:
        held = await BalanceRepository(session).get_balances(registered)

    assert result.earnings, "the shipped rewards pay something per draw"
    assert {
        currency: held[currency] for currency in result.earnings
    } == {
        currency: opening.get(currency, 0) + amount
        for currency, amount in result.earnings.items()
    }


async def test_a_draw_grants_the_xp_it_reports(
    env:        Env,
    registered: int,
) -> None:
    async with env.draws() as draws:
        result = await draws.draw(registered)

    async with env.database.get_session() as session:
        assert await LevelRepository(session).get_xp(registered) == result.xp


# ── Three Draws ───────────────────────────────────────────────────────────────

async def test_three_draws_leave_three_copies_and_three_log_entries(
    env:        Env,
    registered: int,
) -> None:
    async with env.draws() as draws:
        for _ in range(3):
            await draws.draw(registered)

    await env.flush_draws()

    async with env.database.get_session() as session:
        assert await CopyRepository(session).count_by_player(registered) == 3
        assert await DrawHistoryRepository(session).count_by_player(
            registered,
        ) == 3


async def test_three_draws_accumulate_the_xp_each_one_reported(
    env:        Env,
    registered: int,
) -> None:
    earned = 0

    async with env.draws() as draws:
        for _ in range(3):
            earned += (await draws.draw(registered)).xp

    async with env.database.get_session() as session:
        assert await LevelRepository(session).get_xp(registered) == earned


async def test_a_second_copy_of_a_card_reports_the_count_it_now_owns(
    env:        Env,
    registered: int,
) -> None:
    # `owned_count` is read off ownership after the copy is issued, so
    # a draw of a card already held has to answer two rather than one.
    async with env.draws() as draws:
        first  = await draws.draw(registered)
        second = await draws.draw_specific(registered, first.print.id)

    assert first.owned_count  == 1
    assert second.owned_count == 2


# ── The Level Page ────────────────────────────────────────────────────────────

async def test_the_level_page_renders_the_xp_the_draws_earned(
    env:         Env,
    bot:         FakeBot,
    interaction: FakeInteraction,
    registered:  int,
) -> None:
    async with env.draws() as draws:
        earned = sum([(await draws.draw(registered)).xp for _ in range(3)])

    cog = await load(leveling, bot)
    await run(LevelingCommands.level, cog, interaction)

    # `respond` answers directly rather than through the followup,
    # because `run` bypasses `@defer` and so nothing has deferred.
    embed = interaction.response.sent[-1]["embed"]
    shown = " ".join([
        embed.description or "",
        *(field.value or "" for field in embed.fields),
    ])

    assert earned > 0
    assert f"{earned:,}" in shown


async def test_an_unlock_earned_stays_held_when_the_curve_moves_past_it(
    env:        Env,
    registered: int,
) -> None:
    # Permanence, read through a curve that puts every unlock out of
    # reach: what a player earned is a row, not a recomputation.
    async with env.api.leveling() as service:
        grant = await service.grant_xp(registered, 2_000)

    assert grant.unlocked, "2,000 xp crosses at least one shipped threshold"

    # Constructed rather than taken from the provider, which reads the
    # shipped curve: the retune is the whole point of the second read.
    retuned = dict.fromkeys(env.config.api.leveling.unlocks, 99)
    async with env.api.get_service(LevelingService, unlocks=retuned) as service:
        held = await service.load(registered)

    assert set(grant.unlocked) <= held.unlocked
