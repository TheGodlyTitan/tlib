"""
Where `notify` puts a message, for each target a player can pick.

Both halves of the fallback matter and neither is visible from the
other: a DM that lands must not also answer the interaction, and one
that cannot be delivered must. A test that only counted messages
would pass on a helper that sent both.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

import pytest
from discord import (
    HTTPException,
    Embed,
)

from bot.utils.notify import notify
from lib.enums import NotifyTarget

if TYPE_CHECKING:
    from typing import Any


class FakeUser:
    """Stands in for the player's DM channel: Discord is a gateway."""

    def __init__(self, *, open_dms: bool = True) -> None:
        self.id       = 500_001
        self.name     = "Tester"
        self.open_dms = open_dms
        self.sent: list[dict] = []

    async def send(self, **kwargs: Any) -> None:
        if not self.open_dms:
            raise HTTPException(_FakeClosed(), "cannot send to this user")
        self.sent.append(kwargs)


class _FakeClosed:
    """The response `HTTPException` reads its status off."""

    status = 403
    reason = "Forbidden"


class FakeResponse:
    def __init__(self, interaction: FakeInteraction) -> None:
        self._interaction = interaction

    def is_done(self) -> bool:
        return True

    async def send_message(self, **kwargs: Any) -> None:
        self._interaction.answered.append(kwargs)


class FakeFollowup:
    def __init__(self, interaction: FakeInteraction) -> None:
        self._interaction = interaction

    async def send(self, **kwargs: Any) -> None:
        self._interaction.answered.append(kwargs)
        return None


class FakeInteraction:
    """
    Stands in for `discord.Interaction`.

    Attributes
    ----------
    answered : `list[dict]`
        One entry per message sent on the interaction itself, which is
        the channel path.
    """

    def __init__(self, *, open_dms: bool = True) -> None:
        self.user     = FakeUser(open_dms = open_dms)
        self.answered: list[dict] = []
        self.response = FakeResponse(self)
        self.followup = FakeFollowup(self)


@pytest.fixture
def embed() -> Embed:
    return Embed(title = "Level 4")


# ── Off ───────────────────────────────────────────────────────────────────────

async def test_off_sends_nothing_anywhere(embed: Embed) -> None:
    interaction = FakeInteraction()

    await notify(interaction, embed = embed, target = NotifyTarget.OFF)

    assert not interaction.answered
    assert not interaction.user.sent


# ── Channel ───────────────────────────────────────────────────────────────────

async def test_channel_answers_the_interaction(embed: Embed) -> None:
    interaction = FakeInteraction()

    await notify(interaction, embed = embed, target = NotifyTarget.CHANNEL)

    assert interaction.answered == [{"ephemeral": True, "embed": embed}]


async def test_channel_does_not_also_dm(embed: Embed) -> None:
    interaction = FakeInteraction()

    await notify(interaction, embed = embed, target = NotifyTarget.CHANNEL)

    assert not interaction.user.sent


# ── DM ────────────────────────────────────────────────────────────────────────

async def test_dm_reaches_the_player_directly(embed: Embed) -> None:
    interaction = FakeInteraction()

    await notify(interaction, embed = embed, target = NotifyTarget.DM)

    assert interaction.user.sent == [{"embed": embed}]


async def test_a_delivered_dm_does_not_also_answer_the_interaction(
    embed: Embed,
) -> None:
    interaction = FakeInteraction()

    await notify(interaction, embed = embed, target = NotifyTarget.DM)

    assert not interaction.answered


async def test_a_closed_dm_falls_back_to_the_channel(embed: Embed) -> None:
    # The player chose DM over the answer they were already getting,
    # so dropping it would take away something they asked for.
    interaction = FakeInteraction(open_dms = False)

    await notify(interaction, embed = embed, target = NotifyTarget.DM)

    assert interaction.answered == [{"ephemeral": True, "embed": embed}]
