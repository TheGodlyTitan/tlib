"""
A component or a submission that raises is answered.

`View.on_error` and `Modal.on_error` log to the library's own logger
and return, which leaves the interaction unanswered and Discord
showing "This interaction failed". `BaseView` and `BaseModal` route it
through `resolve_response_embed` instead, the same resolver every
cog's command handler uses.

The two structural cases are the ones that regress: a view or modal
added later without the base reads exactly like one with it until
something raises in production.

No real `Interaction`: Discord is a gateway, and `on_error` reads only
the client, the user and the response state.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from pathlib import Path
import importlib
import inspect
import pkgutil

import pytest
from discord import app_commands, ui

from bot.embeds import UnexpectedErrorEmbed
from bot.ui.modals.generics import BaseModal
from bot.ui.views.base import BaseView
import bot.ui.modals as modals
import bot.ui.views as views

if TYPE_CHECKING:
    from discord import Embed


class FakeIcons:
    def get_ui(self, name: str) -> str:
        return f":{name}:"


class FakeClient:
    def __init__(self) -> None:
        self.icons = FakeIcons()


class FakeUser:
    name = "player"
    id   = 1


class FakeResponse:
    def __init__(self, *, done: bool = False) -> None:
        self.sent: list[dict] = []
        self._done = done

    def is_done(self) -> bool:
        return self._done

    async def send_message(self, **kwargs) -> None:
        self.sent.append(kwargs)


class FakeFollowup:
    def __init__(self) -> None:
        self.sent: list[dict] = []

    async def send(self, **kwargs) -> None:
        self.sent.append(kwargs)


class FakeInteraction:
    def __init__(self, *, done: bool = False) -> None:
        self.client   = FakeClient()
        self.user     = FakeUser()
        self.command  = None
        self.response = FakeResponse(done=done)
        self.followup = FakeFollowup()

    @property
    def answers(self) -> list[Embed]:
        """Every embed either response path was handed."""
        return [
            call["embed"]
            for call in (*self.response.sent, *self.followup.sent)
            if "embed" in call
        ]


# ── Answering ─────────────────────────────────────────────────────────────────

async def test_a_failed_component_is_answered_with_an_error_embed() -> None:
    interaction = FakeInteraction()

    await BaseView().on_error(interaction, RuntimeError("boom"), ui.Button())

    assert [type(embed) for embed in interaction.answers] == [
        UnexpectedErrorEmbed,
    ]


async def test_a_failed_submission_is_answered_with_an_error_embed() -> None:
    interaction = FakeInteraction()

    await BaseModal(title="x").on_error(interaction, RuntimeError("boom"))

    assert [type(embed) for embed in interaction.answers] == [
        UnexpectedErrorEmbed,
    ]


async def test_an_answered_component_is_answered_through_the_followup() -> None:
    interaction = FakeInteraction(done=True)

    await BaseView().on_error(interaction, RuntimeError("boom"), ui.Button())

    assert interaction.response.sent == []
    assert len(interaction.followup.sent) == 1


async def test_a_refusal_that_already_replied_is_not_replied_to_twice() -> None:
    """
    A gate refuses by answering the interaction and returning False,
    which surfaces as a bare `CheckFailure`. The resolver returns None
    for one, and answering anyway would put two messages on one
    interaction.
    """
    interaction = FakeInteraction()

    await BaseView().on_error(
        interaction, app_commands.CheckFailure("refused"), ui.Button(),
    )

    assert interaction.answers == []


# ── Coverage ──────────────────────────────────────────────────────────────────
#
# Walks the modules rather than the package's re-exports, so a view or
# modal that was never added to an `__all__` is still covered.

def _declared(package, base: type) -> list[type]:
    """Every subclass of `base` declared in a module of `package`."""
    found = []
    root  = Path(package.__file__).parent

    for info in pkgutil.walk_packages([str(root)], f"{package.__name__}."):
        module = importlib.import_module(info.name)
        found.extend(
            obj
            for obj in vars(module).values()
            if inspect.isclass(obj)
            and obj.__module__ == info.name
            and issubclass(obj, base)
        )

    return found


@pytest.mark.parametrize(
    "view", _declared(views, ui.View), ids=lambda cls: cls.__name__
)
def test_every_view_answers_its_own_failures(view: type) -> None:
    assert issubclass(view, BaseView), (
        f"{view.__name__} extends ui.View directly, so a callback that "
        f"raises on it leaves the interaction unanswered. Extend "
        f"BaseView, or PagedView if it pages."
    )


@pytest.mark.parametrize(
    "modal", _declared(modals, ui.Modal), ids=lambda cls: cls.__name__
)
def test_every_modal_answers_its_own_failures(modal: type) -> None:
    assert issubclass(modal, BaseModal), (
        f"{modal.__name__} extends ui.Modal directly, so a submission "
        f"that raises on it leaves the interaction unanswered. Extend "
        f"BaseModal, or CallbackModal if it reports one payload."
    )
