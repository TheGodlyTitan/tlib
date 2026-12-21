from __future__ import annotations
from typing import TYPE_CHECKING

import pytest
import pytest_asyncio

from database.repositories import (
    BalanceRepository,
    PlayerRepository,
)
from bot.embeds import (
    AccountRegisteredEmbed,
    AccountRestoredEmbed,
    AccountDeletedEmbed,
)
from api.accounts import (
    AccountService,
    AccountStatus,
)
from bot.cogs.accounts.commands import AccountCommands
from bot.ui import DeleteAccountModal
from bot.cogs import accounts

from .conftest import (
    load,
    run,
)

if TYPE_CHECKING:
    from .conftest import (
        FakeInteraction,
        FakeBot,
        Env,
    )


# `flow` by hand, for the reason given in `test_boot.py`.
pytestmark = pytest.mark.flow


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def cog(bot: FakeBot) -> AccountCommands:
    """
    The accounts cog, registered the way `ExtensionLoader` registers it.
    """
    return await load(accounts, bot)


@pytest_asyncio.fixture
async def started(
    cog:         AccountCommands,
    interaction: FakeInteraction,
) -> FakeInteraction:
    """
    `/start` already run, with the interaction that ran it.

    Every later step in the lifecycle begins from a registered
    account, and the registration is a real commit rather than a
    fixture-flushed row.
    """
    await run(AccountCommands.start, cog, interaction)
    return interaction


async def confirm(cog: AccountCommands, interaction, typed: str) -> None:
    """
    Press Delete Account and submit the modal, as a player would.

    `ui.TextInput.value` is filled in from the submitted payload, so
    this writes the attribute under it and calls the real `on_submit`.
    """
    await cog.open_delete(interaction)

    modal = interaction.response.modal
    modal.confirm.component._value = typed
    await modal.on_submit(interaction)


# ── Registration ──────────────────────────────────────────────────────────────

async def test_start_registers_an_account_that_outlives_its_session(
    env:     Env,
    started: FakeInteraction,
) -> None:
    # The whole point of the flow tier: the provider committed on its
    # own session, and this is a different one.
    async with env.database.get_session() as session:
        assert await PlayerRepository(session).exists(started.user.id) is True


async def test_start_grants_the_shipped_starting_balances(
    env:     Env,
    started: FakeInteraction,
) -> None:
    granted = env.config.api.accounts.registration.starting_balances

    async with env.database.get_session() as session:
        held = await BalanceRepository(session).get_balances(started.user.id)

    assert {currency: held[currency] for currency in granted} == dict(granted)


async def test_start_answers_with_the_registered_embed(
    started: FakeInteraction,
) -> None:
    assert isinstance(started.followup.embed, AccountRegisteredEmbed)


# ── Deletion ──────────────────────────────────────────────────────────────────

async def test_the_delete_button_opens_the_confirmation_modal(
    cog:     AccountCommands,
    started: FakeInteraction,
) -> None:
    await cog.open_delete(started)

    assert isinstance(started.response.modal, DeleteAccountModal)


async def test_typing_the_word_soft_deletes_the_account(
    env:     Env,
    cog:     AccountCommands,
    started: FakeInteraction,
) -> None:
    await confirm(cog, started, "DELETE")

    async with env.database.get_session() as session:
        players = PlayerRepository(session)

        assert await players.exists(started.user.id) is False
        assert await players.get_deleted(started.user.id) is not None


async def test_a_confirmed_deletion_renders_over_the_menu(
    cog:     AccountCommands,
    started: FakeInteraction,
) -> None:
    await confirm(cog, started, "DELETE")

    edit = started.response.edits[-1]
    assert isinstance(edit["embed"], AccountDeletedEmbed)
    assert edit["view"] is None


# ── Restoration ───────────────────────────────────────────────────────────────

async def test_restore_brings_a_deleted_account_back(
    env:     Env,
    cog:     AccountCommands,
    started: FakeInteraction,
) -> None:
    await confirm(cog, started, "DELETE")

    await run(AccountCommands.restore, cog, started)

    async with env.database.get_session() as session:
        assert await PlayerRepository(session).exists(started.user.id) is True


async def test_a_restored_account_keeps_the_balances_it_was_granted(
    env:     Env,
    cog:     AccountCommands,
    started: FakeInteraction,
) -> None:
    # A soft delete is a deadline, not a wipe: what the player comes
    # back to has to be what they left.
    granted = env.config.api.accounts.registration.starting_balances

    await confirm(cog, started, "DELETE")
    await run(AccountCommands.restore, cog, started)

    async with env.database.get_session() as session:
        held = await BalanceRepository(session).get_balances(started.user.id)

    assert {currency: held[currency] for currency in granted} == dict(granted)


async def test_a_restored_account_resolves_as_active_again(
    env:     Env,
    cog:     AccountCommands,
    started: FakeInteraction,
) -> None:
    await confirm(cog, started, "DELETE")
    await run(AccountCommands.restore, cog, started)

    async with env.database.get_session() as session:
        status = await AccountService(session).get_status(started.user.id)

    assert status is AccountStatus.ACTIVE
    assert isinstance(started.followup.sent[-1]["embed"], AccountRestoredEmbed)
