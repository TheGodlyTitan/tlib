"""
`ListPage.build_pagination_items` against the pagination controls
promoted to `bot.ui` — the one existing consumer of the move.

No real `IconRegistry`: these controls only need `get_ui` to return
some string, and icon loading is `bot.icons`' own behaviour to
pin, not pagination's.
"""
from __future__ import annotations

from bot.ui import (
    PreviousPageButton,
    NextPageButton,
    ModalButton,
    JumpPageModal,
)
from bot.ui.pages.catalog import CatalogPage


class FakeIcons:
    def get_ui(self, name: str) -> str:
        return f":{name}:"

    def get_toggle(self, enabled: bool) -> str:
        return self.get_ui("toggle_on" if enabled else "toggle_off")


class ListingPage(CatalogPage):
    def __init__(self, row_count: int, page: int = 0) -> None:
        super().__init__(view=None, icons=FakeIcons(), page=page)
        self._rows = list(range(row_count))
        self.set_to: list[int] = []

    def get_rows(self) -> list:
        return self._rows

    async def turn_to(self, interaction, page: int) -> None:
        """Stands in for the view method a page hands over."""
        self.set_to.append(page)

    def controls(self) -> list:
        """The three controls, built the way a page builds them."""
        return self.build_pagination_items(self.turn_to)


def test_no_pagination_items_when_everything_fits_on_one_page() -> None:
    page = ListingPage(row_count=10)
    assert page.controls() == []


def test_build_pagination_items_returns_the_three_controls() -> None:
    page  = ListingPage(row_count=60, page=1)
    items = page.controls()

    assert [type(item) for item in items] == [
        PreviousPageButton,
        ModalButton,
        NextPageButton,
    ]
    assert isinstance(items[1]._modal, JumpPageModal)


async def test_previous_button_steps_back_a_page() -> None:
    page   = ListingPage(row_count=60, page=1)
    button = page.controls()[0]

    await button.callback(interaction=None)

    assert page.set_to == [0]


async def test_next_button_steps_forward_a_page() -> None:
    page   = ListingPage(row_count=60, page=1)
    button = page.controls()[2]

    await button.callback(interaction=None)

    assert page.set_to == [2]


async def test_jump_modal_submits_the_selected_page() -> None:
    page  = ListingPage(row_count=60, page=0)
    modal = page.controls()[1]._modal

    modal.page_select.component._values = ["2"]
    await modal.on_submit(interaction=None)

    assert page.set_to == [2]


# ── Jumping past twenty-five pages ────────────────────────────────────────────

# A select holds twenty-five options, so a longer listing could only
# ever offer its first twenty-five pages — leaving the jump control
# unable to reach page twenty-six on exactly the listing that most
# needs jumping. Past that it is a typed number instead.


class Deferring:
    """An interaction that only has to accept a bare defer."""

    class _Response:
        async def defer(self) -> None:
            pass

    response = _Response()


def jump_modal(pages: int, page: int = 0):
    """The jump modal a listing of `pages` pages builds."""
    return ListingPage(row_count=pages * 25, page=page).controls()[1]._modal


def fields(modal) -> list[str]:
    """The labels the modal actually renders."""
    return [item.text for item in modal.children]


def test_a_short_listing_offers_every_page_as_an_option() -> None:
    modal = jump_modal(pages=10)

    assert fields(modal) == ["Select a page"]
    assert len(modal.page_select.component.options) == 10


def test_a_listing_of_exactly_twenty_five_pages_still_uses_the_select() -> None:
    """The boundary, which is the half of it a select can still serve."""
    modal = jump_modal(pages=25)

    assert fields(modal) == ["Select a page"]
    assert len(modal.page_select.component.options) == 25


def test_a_longer_listing_asks_for_a_typed_number() -> None:
    modal = jump_modal(pages=26, page=3)

    assert fields(modal) == ["Page number"]
    assert modal.page_input.description == "1 to 26."
    assert modal.page_input.component.default == "4"


async def test_a_typed_page_is_jumped_to() -> None:
    page  = ListingPage(row_count=70 * 25, page=0)
    modal = page.controls()[1]._modal

    modal.page_input.component._value = "26"
    await modal.on_submit(interaction=None)

    assert page.set_to == [25]


async def test_a_typed_page_past_the_end_lands_on_the_last_one() -> None:
    """
    Clamped rather than refused. A modal cannot reject a value and
    reopen itself, and someone typing 999 on a seventy-page listing
    means the end.
    """
    page  = ListingPage(row_count=70 * 25, page=0)
    modal = page.controls()[1]._modal

    modal.page_input.component._value = "999"
    await modal.on_submit(interaction=None)

    assert page.set_to == [69]


async def test_a_typed_page_that_is_not_a_number_changes_nothing() -> None:
    page  = ListingPage(row_count=70 * 25, page=4)
    modal = page.controls()[1]._modal

    for typed in ("", "0", "abc", "-3"):
        modal.page_input.component._value = typed
        await modal.on_submit(interaction=Deferring())

    assert page.set_to == []
