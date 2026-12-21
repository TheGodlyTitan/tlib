"""
The copy page's contributed control, and the seam it arrives through.

The binder is the host here rather than the guest, which is new: it
renders a component another extension built and hands that extension
its own redraw. What this module pins is the half the binder is
answerable for — that an absent handle, a loaded one and one with
nothing to offer all leave the page coherent, and that what gets
handed over is the copy on screen and the view's real `refresh`. What
the control is and when it applies is grading's, and
`tests/bot/cogs/grading/test_copy_items.py` covers it.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from discord import ui

from bot.cogs.grading.commands import COG_NAME as GRADING_COG_NAME
from bot.cogs.binder.commands import GRADING_COG

from .conftest import FakeUser
from bot.ui import (
    PreviousPageButton,
    NextPageButton,
    BackButton,
    CopyPage,
)

if TYPE_CHECKING:
    from typing import Awaitable, Callable
    from api.collection import CopyHolding
    from bot.ui.types import ButtonCallback
    from .conftest import FakeBot, FakeInteraction


# A stand-in for the grading cog, which this suite has no reason to
# build: what it offers for a copy is grading's own behaviour and its
# own suite's subject. This one records what it was handed and returns
# whatever the test asked it to.
class FakeGradingCog:
    """Satisfies `BinderView.GradingCog`, and remembers the call."""

    def __init__(self, items: list[ui.Item] | None = None) -> None:
        self._items = items if items is not None else []
        self.holding:      CopyHolding | None    = None
        self.on_submitted: ButtonCallback | None = None

    def copy_items(
        self,
        holding:      CopyHolding,
        on_submitted: ButtonCallback,
    ) -> list[ui.Item]:
        self.holding      = holding
        self.on_submitted = on_submitted
        return list(self._items)


async def _open_copy(
    make_copy,
    load_holdings,
    view,
    interaction: FakeInteraction,
    grading = None,
) -> CopyPage:
    """Draw one owned copy's page, with whatever handle was given."""
    copy   = await make_copy("solo")
    binder = await view(load_holdings, grading=grading)
    holding = next(
        row for row in binder._rows() if row.copy.tag == copy.tag
    )

    await binder.go_copy(interaction, holding)
    page = binder._current_page()

    assert isinstance(page, CopyPage)
    return page


# ── Graceful Absence ──────────────────────────────────────────────────────────

async def test_the_copy_page_renders_its_three_controls_with_no_handle(
    make_copy,
    load_holdings,
    view,
    interaction: FakeInteraction,
) -> None:
    """
    Navigation only, and nothing that writes.

    There is no Refresh among them: every figure on the page is a fact
    about one copy, and the only thing that changes one is the control
    grading contributes — which redraws the page itself.
    """
    page  = await _open_copy(make_copy, load_holdings, view, interaction)
    items = page.build_items()

    assert len(items) == 3
    assert isinstance(items[0], BackButton)
    assert isinstance(items[1], PreviousPageButton)
    assert isinstance(items[2], NextPageButton)


async def test_a_handle_offering_nothing_reads_as_no_handle_at_all(
    make_copy,
    load_holdings,
    view,
    interaction: FakeInteraction,
) -> None:
    """
    An empty list and a missing cog have to be indistinguishable here.

    It is what lets a disabled extension, a graded copy and a copy
    committed elsewhere all be answered by `copy_items` returning
    nothing, rather than by the binder learning any of grading's
    rules.
    """
    bare = await _open_copy(make_copy, load_holdings, view, interaction)
    page = await _open_copy(
        make_copy, load_holdings, view, interaction,
        grading = FakeGradingCog([]),
    )

    assert len(page.build_items()) == len(bare.build_items())


# ── Contribution ──────────────────────────────────────────────────────────────

async def test_a_contributed_control_is_rendered_after_the_three(
    make_copy,
    load_holdings,
    view,
    interaction: FakeInteraction,
) -> None:
    offered = ui.Button(label="Grade")
    page    = await _open_copy(
        make_copy, load_holdings, view, interaction,
        grading = FakeGradingCog([offered]),
    )
    items = page.build_items()

    assert len(items) == 4
    assert items[-1] is offered


async def test_the_page_hands_grading_the_copy_it_is_rendering(
    make_copy,
    load_holdings,
    view,
    interaction: FakeInteraction,
) -> None:
    grading = FakeGradingCog()
    page    = await _open_copy(
        make_copy, load_holdings, view, interaction, grading=grading,
    )
    page.build_items()

    assert grading.holding is not None

    tag = grading.holding.copy.tag
    assert f"#{tag}" in page.build_embed().description


async def test_the_page_hands_grading_the_views_own_redraw(
    make_copy,
    load_holdings,
    view,
    interaction: FakeInteraction,
) -> None:
    """
    The callback has to be `BinderView.refresh` and not a page-local
    relay.

    The page is rebuilt on every render, so anything it closed over
    would be gone by the time a modal submitted from the control came
    back. `refresh` lives on the view, which outlives the page, and it
    already keeps the open copy by tag.
    """
    copy    = await make_copy("solo")
    grading = FakeGradingCog()
    binder  = await view(load_holdings, grading=grading)
    holding = next(
        row for row in binder._rows() if row.copy.tag == copy.tag
    )

    await binder.go_copy(interaction, holding)
    binder._current_page().build_items()

    assert grading.on_submitted == binder.refresh


# ── The Handle ────────────────────────────────────────────────────────────────

def test_the_binder_looks_for_the_name_grading_registers_under() -> None:
    """
    Nothing proves a `get_cog` name until the call returns None at
    runtime, so the two halves are asserted against each other here.
    """
    assert GRADING_COG == GRADING_COG_NAME


async def test_the_binder_resolves_the_grading_handle_per_invocation(
    make_copy,
    cog,
    bot: FakeBot,
    interaction: FakeInteraction,
) -> None:
    """
    Resolved on every `/binder` rather than held, so the admin switch
    takes effect on the next command instead of the next restart.
    """
    await make_copy("solo")
    grading = FakeGradingCog()
    bot.cogs[GRADING_COG] = grading

    await cog._show(interaction, interaction.user, is_self=True)

    assert interaction.view._grading is grading


async def test_somebody_elses_binder_is_handed_no_grading_handle(
    make_copy,
    cog,
    bot: FakeBot,
    interaction: FakeInteraction,
) -> None:
    """
    `View Cards` opens a collection the reader does not own, and the
    one control in the binder that writes must not be drawn on it.

    Withheld by the cog rather than refused by grading, so the copy
    page of somebody else's binder reads exactly like one in a
    deployment without the extension.
    """
    await make_copy("solo")
    bot.cogs[GRADING_COG] = FakeGradingCog()
    owner = FakeUser(interaction.user.id, name="Owner")

    interaction.user = FakeUser(owner.id + 1, name="Reader")
    await cog._show(interaction, owner, is_self=False)

    assert interaction.view._grading is None
