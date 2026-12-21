from __future__ import annotations
from typing import TYPE_CHECKING

import pytest

from database.repositories import (
    SettingRepository,
    BalanceRepository,
    PlayerRepository,
)
from lib.enums import (
    Currency,
    Setting,
)

from bot.embeds import (
    RegistrationClosedEmbed,
    AccountRegisteredEmbed,
    AlreadyRegisteredEmbed,
    DeletionCancelledEmbed,
    RestorationClosedEmbed,
    AccountRestoredEmbed,
    RestoreRequiredEmbed,
    UnexpectedErrorEmbed,
    AccountDeletedEmbed,
    DeletionClosedEmbed,
    AccountBannedEmbed,
    NotRegisteredEmbed,
    RateLimitedEmbed,
)

from api.accounts import AccountStatus
from bot.cogs.accounts.commands import AccountCommands
from bot.ui import DeleteAccountModal
from api.accounts.errors import (
    AlreadyRegisteredError,
    AccountBannedError,
    NotRegisteredError,
)

from .conftest import (
    build_api_config,
    build_config,
    FakeInteraction,
    FakeUser,
    FakeBot,
)

if TYPE_CHECKING:
    from database.types import AsyncSession
    from api.accounts import (
        AccountService,
        StatusCache,
    )


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def cog(bot: FakeBot, cache: StatusCache) -> AccountCommands:
    """
    An `AccountCommands` cog over the fake bot, with the config that bot
    carries.
    """
    return AccountCommands(
        bot,
        bot.app_config.discord.accounts,
        bot.app_config.api.accounts,
        cache,
    )


def make_cog(session: AsyncSession, cache: StatusCache, **config_overrides):
    """
    Build a cog whose config differs from the default.

    Switch overrides go to the client's half; `auto_purge` and
    `purge_mode` name sections of the rules half, so they are pulled out
    and routed there.

    Returns the cog and an interaction through the same fake bot, since the
    two have to share it.
    """
    from .conftest import FakeUser

    rules = build_api_config(
        auto_purge = config_overrides.pop("auto_purge", {}),
        deletion   = {"purge_mode": config_overrides.pop("purge_mode", False)},
    )
    config = build_config(**config_overrides)
    bot    = FakeBot(session, config, rules)
    user   = FakeUser(500_001)
    cog    = AccountCommands(bot, config, rules, cache)
    return cog, FakeInteraction(bot, user)


async def run(command, cog, interaction) -> None:
    """Run a command body, bypassing its checks and the defer decorator."""
    await command.callback(cog, interaction)


async def confirm(cog, interaction, typed: str) -> None:
    """
    Press Delete Account and submit the modal, as a player would.

    `ui.TextInput.value` is populated from the submitted payload, so the
    helper writes the underlying attribute and calls the real
    `on_submit` — the same path a submission takes.
    """
    await cog.open_delete(interaction)

    modal = interaction.response.modal
    modal.confirm.component._value = typed
    await modal.on_submit(interaction)


# ── /start ────────────────────────────────────────────────────────────────────

async def test_start_registers_the_player(
    cog: AccountCommands,
    interaction: FakeInteraction,
    session: AsyncSession,
) -> None:
    await run(AccountCommands.start, cog, interaction)

    assert await PlayerRepository(session).exists(interaction.user.id) is True


async def test_start_grants_the_configured_starting_balances(
    cog: AccountCommands,
    interaction: FakeInteraction,
    session: AsyncSession,
) -> None:
    await run(AccountCommands.start, cog, interaction)

    balances = await BalanceRepository(session).get_balances(interaction.user.id)
    assert balances[Currency.COIN] == 100


# ── Timezone ──────────────────────────────────────────────────────────────────

# Registration no longer guesses a zone, so a new account writes no
# `ACCOUNT_TIMEZONE` override and resolves to the setting's own default.

async def test_a_registration_writes_no_timezone_override(
    cog: AccountCommands,
    interaction: FakeInteraction,
    session: AsyncSession,
) -> None:
    await run(AccountCommands.start, cog, interaction)

    overrides = await SettingRepository(session).get_overrides(
        interaction.user.id,
    )

    assert Setting.ACCOUNT_TIMEZONE not in overrides


async def test_a_registration_and_its_zone_land_together(
    cog: AccountCommands,
    interaction: FakeInteraction,
    session: AsyncSession,
) -> None:
    # One transaction, so there is no window in which the player row
    # exists without the rest of registration having landed.
    await run(AccountCommands.start, cog, interaction)

    assert await PlayerRepository(session).exists(interaction.user.id) is True


async def test_start_replies_with_the_registered_embed(
    cog: AccountCommands,
    interaction: FakeInteraction,
) -> None:
    await run(AccountCommands.start, cog, interaction)

    assert isinstance(interaction.followup.embed, AccountRegisteredEmbed)


async def test_start_replies_ephemerally(
    cog: AccountCommands,
    interaction: FakeInteraction,
) -> None:
    await run(AccountCommands.start, cog, interaction)

    assert interaction.followup.sent[0]["ephemeral"] is True


async def test_start_refuses_when_registration_is_closed(
    session: AsyncSession,
    cache: StatusCache,
) -> None:
    from api.accounts.errors import RegistrationClosedError

    cog, interaction = make_cog(
        session, cache, registration={"enabled": False}
    )

    with pytest.raises(RegistrationClosedError):
        await run(AccountCommands.start, cog, interaction)


async def test_a_closed_registration_writes_nothing(
    session: AsyncSession,
    cache: StatusCache,
) -> None:
    from api.accounts.errors import RegistrationClosedError

    cog, interaction = make_cog(
        session, cache, registration={"enabled": False}
    )

    with pytest.raises(RegistrationClosedError):
        await run(AccountCommands.start, cog, interaction)

    assert await PlayerRepository(session).exists(interaction.user.id) is False


async def test_the_master_switch_closes_registration(
    session: AsyncSession,
    cache: StatusCache,
) -> None:
    from api.accounts.errors import RegistrationClosedError

    cog, interaction = make_cog(session, cache, enabled=False)

    with pytest.raises(RegistrationClosedError):
        await run(AccountCommands.start, cog, interaction)


async def test_start_propagates_an_already_registered_account(
    cog: AccountCommands,
    interaction: FakeInteraction,
    registered: int,
) -> None:
    # The command body re-validates rather than trusting its check, so a
    # second /start raced past the check is still refused.
    with pytest.raises(AlreadyRegisteredError):
        await run(AccountCommands.start, cog, interaction)


async def test_start_restores_a_deleted_account(
    cog:         AccountCommands,
    interaction: FakeInteraction,
    service:     AccountService,
    session:     AsyncSession,
    registered:  int,
) -> None:
    # A returning player types /start, not /restore.
    await service.unregister(registered)

    await run(AccountCommands.start, cog, interaction)

    assert await PlayerRepository(session).exists(registered) is True
    assert isinstance(interaction.followup.embed, AccountRestoredEmbed)


async def test_start_refuses_a_deleted_account_when_restoration_is_closed(
    session: AsyncSession,
    cache:   StatusCache,
    service: AccountService,
) -> None:
    from api.accounts.errors import RestorationClosedError

    cog, interaction = make_cog(session, cache, restoration={"enabled": False})
    await service.register(player_id=interaction.user.id)
    await service.unregister(interaction.user.id)

    with pytest.raises(RestorationClosedError):
        await run(AccountCommands.start, cog, interaction)


# ── /restore ──────────────────────────────────────────────────────────────────

async def test_restore_reactivates_the_account(
    cog: AccountCommands,
    interaction: FakeInteraction,
    service: AccountService,
    session: AsyncSession,
    registered: int,
) -> None:
    await service.unregister(registered)

    await run(AccountCommands.restore, cog, interaction)

    assert await PlayerRepository(session).exists(registered) is True


async def test_restore_replies_with_the_restored_embed(
    cog: AccountCommands,
    interaction: FakeInteraction,
    service: AccountService,
    registered: int,
) -> None:
    await service.unregister(registered)

    await run(AccountCommands.restore, cog, interaction)

    assert isinstance(interaction.followup.embed, AccountRestoredEmbed)


async def test_restore_refuses_when_restoration_is_closed(
    session: AsyncSession,
    cache: StatusCache,
) -> None:
    from api.accounts.errors import RestorationClosedError

    cog, interaction = make_cog(session, cache, restoration={"enabled": False})

    with pytest.raises(RestorationClosedError):
        await run(AccountCommands.restore, cog, interaction)


async def test_restore_propagates_a_missing_account(
    cog: AccountCommands,
    interaction: FakeInteraction,
) -> None:
    with pytest.raises(NotRegisteredError):
        await run(AccountCommands.restore, cog, interaction)


# ── Deletion [Opening] ────────────────────────────────────────────────────────

async def test_the_delete_button_opens_the_confirmation_modal(
    cog: AccountCommands,
    interaction: FakeInteraction,
    registered: int,
) -> None:
    await cog.open_delete(interaction)

    assert isinstance(interaction.response.modal, DeleteAccountModal)


async def test_opening_the_modal_deletes_nothing(
    cog: AccountCommands,
    interaction: FakeInteraction,
    session: AsyncSession,
    registered: int,
) -> None:
    await cog.open_delete(interaction)

    assert await PlayerRepository(session).exists(registered) is True


async def test_the_button_refuses_when_deletion_is_closed(
    session: AsyncSession,
    cache: StatusCache,
    registered: int,
) -> None:
    cog, interaction = make_cog(session, cache, deletion={"enabled": False})

    await cog.open_delete(interaction)

    assert interaction.response.modal is None
    assert isinstance(
        interaction.response.sent[0]["embed"], DeletionClosedEmbed
    )


async def test_the_button_refuses_a_player_with_no_account(
    cog: AccountCommands,
    interaction: FakeInteraction,
) -> None:
    # A button callback runs through no check decorators, so the status
    # guard `/delete` carried as one has to be in the body now.
    await cog.open_delete(interaction)

    assert interaction.response.modal is None
    assert isinstance(
        interaction.response.sent[0]["embed"], NotRegisteredEmbed
    )


async def test_the_button_refuses_an_already_deleted_account(
    cog: AccountCommands,
    interaction: FakeInteraction,
    service: AccountService,
    registered: int,
) -> None:
    await service.unregister(registered)

    await cog.open_delete(interaction)

    assert interaction.response.modal is None
    assert isinstance(
        interaction.response.sent[0]["embed"], RestoreRequiredEmbed
    )


# ── Deletion [Confirmation] ───────────────────────────────────────────────────

async def test_typing_the_word_deletes_the_account(
    cog: AccountCommands,
    interaction: FakeInteraction,
    session: AsyncSession,
    registered: int,
) -> None:
    await confirm(cog, interaction, "DELETE")

    players = PlayerRepository(session)
    assert await players.exists(registered) is False
    assert await players.get_deleted(registered) is not None


async def test_a_confirmed_deletion_renders_over_the_menu(
    cog: AccountCommands,
    interaction: FakeInteraction,
    registered: int,
) -> None:
    # The menu the button sat on carries controls for an account that
    # no longer exists, so the result replaces it and takes them with
    # it rather than arriving beside it.
    await confirm(cog, interaction, "DELETE")

    edit = interaction.response.edits[0]
    assert isinstance(edit["embed"], AccountDeletedEmbed)
    assert edit["view"] is None


async def test_the_confirmation_ignores_case_and_surrounding_space(
    cog: AccountCommands,
    interaction: FakeInteraction,
    session: AsyncSession,
    registered: int,
) -> None:
    await confirm(cog, interaction, "  delete ")

    assert await PlayerRepository(session).exists(registered) is False


@pytest.mark.parametrize("typed", ["", "deleted", "DELET", "yes"])
async def test_a_confirmation_that_does_not_match_deletes_nothing(
    cog: AccountCommands,
    interaction: FakeInteraction,
    session: AsyncSession,
    registered: int,
    typed: str,
) -> None:
    # The whole point of the field is that it cannot be satisfied by
    # accident, so a near miss is refused rather than accepted.
    await confirm(cog, interaction, typed)

    assert await PlayerRepository(session).exists(registered) is True


async def test_a_failed_confirmation_is_reported(
    cog: AccountCommands,
    interaction: FakeInteraction,
    registered: int,
) -> None:
    # A modal cannot reject a field and reopen itself, so the refusal is
    # answered and the player presses the button again. The menu it did
    # not act on is left where they left it.
    await confirm(cog, interaction, "nope")

    assert isinstance(
        interaction.response.sent[0]["embed"], DeletionCancelledEmbed
    )
    assert interaction.response.edits == []


# ── Deletion [Purge Mode] ─────────────────────────────────────────────────────

async def test_purge_mode_deletes_permanently(
    session: AsyncSession,
    cache: StatusCache,
    registered: int,
) -> None:
    # A confirmed delete under purge_mode leaves nothing behind — not even
    # a soft-deleted row for the sweep to find later.
    cog, interaction = make_cog(session, cache, purge_mode=True)

    await confirm(cog, interaction, "DELETE")

    players = PlayerRepository(session)
    assert await players.get(registered) is None
    assert await players.get_deleted(registered) is None


async def test_purge_mode_still_requires_confirmation(
    session: AsyncSession,
    cache: StatusCache,
    registered: int,
) -> None:
    cog, interaction = make_cog(session, cache, purge_mode=True)

    await confirm(cog, interaction, "")

    assert await PlayerRepository(session).exists(registered) is True


async def test_purge_mode_warns_before_the_player_confirms(
    session: AsyncSession,
    cache: StatusCache,
    registered: int,
) -> None:
    # The one deletion a player can never walk back says so on the screen
    # they confirm it on, not in the embed that follows.
    cog, interaction = make_cog(session, cache, purge_mode=True)

    await cog.open_delete(interaction)

    description = interaction.response.modal.confirm.description
    assert "cannot be restored" in description


async def test_a_restorable_deletion_does_not_warn_of_permanence(
    cog: AccountCommands,
    interaction: FakeInteraction,
    registered: int,
) -> None:
    await cog.open_delete(interaction)

    description = interaction.response.modal.confirm.description
    assert "cannot be restored" not in description


async def test_purge_mode_marks_the_result_permanent(
    session: AsyncSession,
    cache: StatusCache,
    registered: int,
) -> None:
    cog, interaction = make_cog(session, cache, purge_mode=True)

    await confirm(cog, interaction, "DELETE")

    description = interaction.response.edits[0]["embed"].description
    assert "permanently deleted" in description
    assert "/restore" not in description


async def test_a_soft_delete_advertises_the_retention_window(
    cog: AccountCommands,
    interaction: FakeInteraction,
    registered: int,
) -> None:
    # The window comes from `config.retention_days`, which reads through to
    # the sweep that enforces it — so the deadline shown to the player and
    # the deadline acted on are the same number.
    await confirm(cog, interaction, "DELETE")

    assert "/restore" in interaction.response.edits[0]["embed"].description


# ── Error Handling ────────────────────────────────────────────────────────────

def answered(interaction: FakeInteraction):
    """
    The embed the handler answered with, from whichever sink it used.

    `bot.handler` answers through `respond`, which replies directly on
    an interaction that was never deferred and through the followup on
    one that was. Every case below hands it a fresh interaction, so the
    direct sink is the one that fires. That is the fix rather than an
    artefact of the fake: a cooldown is raised by a check, which runs
    before `@defer`, and Discord drops a followup on an interaction it
    was never told about without reporting anything.
    """
    sent = interaction.response.sent + interaction.followup.sent

    assert len(sent) == 1, f"expected one message, got {len(sent)}"
    return sent[0]["embed"]


@pytest.mark.parametrize(
    ("error", "embed_class"),
    [
        (NotRegisteredError(1),     NotRegisteredEmbed),
        (AlreadyRegisteredError(1), AlreadyRegisteredEmbed),
        (AccountBannedError(1),     AccountBannedEmbed),
    ],
)
async def test_the_cog_answers_account_errors(
    cog: AccountCommands,
    interaction: FakeInteraction,
    error: Exception,
    embed_class: type,
) -> None:
    await cog.cog_app_command_error(interaction, error)

    assert isinstance(answered(interaction), embed_class)


@pytest.mark.parametrize(
    ("error_name", "embed_class"),
    [
        ("RegistrationClosedError", RegistrationClosedEmbed),
        ("DeletionClosedError",     DeletionClosedEmbed),
        ("RestorationClosedError",  RestorationClosedEmbed),
    ],
)
async def test_the_cog_answers_availability_errors(
    cog: AccountCommands,
    interaction: FakeInteraction,
    error_name: str,
    embed_class: type,
) -> None:
    import api.accounts.errors as errors

    await cog.cog_app_command_error(
        interaction, getattr(errors, error_name)()
    )

    assert isinstance(answered(interaction), embed_class)


async def test_the_cog_unwraps_a_command_invoke_error(
    cog: AccountCommands,
    interaction: FakeInteraction,
) -> None:
    # A body-raised error arrives wrapped by discord.py; the embed has to
    # be chosen from the original.
    from discord import app_commands

    wrapped = app_commands.CommandInvokeError(
        AccountCommands.start, NotRegisteredError(1)
    )

    await cog.cog_app_command_error(interaction, wrapped)

    assert isinstance(answered(interaction), NotRegisteredEmbed)


async def test_the_cog_answers_an_unrecognized_error_generically(
    cog: AccountCommands,
    interaction: FakeInteraction,
) -> None:
    # discord.py treats a cog as having handled an error the moment
    # `cog_app_command_error` exists, whatever that method actually does
    # with it — so an error this extension does not recognize still has to
    # get a response here, or the interaction is left "thinking" forever
    # with nothing downstream ever answering it.
    await cog.cog_app_command_error(interaction, RuntimeError("boom"))

    assert isinstance(answered(interaction), UnexpectedErrorEmbed)


async def test_the_cog_answers_a_cooldown(
    cog: AccountCommands,
    interaction: FakeInteraction,
) -> None:
    # The concrete bug this whole fallback exists to catch: a check-level
    # CommandOnCooldown used to be swallowed silently by every account
    # command, and the old `/delete`'s confirm-by-repeating flow hit it
    # on nearly every real confirmation.
    from discord import app_commands

    error = app_commands.CommandOnCooldown(
        app_commands.checks.Cooldown(1, 5.0), retry_after=3.2
    )

    await cog.cog_app_command_error(interaction, error)

    assert isinstance(answered(interaction), RateLimitedEmbed)


# ── Cooldowns ─────────────────────────────────────────────────────────────────
#
# Exercised through the real `Command._check_can_run` pipeline rather than
# the `run()` helper, which calls the callback directly and so never
# touches checks at all — that gap is exactly how a cooldown bug once
# shipped untested.

async def test_start_is_still_cooldown_guarded(
    interaction: FakeInteraction,
) -> None:
    # The fix that removed one command's cooldown must not have taken
    # /start's spam guard with it. `interaction.user` starts
    # unregistered (NONE), which is exactly the status /start requires, so
    # `has_status` alone can't be what stops the second call here.
    from discord import app_commands

    assert await AccountCommands.start._check_can_run(interaction) is True
    with pytest.raises(app_commands.CommandOnCooldown):
        await AccountCommands.start._check_can_run(interaction)


async def test_restore_is_still_cooldown_guarded(
    interaction: FakeInteraction,
    service: AccountService,
    registered: int,
) -> None:
    # Same guarantee for /restore, which requires DELETED rather than NONE.
    from discord import app_commands

    await service.unregister(registered)

    assert await AccountCommands.restore._check_can_run(interaction) is True
    with pytest.raises(app_commands.CommandOnCooldown):
        await AccountCommands.restore._check_can_run(interaction)


# ── Wiring ────────────────────────────────────────────────────────────────────

async def test_the_cog_shares_the_extensions_cache(
    cog: AccountCommands,
    interaction: FakeInteraction,
    cache: StatusCache,
) -> None:
    # Every service the cog builds must invalidate the same cache the
    # checks read, or a transition would stay invisible for a TTL.
    await run(AccountCommands.start, cog, interaction)

    assert all(
        service._cache is cache for service in interaction.client.services
    )


async def test_a_registration_leaves_no_stale_status_cached(
    cog: AccountCommands,
    interaction: FakeInteraction,
    cache: StatusCache,
) -> None:
    cache.set(interaction.user.id, AccountStatus.NONE)

    await run(AccountCommands.start, cog, interaction)

    assert cache.get(interaction.user.id) is None
