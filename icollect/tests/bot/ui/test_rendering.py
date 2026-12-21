"""
`PagedView`'s interaction lifecycle: answer, load, render, edit.

The order is the behaviour. Discord allows three seconds for a first
response, and two views used to query across seven methods before
answering, which worked only because the queries were fast. Pinning
the order here is what stops the next load being written above the
answer again.

The timeout cases go with it: `on_timeout` carries no interaction, so
disabling the controls only reaches the screen because `show_page`
kept the message its edit returned.

No real `Interaction` or `Message`: Discord is a gateway, and this
lifecycle reads only the response state and the edit.
"""
from __future__ import annotations

import pytest
from discord import (
    NotFound,
    Embed,
    ui,
)

from bot.ui.views.base import PagedView


class FakeIcons:
    def get_ui(self, name: str) -> str:
        return f":{name}:"


class FakeClient:
    def __init__(self) -> None:
        self.icons = FakeIcons()


class FakeMessage:
    def __init__(self) -> None:
        self.edits: list[dict] = []

    async def edit(self, **kwargs) -> None:
        self.edits.append(kwargs)


class FakeResponse:
    def __init__(self, *, done: bool = False) -> None:
        self.deferred = False
        self.edits:   list[dict] = []
        self.sent:    list[dict] = []
        self._done = done

    def is_done(self) -> bool:
        return self._done or self.deferred

    async def defer(self) -> None:
        self.deferred = True

    async def edit_message(self, **kwargs) -> None:
        self.edits.append(kwargs)

    async def send_message(self, **kwargs) -> None:
        self.sent.append(kwargs)


class FakeInteraction:
    def __init__(self, *, done: bool = False, missing: bool = False) -> None:
        self.client   = FakeClient()
        self.response = FakeResponse(done=done)
        self.message  = FakeMessage()
        self.edits:   list[dict] = []
        self._missing = missing

    async def edit_original_response(self, **kwargs) -> FakeMessage:
        if self._missing:
            raise NotFound(FakeHTTPResponse(), "Unknown Message")

        self.edits.append(kwargs)
        return self.message


class FakeHTTPResponse:
    """Enough of an `aiohttp` response for `NotFound` to be raised."""

    status = 404
    reason = "Not Found"


class StubPage:
    def __init__(self, icons: FakeIcons) -> None:
        self._icons = icons

    def build_embed(self) -> Embed:
        return Embed(description="stub")

    def build_items(self) -> list[ui.Item]:
        return [ui.Button(label="Only Control")]


class StubView(PagedView):
    """
    One page, and a `_load` that records when it ran.

    `answered_before_load` is the whole point: it reads the response
    state at the moment the load began, which is the ordering the base
    guarantees and nothing else can observe after the fact.
    """

    def __init__(self) -> None:
        super().__init__(timeout=None)
        self.loads = 0
        self.answered_before_load: list[bool] = []
        self._interaction = None

    async def _load(self) -> None:
        self.loads += 1
        self.answered_before_load.append(
            self._interaction.response.is_done()
        )

    def _current_page(self) -> StubPage:
        return StubPage(FakeIcons())

    async def show_page(self, interaction) -> None:
        self._interaction = interaction
        await super().show_page(interaction)


@pytest.fixture
def view() -> StubView:
    return StubView()


# ── Order ─────────────────────────────────────────────────────────────────────

async def test_the_interaction_is_answered_before_the_load_runs(view) -> None:
    interaction = FakeInteraction()

    await view.show_page(interaction)

    assert view.answered_before_load == [True]


async def test_a_press_that_has_not_responded_is_deferred(view) -> None:
    interaction = FakeInteraction()

    await view.show_page(interaction)

    assert interaction.response.deferred


async def test_an_already_deferred_interaction_is_not_deferred_again(
    view,
) -> None:
    interaction = FakeInteraction(done=True)

    await view.show_page(interaction)

    assert not interaction.response.deferred


# ── Edit ──────────────────────────────────────────────────────────────────────

async def test_a_page_is_put_on_screen_by_editing_never_by_sending(
    view,
) -> None:
    interaction = FakeInteraction()

    await view.show_page(interaction)

    assert len(interaction.edits) == 1
    assert interaction.response.edits == []
    assert interaction.response.sent  == []


async def test_the_rendered_page_carries_its_own_controls(view) -> None:
    interaction = FakeInteraction()

    await view.show_page(interaction)

    assert [item.label for item in view.children] == ["Only Control"]
    assert interaction.edits[0]["view"] is view


async def test_a_second_render_replaces_the_controls_rather_than_adding(
    view,
) -> None:
    interaction = FakeInteraction()

    await view.show_page(interaction)
    await view.show_page(interaction)

    assert len(view.children) == 1


async def test_a_dismissed_message_is_not_an_error(view) -> None:
    await view.show_page(FakeInteraction(missing=True))

    assert view._message is None


# ── Expiry ────────────────────────────────────────────────────────────────────

async def test_an_expired_view_disables_its_controls_on_the_message(
    view,
) -> None:
    interaction = FakeInteraction()
    await view.show_page(interaction)

    await view.on_timeout()

    assert all(item.disabled for item in view.children)
    assert interaction.message.edits == [{"view": view}]


async def test_a_view_that_never_rendered_expires_without_an_edit(
    view,
) -> None:
    await view.on_timeout()

    assert view._message is None
