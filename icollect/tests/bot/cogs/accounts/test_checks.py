from __future__ import annotations
from typing import TYPE_CHECKING

import pytest

from api.accounts import AccountStatus
from bot.checks import (
    resolve_status,
    is_registered,
    has_status,
)
from api.accounts.errors import (
    AlreadyRegisteredError,
    RestoreRequiredError,
    AccountBannedError,
    NotRegisteredError,
)

from .conftest import check_predicate

if TYPE_CHECKING:
    from api.accounts import (
        AccountService,
        StatusCache,
    )


UNKNOWN_ID = 999_999_999


# ── Resolution ────────────────────────────────────────────────────────────────

async def test_resolve_status_reads_through_on_a_miss(
    bot,
    cache: StatusCache,
    service: AccountService,
    registered: int,
) -> None:
    status = await resolve_status(bot, registered, cache=cache)

    assert status is AccountStatus.ACTIVE


async def test_resolve_status_populates_the_cache(
    bot,
    cache: StatusCache,
    registered: int,
) -> None:
    await resolve_status(bot, registered, cache=cache)

    assert cache.get(registered) is AccountStatus.ACTIVE


async def test_resolve_status_answers_a_hit_without_a_session(
    bot,
    cache: StatusCache,
    registered: int,
) -> None:
    # The point of checking the cache before opening a session: on a hit no
    # service is constructed at all, so no connection is taken.
    cache.set(registered, AccountStatus.ACTIVE)

    await resolve_status(bot, registered, cache=cache)

    assert bot.services == []


async def test_resolve_status_constructs_a_service_on_a_miss(
    bot,
    cache: StatusCache,
    registered: int,
) -> None:
    await resolve_status(bot, registered, cache=cache)

    assert len(bot.services) == 1


async def test_resolve_status_trusts_the_cache(
    bot,
    cache: StatusCache,
    registered: int,
) -> None:
    # Which is exactly why every transition has to invalidate.
    cache.set(registered, AccountStatus.BANNED)

    assert await resolve_status(bot, registered, cache=cache) is AccountStatus.BANNED


async def test_resolve_status_reports_none_for_an_unknown_id(
    bot,
    cache: StatusCache,
) -> None:
    assert await resolve_status(bot, UNKNOWN_ID, cache=cache) is AccountStatus.NONE


# ── is_registered ─────────────────────────────────────────────────────────────

async def test_is_registered_passes_an_active_account(
    interaction,
    registered: int,
) -> None:
    predicate = check_predicate(is_registered())

    assert await predicate(interaction) is True


async def test_is_registered_refuses_an_unregistered_user(
    interaction,
) -> None:
    predicate = check_predicate(is_registered())

    with pytest.raises(NotRegisteredError):
        await predicate(interaction)


async def test_is_registered_refuses_a_deleted_account(
    interaction,
    service: AccountService,
    registered: int,
) -> None:
    await service.unregister(registered)
    predicate = check_predicate(is_registered())

    with pytest.raises(RestoreRequiredError):
        await predicate(interaction)


async def test_is_registered_refuses_a_banned_player(
    interaction,
    service: AccountService,
    registered: int,
) -> None:
    await service.ban(registered, reason="cheating", banned_by=1)
    predicate = check_predicate(is_registered())

    with pytest.raises(AccountBannedError):
        await predicate(interaction)


async def test_the_refusal_names_the_invoking_player(
    interaction,
) -> None:
    predicate = check_predicate(is_registered())

    with pytest.raises(NotRegisteredError) as raised:
        await predicate(interaction)

    assert raised.value.player_id == interaction.user.id


# ── has_status ────────────────────────────────────────────────────────────────

async def test_has_status_passes_the_allowed_status(
    interaction,
) -> None:
    # /start's guard: the user must not have an account.
    predicate = check_predicate(has_status(AccountStatus.NONE))

    assert await predicate(interaction) is True


async def test_has_status_refuses_a_status_outside_the_set(
    interaction,
    registered: int,
) -> None:
    predicate = check_predicate(has_status(AccountStatus.NONE))

    with pytest.raises(AlreadyRegisteredError):
        await predicate(interaction)


async def test_has_status_accepts_several_statuses(
    interaction,
    registered: int,
) -> None:
    predicate = check_predicate(
        has_status(AccountStatus.NONE, AccountStatus.ACTIVE)
    )

    assert await predicate(interaction) is True


async def test_has_status_refuses_a_banned_player_it_did_not_allow(
    interaction,
    service: AccountService,
    registered: int,
) -> None:
    # BANNED is never implicitly allowed, so every lifecycle command
    # refuses a banned ID.
    await service.ban(registered, reason="cheating", banned_by=1)
    predicate = check_predicate(has_status(AccountStatus.ACTIVE))

    with pytest.raises(AccountBannedError):
        await predicate(interaction)


async def test_has_status_can_allow_banned_explicitly(
    interaction,
    service: AccountService,
    registered: int,
) -> None:
    # Possible, and means what it says — no lifecycle command does it.
    await service.ban(registered, reason="cheating", banned_by=1)
    predicate = check_predicate(has_status(AccountStatus.BANNED))

    assert await predicate(interaction) is True


@pytest.mark.parametrize(
    ("required", "error"),
    [
        (AccountStatus.NONE,    AlreadyRegisteredError),
        (AccountStatus.DELETED, AlreadyRegisteredError),
    ],
)
async def test_the_error_reports_the_actual_status_not_the_wanted_one(
    interaction,
    registered: int,
    required:   AccountStatus,
    error:      type[Exception],
) -> None:
    # The refusal tells the player what state they are in, which is the
    # information they can act on.
    predicate = check_predicate(has_status(required))

    with pytest.raises(error):
        await predicate(interaction)


async def test_has_status_refuses_a_deleted_account_where_active_is_wanted(
    interaction,
    service: AccountService,
    registered: int,
) -> None:
    # The deletion guard against an already-deleted account.
    await service.unregister(registered)
    predicate = check_predicate(has_status(AccountStatus.ACTIVE))

    with pytest.raises(RestoreRequiredError):
        await predicate(interaction)


async def test_has_status_refuses_an_unregistered_user_where_deleted_is_wanted(
    interaction,
) -> None:
    # /restore's guard: nothing to restore.
    predicate = check_predicate(has_status(AccountStatus.DELETED))

    with pytest.raises(NotRegisteredError):
        await predicate(interaction)


# ── Ban Reasons ───────────────────────────────────────────────────────────────

async def test_a_ban_refusal_carries_the_reason(
    interaction,
    service: AccountService,
    registered: int,
) -> None:
    # `AccountBannedEmbed` renders the reason, so the refusal has to carry
    # it — a check that only knew "banned" would show the player a blank
    # explanation.
    await service.ban(registered, reason="cheating", banned_by=1)
    predicate = check_predicate(is_registered())

    with pytest.raises(AccountBannedError) as raised:
        await predicate(interaction)

    assert raised.value.reason == "cheating"


async def test_has_status_refusals_carry_the_ban_reason(
    interaction,
    service: AccountService,
    registered: int,
) -> None:
    await service.ban(registered, reason="botting", banned_by=1)
    predicate = check_predicate(has_status(AccountStatus.ACTIVE))

    with pytest.raises(AccountBannedError) as raised:
        await predicate(interaction)

    assert raised.value.reason == "botting"


async def test_a_ban_refusal_survives_a_failed_reason_lookup(
    interaction,
    service: AccountService,
    registered: int,
    monkeypatch,
) -> None:
    # A refusal that cannot load its reason must still be a refusal, not a
    # generic internal error — the embed simply drops its reason block.
    await service.ban(registered, reason="cheating", banned_by=1)

    from api.accounts.service import AccountService as ServiceClass

    async def explode(self, player_id, /):
        raise RuntimeError("database is on fire")

    monkeypatch.setattr(ServiceClass, "get_ban", explode)
    predicate = check_predicate(is_registered())

    with pytest.raises(AccountBannedError) as raised:
        await predicate(interaction)

    assert raised.value.reason is None


async def test_other_refusals_do_not_load_a_reason(
    interaction,
    bot,
) -> None:
    # Only the ban path pays for the extra read; an unregistered user's
    # refusal opens one session for the status and no more.
    predicate = check_predicate(is_registered())

    with pytest.raises(NotRegisteredError):
        await predicate(interaction)

    assert len(bot.services) == 1
