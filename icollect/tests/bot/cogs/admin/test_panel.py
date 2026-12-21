"""
The panel's chrome and its two gates on an irreversible action.

Nothing here touches Discord's gateway, but every subject is a component
tree: the control row's order, which actions one player's status admits,
and whether the delete modal can be satisfied without typing the word.
The last is the only thing standing between a select option and a purge.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from discord import utils
import pytest

from api.accounts import AccountStatus

from bot.ui import (
    PlayerInspectorPage,
    AdminSection,
    PlayerAction,
    AdminPage,
)
from bot.ui import (
    LabelledSelect,
    ExitButton,
    DeleteModal,
)
from api.moderation import PlayerRecord

if TYPE_CHECKING:
    from datetime import datetime


# ── Doubles ───────────────────────────────────────────────────────────────────
#
# A registry and a view, both standing in for objects that need a live
# Discord client to build. Every icon resolves to the same emoji, because
# no test here asserts which one a control carries.

class FakeIcons:
    def get_ui(self, key: str) -> str:
        return "\N{GEAR}"

    def get_toggle(self, enabled: bool) -> str:
        return self.get_ui("toggle_on" if enabled else "toggle_off")


class FakeView:
    """Carries only the callbacks a page binds to its components."""

    async def go_section(self, interaction, section) -> None: ...

    async def go_scope(self, interaction, scope) -> None: ...

    async def go_back(self, interaction) -> None: ...

    async def refresh(self, interaction) -> None: ...

    async def run_action(self, interaction, action) -> None: ...

    async def inspect_player_id(self, interaction, player_id) -> None: ...


# ── Helpers ───────────────────────────────────────────────────────────────────

REGISTERED = utils.utcnow()
"""No test here reads the value; `registered_at` only has to be set."""


def build_record(
    status:        AccountStatus,
    registered_at: datetime | None = None,
    **overrides,
) -> PlayerRecord:
    """One player record, registered unless told otherwise."""
    return PlayerRecord(
        player_id     = 300011770540589058,
        status        = status,
        registered_at = registered_at,
        **overrides,
    )


def labels(items) -> list[str]:
    """The label of every control on the control row, left to right."""
    return [
        item.label for item in items
        if getattr(item, "row", None) == AdminPage.CONTROL_ROW
    ]


@pytest.fixture
def icons() -> FakeIcons:
    return FakeIcons()


@pytest.fixture
def view() -> FakeView:
    return FakeView()


# ── Control Row ───────────────────────────────────────────────────────────────

def test_the_control_panel_leads_with_close_not_back(view, icons) -> None:
    page = AdminPage(view, icons, section=None)

    assert labels(page.build_items()) == ["Close", "Refresh"]


def test_a_subpage_leads_with_back_and_offers_no_close(view, icons) -> None:
    page = AdminPage(view, icons, section=AdminSection.OPERATIONS)
    items = page.build_items()

    assert labels(items) == ["Back", "Refresh"]
    assert not any(isinstance(item, ExitButton) for item in items)


def test_only_the_control_panel_carries_the_section_select(view, icons) -> None:
    """
    The select was on all seven pages, which made the same jump reachable
    two ways on every screen. A subpage reaches it through Back instead.
    """
    hub     = AdminPage(view, icons, section=None)
    subpage = AdminPage(view, icons, section=AdminSection.BOT)

    def section_selects(page) -> list[LabelledSelect]:
        # One select class serves every labelled option set now, so the
        # jump is told from the inspector's action select by what it
        # offers rather than by its type.
        return [
            item for item in page.build_items()
            if isinstance(item, LabelledSelect)
            and item.placeholder == "Jump to a section..."
        ]

    assert section_selects(hub)
    assert not section_selects(subpage)


def test_a_page_navigation_button_lands_right_of_refresh(view, icons) -> None:
    record = build_record(AccountStatus.ACTIVE, registered_at=REGISTERED)
    page   = PlayerInspectorPage(view, icons, record)

    assert labels(page.build_items()) == ["Back", "Refresh", "Search"]


# ── Available Actions ─────────────────────────────────────────────────────────

def test_an_id_with_no_account_is_still_bannable(view, icons) -> None:
    """
    A ban is recorded against the Discord ID with no foreign key to
    `players`, and an ID with no account is exactly the one an admin most
    needs to ban.
    """
    record = build_record(AccountStatus.NONE)
    page   = PlayerInspectorPage(view, icons, record)

    assert page._available_actions() == [PlayerAction.BAN]


def test_an_active_account_offers_delete_and_not_restore(view, icons) -> None:
    record = build_record(AccountStatus.ACTIVE, registered_at=REGISTERED)
    page   = PlayerInspectorPage(view, icons, record)

    actions = page._available_actions()

    assert PlayerAction.DELETE in actions
    assert PlayerAction.RESTORE not in actions
    assert PlayerAction.UNBAN not in actions


def test_a_deleted_account_offers_both_restore_and_delete(view, icons) -> None:
    """
    Delete stays, because a soft-deleted row is still purgeable and the
    permanence choice lives in the modal rather than in two options.
    """
    record = build_record(AccountStatus.DELETED, registered_at=REGISTERED)
    page   = PlayerInspectorPage(view, icons, record)

    actions = page._available_actions()

    assert PlayerAction.RESTORE in actions
    assert PlayerAction.DELETE in actions


def test_a_banned_account_offers_unban(view, icons) -> None:
    record = build_record(AccountStatus.BANNED, registered_at=REGISTERED)
    page   = PlayerInspectorPage(view, icons, record)

    assert PlayerAction.UNBAN in page._available_actions()


def test_economy_actions_need_an_account_row(view, icons) -> None:
    unregistered = PlayerInspectorPage(
        view, icons, build_record(AccountStatus.NONE)
    )._available_actions()
    registered = PlayerInspectorPage(
        view, icons, build_record(AccountStatus.ACTIVE, registered_at=REGISTERED)
    )._available_actions()

    assert PlayerAction.BALANCE not in unregistered
    assert PlayerAction.BALANCE in registered


# ── Delete Confirmation ───────────────────────────────────────────────────────
#
# The modal replaced an arm-then-fire pair of buttons, so these are the
# only check left that a purge cannot be reached by pressing one thing
# twice.

async def submit(interaction, request) -> None: ...


def build_modal(typed: str, permanence: str | None = None) -> DeleteModal:
    """One submitted delete modal, as Discord would hand it back."""
    modal = DeleteModal(on_submit=submit)
    modal.confirm.component._value = typed

    if permanence is not None:
        modal.permanence.component._values = [permanence]

    return modal


def test_the_wrong_confirmation_word_deletes_nothing() -> None:
    assert build_modal("delet", "permanent")._read() is None
    assert build_modal("deleted", "permanent")._read() is None
    assert build_modal("", "permanent")._read() is None


def test_the_confirmation_word_ignores_case_and_space() -> None:
    assert build_modal("  delete  ")._read() is False


def test_permanence_defaults_to_the_restorable_path() -> None:
    """
    An admin who confirms without touching the select has soft-deleted a
    restorable account, never purged one.
    """
    assert build_modal("DELETE")._read() is False


def test_a_purge_needs_the_permanent_option_and_the_word() -> None:
    assert build_modal("DELETE", "permanent")._read() is True
    assert build_modal("DELETE", "soft")._read() is False
