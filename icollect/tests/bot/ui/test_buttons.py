"""
Every shared button in `bot.ui.buttons`, constructed and
clicked.

Construction is most of what there is to get wrong in a thin
`ui.Button` subclass — a wrong `super()` signature or an icon key that
no longer resolves — and the cogs that build them would each only
notice their own. The two that carry a payload are checked for
handing it back.

No real `IconRegistry`: these buttons only need an emoji lookup to
return some string, and icon loading is `bot.icons`' own
behaviour to pin.
"""
from __future__ import annotations

import pytest

from bot.ui import (
    BackButton,
    CallbackButton,
    ChallengeButton,
    EditWishesButton,
    ExitButton,
    ModalButton,
    NextPageButton,
    OptionsButton,
    PreviousPageButton,
    ResetButton,
    RevealButton,
    SummaryButton,
    WishlistButton,
)
from lib.enums import PokeBall


class FakeIcons:
    def get_ui(self, name: str) -> str:
        return f":{name}:"

    def get_toggle(self, enabled: bool) -> str:
        return self.get_ui("toggle_on" if enabled else "toggle_off")

    def get_pokeball(self, ball: PokeBall) -> str:
        return f":{ball.value}:"


ICONS = FakeIcons()
CARD  = object()
BALL  = next(iter(PokeBall))


async def noop(*args) -> None:
    pass


# The whole shared set, each built the way a page would build it.
EVERY_BUTTON = (
    CallbackButton(noop, emoji=":x:"),
    ModalButton(None),
    BackButton(ICONS, noop),
    ExitButton(ICONS),
    OptionsButton(None, ICONS),
    ResetButton(noop, ICONS),
    SummaryButton(noop, ICONS),
    WishlistButton(ICONS, CARD, noop),
    EditWishesButton(ICONS, noop),
    RevealButton(ICONS, noop),
    ChallengeButton(ICONS, BALL, noop),
    PreviousPageButton(ICONS, 0, noop),
    NextPageButton(ICONS, 0, 3, noop),
)


@pytest.mark.parametrize(
    "button",
    EVERY_BUTTON,
    ids = [type(button).__name__ for button in EVERY_BUTTON],
)
def test_every_shared_button_resolves_its_icon(button) -> None:
    # ModalButton is the one whose emoji is genuinely optional.
    if type(button) is ModalButton:
        pytest.skip("emoji is optional on ModalButton")

    assert button.emoji is not None


async def test_challenge_button_hands_back_its_option() -> None:
    seen = []
    await ChallengeButton(ICONS, BALL, _record(seen)).callback(None)

    assert seen == [(None, BALL)]


async def test_wishlist_button_hands_back_its_card() -> None:
    seen = []
    await WishlistButton(ICONS, CARD, _record(seen)).callback(None)

    assert seen == [(None, CARD)]


def _record(seen: list) -> object:
    async def record(*args) -> None:
        seen.append(args)

    return record
