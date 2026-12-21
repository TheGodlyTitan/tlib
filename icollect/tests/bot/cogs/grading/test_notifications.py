"""
The sweep that tells a player a card is back from the grader.

The branch worth pinning is the one a player cannot reach themselves:
a DM the bot is not allowed to send turns the setting off, and every
other delivery failure leaves it alone. A test that only counted DMs
would pass on a sweep that disabled the setting for a timeout.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from datetime import timedelta, datetime, UTC

import pytest

from bot.cogs.grading import GradingCogConfig
from bot.cogs.grading.commands import GradingCommands
from lib.enums import Setting

from .conftest import FakeUser

if TYPE_CHECKING:
    from typing import Awaitable, Callable
    from database.models import CardCopy
    from database.repositories import GradingRepository
    from api.grading import GradingService
    from .conftest import FakeBot


class ExplodingUser(FakeUser):
    """
    Raises something the sweep does not expect, in place of a DM.

    Named for what it does rather than what it stands in for, the way
    `ExplodingChannel` is: a `RuntimeError` out of `send` is not a
    Discord behaviour, it is the unhandled case.
    """

    async def send(self, **kwargs) -> None:
        raise RuntimeError("the gateway fell over")


async def seed(
    service:     GradingService,
    submissions: GradingRepository,
    make_owned:  Callable[..., Awaitable[CardCopy]],
    player_id:   int,
) -> CardCopy:
    """
    Submit one copy and age it past its finish time.

    Returns
    -------
    `CardCopy`
        The copy now sitting finished at the grader.
    """
    copy = await make_owned(player_id)
    slot = await service.submit(player_id, copy.tag)

    row = await submissions.get_submission(player_id, slot.submission.id)
    row.finishes_at = datetime.now(UTC) - timedelta(seconds=1)

    return copy


async def sweep(cog: GradingCommands) -> None:
    """Run one firing of the sweep, bypassing the loop's clock."""
    await GradingCommands._announce_finished.coro(cog)


@pytest.fixture
def dm_user(bot: FakeBot, registered: int) -> FakeUser:
    """
    The registered player, resolvable by the client and taking DMs.

    `registered` is seeded off the `user` fixture, so this is the same
    Discord ID the submissions below belong to.
    """
    created = FakeUser(registered)
    bot.users[registered] = created
    return created


# ── Delivery ──────────────────────────────────────────────────────────────────

async def test_a_finished_wait_is_announced_to_the_player(
    cog:         GradingCommands,
    service:     GradingService,
    submissions: GradingRepository,
    make_owned:  Callable[..., Awaitable[CardCopy]],
    dm_user:     FakeUser,
) -> None:
    copy = await seed(service, submissions, make_owned, dm_user.id)

    await sweep(cog)

    assert len(dm_user.dms) == 1
    assert f"#{copy.tag}" in dm_user.dms[0]["embed"].description


async def test_a_wait_still_running_is_not_announced(
    cog:        GradingCommands,
    service:    GradingService,
    make_owned: Callable[..., Awaitable[CardCopy]],
    dm_user:    FakeUser,
) -> None:
    copy = await make_owned(dm_user.id)
    await service.submit(dm_user.id, copy.tag)

    await sweep(cog)

    assert dm_user.dms == []


async def test_a_player_is_announced_to_once(
    cog:         GradingCommands,
    service:     GradingService,
    submissions: GradingRepository,
    make_owned:  Callable[..., Awaitable[CardCopy]],
    dm_user:     FakeUser,
) -> None:
    await seed(service, submissions, make_owned, dm_user.id)

    await sweep(cog)
    await sweep(cog)

    assert len(dm_user.dms) == 1


async def test_the_sweep_sends_nothing_while_the_extension_is_off(
    bot:         FakeBot,
    service:     GradingService,
    submissions: GradingRepository,
    make_owned:  Callable[..., Awaitable[CardCopy]],
    dm_user:     FakeUser,
) -> None:
    """
    A switched-off extension owes nothing, and does not spend the row.

    The stamp is what makes an announcement unrepeatable, so a sweep
    that read and stamped before checking the switch would consume
    every announcement the downtime covered.
    """
    off = GradingCommands(bot, GradingCogConfig(enabled=False))
    await seed(service, submissions, make_owned, dm_user.id)

    await sweep(off)

    assert dm_user.dms == []
    assert await submissions.get_unnotified() != []


# ── Undeliverable ─────────────────────────────────────────────────────────────

async def test_a_closed_dm_turns_the_setting_off(
    cog:         GradingCommands,
    bot:         FakeBot,
    service:     GradingService,
    submissions: GradingRepository,
    make_owned:  Callable[..., Awaitable[CardCopy]],
    registered:  int,
) -> None:
    bot.users[registered] = FakeUser(registered, closed=True)
    await seed(service, submissions, make_owned, registered)

    await sweep(cog)

    async with bot.api.settings() as settings:
        assert not await settings.is_enabled(
            registered, Setting.GRADING_NOTIFICATIONS,
        )


async def test_a_closed_dm_stops_the_next_card_being_announced(
    cog:         GradingCommands,
    bot:         FakeBot,
    service:     GradingService,
    submissions: GradingRepository,
    make_owned:  Callable[..., Awaitable[CardCopy]],
    registered:  int,
) -> None:
    """
    Turning the setting off is what the sweep acts on next time.

    Writing the setting and then going on reading it would be a
    change nothing honours, which is the failure the switch exists to
    prevent.
    """
    closed = FakeUser(registered, closed=True)
    bot.users[registered] = closed

    await seed(service, submissions, make_owned, registered)
    await sweep(cog)

    bot.users[registered] = FakeUser(registered)
    await seed(service, submissions, make_owned, registered)
    await sweep(cog)

    assert bot.users[registered].dms == []


async def test_a_transient_failure_leaves_the_setting_alone(
    cog:         GradingCommands,
    bot:         FakeBot,
    service:     GradingService,
    submissions: GradingRepository,
    make_owned:  Callable[..., Awaitable[CardCopy]],
    registered:  int,
) -> None:
    """
    A 500 is not the player declining to be messaged.

    Catching every `HTTPException` the same way would switch a player
    off for an outage they had nothing to do with.
    """
    bot.users[registered] = FakeUser(registered, broken=True)
    await seed(service, submissions, make_owned, registered)

    await sweep(cog)

    async with bot.api.settings() as settings:
        assert await settings.is_enabled(
            registered, Setting.GRADING_NOTIFICATIONS,
        )


async def test_a_player_the_client_cannot_resolve_is_dropped(
    cog:         GradingCommands,
    service:     GradingService,
    submissions: GradingRepository,
    make_owned:  Callable[..., Awaitable[CardCopy]],
    registered:  int,
) -> None:
    """
    A deleted Discord account does not take the sweep down with it.

    `fetch_user` raises `NotFound` for one, and an unhandled raise in
    the loop body would cost every announcement after it in the same
    firing.
    """
    await seed(service, submissions, make_owned, registered)

    await sweep(cog)

    assert await submissions.get_unnotified() == []


async def test_a_firing_that_raises_does_not_propagate(
    cog:         GradingCommands,
    bot:         FakeBot,
    service:     GradingService,
    submissions: GradingRepository,
    make_owned:  Callable[..., Awaitable[CardCopy]],
    registered:  int,
) -> None:
    """
    An unexpected error ends one firing, not the loop.

    `tasks.loop` cancels its task on an unhandled exception, so a
    sweep that let one through would stop announcing until the next
    restart.
    """
    bot.users[registered] = ExplodingUser(registered)
    await seed(service, submissions, make_owned, registered)

    await sweep(cog)
