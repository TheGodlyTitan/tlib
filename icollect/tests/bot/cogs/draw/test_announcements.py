"""
What a draw says, and where, once the player's settings are read.

The two followup messages go where their `NotifyTarget` names; the
broadcast, the artwork and the reveal are the three draw settings the
command reads in one go before it builds the result. The services
behind the cog here are the real ones over the test session, so every
setting is read out of a real row rather than handed in.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

import pytest

from database.repositories import SettingRepository
from .conftest import build_cog_config
from lib.enums import (
    NotifyTarget,
    Setting,
)

if TYPE_CHECKING:
    from database.types import AsyncSession
    from api.draw import DrawService
    from bot.cogs.draw.commands import DrawCommands


EARNED = Setting.ACHIEVEMENT_NOTIFICATIONS

# The "1 in N" cutoff this client announces at, as config states it.
# One in twenty is low enough that the suite's even fifths are all
# ordinary pulls, so only the narrowed pool below produces one the
# client would announce.
BROADCAST_THRESHOLD = 20


@pytest.fixture
async def drawn(service: DrawService, player):
    """A real committed draw, for the announcements to follow."""
    return await service.draw(player.id)


@pytest.fixture
def cog_config():
    """
    Override the suite's display config to switch broadcasts on.

    They ship off, and the cases below are about the player's
    preference narrowing a pull this client would have announced, so
    the client has to be announcing something first.
    """
    return build_cog_config(broadcast={
        "enabled":    True,
        "channel_id": 1234567890123456789,
        "threshold":  BROADCAST_THRESHOLD,
    })


@pytest.fixture
async def broadcastable(make_service, make_pools, player):
    """
    A pull rare enough for this client to announce.

    The rarity gate reads the print's real odds from the pool, so the
    pool is narrowed until the holo sits under the threshold and the
    common sits well over it.
    """
    service = make_service(
        pools = make_pools({"holo-4a": 0.01, "core-1": 0.99}),
        pity  = {"enabled": False},
    )
    return await service.draw_specific(player.id, "holo-4a")


class FakeAchievement:
    """
    Stands in for `AchievementDefinition`.

    `AchievementsEarnedEmbed` reads a name, a description and a
    reward off each; building the real definition would pull the
    whole achievements catalog into a suite about delivery. A None
    reward is the achievement that is its own reward, which is the
    case the embed renders with no field at all.
    """

    def __init__(self) -> None:
        self.name        = "First Draw"
        self.description = "Draw your first card."
        self.reward      = None


@pytest.fixture
def earned(cog: DrawCommands) -> list[FakeAchievement]:
    """
    Make every evaluation earn one achievement.

    The evaluation itself is `tests/api/achievements`' subject,
    and reaching it from here would need the candidate index and the
    whole definition catalog. What is replaced is only what the draw
    earned; the target is still read through the real service.
    """
    found = [FakeAchievement()]

    async def evaluate(player_id, event):
        return found

    cog._evaluate_achievements = evaluate
    return found


async def set_target(
    session:   AsyncSession,
    player_id: int,
    target:    NotifyTarget,
) -> None:
    """Record one player's choice of where to hear about an earning."""
    await SettingRepository(session).set_setting(player_id, EARNED, target)


# ── Achievements ──────────────────────────────────────────────────────────────

async def test_a_player_who_never_chose_is_sent_a_dm(
    cog:                 DrawCommands,
    command_interaction,
    drawn,
    earned,
) -> None:
    await cog._maybe_announce_achievements(command_interaction, drawn)

    assert len(command_interaction.user.dms) == 1
    assert not command_interaction.sent


async def test_a_player_on_the_channel_gets_a_followup(
    cog:                 DrawCommands,
    command_interaction,
    session:             AsyncSession,
    player,
    drawn,
    earned,
) -> None:
    await set_target(session, player.id, NotifyTarget.CHANNEL)

    await cog._maybe_announce_achievements(command_interaction, drawn)

    assert len(command_interaction.sent) == 1
    assert not command_interaction.user.dms


async def test_a_player_on_off_is_told_nothing(
    cog:                 DrawCommands,
    command_interaction,
    session:             AsyncSession,
    player,
    drawn,
    earned,
) -> None:
    await set_target(session, player.id, NotifyTarget.OFF)

    await cog._maybe_announce_achievements(command_interaction, drawn)

    assert not command_interaction.sent
    assert not command_interaction.user.dms


async def test_a_player_on_off_still_earns_the_achievement(
    cog:                 DrawCommands,
    command_interaction,
    session:             AsyncSession,
    player,
    drawn,
) -> None:
    """
    The evaluation runs before the setting is read.

    Switching the message off must not switch the earning off with
    it, so the read sits after the evaluation rather than in front
    of it.
    """
    evaluated: list = []

    async def evaluate(player_id, event):
        evaluated.append(player_id)
        return [FakeAchievement()]

    cog._evaluate_achievements = evaluate
    await set_target(session, player.id, NotifyTarget.OFF)

    await cog._maybe_announce_achievements(command_interaction, drawn)

    assert evaluated == [player.id]


async def test_a_draw_that_earns_nothing_reads_no_setting(
    cog:                 DrawCommands,
    command_interaction,
    drawn,
) -> None:
    # The target costs a query, so the draws that earn nothing must
    # not pay it.
    asked: list = []

    async def evaluate(player_id, event):
        return []

    async def target(player_id):
        asked.append(player_id)
        return NotifyTarget.DM

    cog._evaluate_achievements = evaluate
    cog._achievement_target    = target

    await cog._maybe_announce_achievements(command_interaction, drawn)

    assert not asked


async def test_a_closed_dm_falls_back_to_the_channel(
    cog:                 DrawCommands,
    command_interaction,
    earned,
    drawn,
) -> None:
    command_interaction.user.open_dms = False

    await cog._maybe_announce_achievements(command_interaction, drawn)

    assert len(command_interaction.sent) == 1


# ── Level-Ups ─────────────────────────────────────────────────────────────────

async def test_a_draw_that_levelled_nobody_announces_nothing(
    cog:                 DrawCommands,
    command_interaction,
    drawn,
) -> None:
    await cog._maybe_announce_level_up(command_interaction, drawn)

    assert not command_interaction.sent
    assert not command_interaction.user.dms


# ── Broadcasts ────────────────────────────────────────────────────────────────

async def test_a_rare_pull_is_announced_by_default(
    cog:                 DrawCommands,
    draw_bot,
    command_interaction,
    broadcastable,
) -> None:
    await cog._maybe_broadcast(
        command_interaction.user,
        broadcastable,
        await cog._load_settings(command_interaction.user.id),
    )

    assert draw_bot.channel.sent


async def test_a_player_who_turned_broadcasts_off_is_not_announced(
    cog:                 DrawCommands,
    draw_bot,
    command_interaction,
    session:             AsyncSession,
    player,
    broadcastable,
) -> None:
    await SettingRepository(session).set_setting(
        player.id,
        Setting.DRAW_BROADCAST,
        False,
    )

    await cog._maybe_broadcast(
        command_interaction.user,
        broadcastable,
        await cog._load_settings(player.id),
    )

    assert not draw_bot.channel.sent


async def test_an_ordinary_pull_is_not_announced_whatever_the_setting(
    cog:                 DrawCommands,
    draw_bot,
    command_interaction,
    drawn,
) -> None:
    # The rarity gate is this client's and is asked first, so leaving
    # broadcasts on does not put every common pull in the channel.
    await cog._maybe_broadcast(
        command_interaction.user,
        drawn,
        await cog._load_settings(command_interaction.user.id),
    )

    assert not draw_bot.channel.sent


# ── The One Read ──────────────────────────────────────────────────────────────

async def test_a_draw_reads_the_players_settings_once(
    cog:                 DrawCommands,
    command_interaction,
    session:             AsyncSession,
    statements:          list[str],
    player,
) -> None:
    """
    Three settings, one query.

    The three draw settings are read in three different places while
    a result goes up, so reading each where it is used would cost
    three round trips on the hot path. The count is of statements
    against `player_settings`, which is the table all three live in.
    """
    statements.clear()
    await cog._send_draw(command_interaction)

    reads = [
        statement for statement in statements
        if statement.lstrip().upper().startswith("SELECT")
        and "player_settings" in statement
    ]

    assert len(reads) == 1
