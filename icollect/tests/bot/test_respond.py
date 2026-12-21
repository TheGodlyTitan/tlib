"""
What `respond` hands each of the two Discord sinks.

The sinks do not take the same keywords. `InteractionResponse.
send_message` deletes a message for you with `delete_after`;
`Webhook.send`, which every deferred reply goes through, has no such
parameter and raises `TypeError` when handed one — in production
only, since every hand-written followup double in this suite accepts
`**kwargs` and would take anything.

So the doubles here bind what they are given against the real
discord.py signatures instead, and a keyword added to `respond`
without checking both sinks fails here rather than on a button press.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
import inspect
import io

import pytest
from discord import (
    InteractionResponse,
    Webhook,
    Embed,
    File,
    ui,
)

from bot.utils.respond import respond

if TYPE_CHECKING:
    from typing import Any


def check_signature(method, kwargs: dict[str, Any]) -> None:
    """
    Raise unless the real discord.py `method` accepts `kwargs`.

    `self` is bound to None: only the names are under test, and
    binding never calls anything.

    Parameters
    ----------
    method
        The unbound sink method `respond` reaches in production.
    kwargs : `dict[str, Any]`
        What `respond` passed to the double standing in for it.
    """
    inspect.signature(method).bind(None, **kwargs)


class FakeMessage:
    """What a followup hands back, recording its own deletion."""

    def __init__(self) -> None:
        self.delay: float | None = None
        self.deleted = False

    async def delete(self, *, delay: float | None = None) -> None:
        self.deleted = True
        self.delay   = delay


class FakeResponse:
    """Records a direct reply, in place of `InteractionResponse`."""

    def __init__(self, interaction: FakeInteraction) -> None:
        self._interaction = interaction

    def is_done(self) -> bool:
        return self._interaction.deferred

    async def send_message(self, **kwargs) -> None:
        check_signature(InteractionResponse.send_message, kwargs)
        self._interaction.sent.append(kwargs)


class FakeFollowup:
    """Records a deferred reply, in place of the followup webhook."""

    def __init__(self, interaction: FakeInteraction) -> None:
        self._interaction = interaction

    async def send(self, **kwargs) -> FakeMessage:
        check_signature(Webhook.send, kwargs)
        self._interaction.sent.append(kwargs)
        return self._interaction.message


class FakeInteraction:
    """
    Stands in for `discord.Interaction`: Discord is a gateway.

    Attributes
    ----------
    deferred : `bool`
        Which sink `respond` picks.
    sent : `list[dict]`
        One entry per reply, whichever sink sent it.
    message : `FakeMessage`
        What the followup sink returns, and what a timed reply deletes.
    """

    def __init__(self, deferred: bool) -> None:
        self.deferred = deferred
        self.sent: list[dict] = []
        self.message  = FakeMessage()
        self.response = FakeResponse(self)
        self.followup = FakeFollowup(self)


@pytest.fixture
def payload() -> dict[str, Any]:
    """Every optional argument `respond` forwards, all at once."""
    return {
        "embed":   Embed(title = "Graded"),
        "content": "You got a grade.",
        "file":    File(io.BytesIO(b""), filename = "card.png"),
        "view":    ui.View(),
    }


# ── Signature conformance ─────────────────────────────────────────────────────

async def test_a_deferred_reply_passes_only_what_the_webhook_takes(
    payload,
) -> None:
    interaction = FakeInteraction(deferred = True)

    await respond(interaction, delete_after = 15.0, **payload)

    assert interaction.sent


async def test_a_direct_reply_passes_only_what_the_response_takes(
    payload,
) -> None:
    interaction = FakeInteraction(deferred = False)

    await respond(interaction, delete_after = 15.0, **payload)

    assert interaction.sent


# ── Timed replies ─────────────────────────────────────────────────────────────

async def test_a_deferred_reply_deletes_the_message_it_got_back() -> None:
    interaction = FakeInteraction(deferred = True)

    await respond(interaction, content = "Graded.", delete_after = 15.0)

    assert (interaction.message.deleted, interaction.message.delay) == (
        True, 15.0,
    )


async def test_a_direct_reply_leaves_the_deletion_to_discord() -> None:
    interaction = FakeInteraction(deferred = False)

    await respond(interaction, content = "Graded.", delete_after = 15.0)

    assert interaction.sent[0]["delete_after"] == 15.0


async def test_an_untimed_reply_is_left_on_screen() -> None:
    interaction = FakeInteraction(deferred = True)

    await respond(interaction, content = "Graded.")

    assert not interaction.message.deleted
