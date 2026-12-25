from __future__ import annotations
from typing import TYPE_CHECKING

from api.accounts import AccountStatus

from bot.embeds import PlayerInspectorEmbed

from .base import AdminPage
from ...buttons import ModalButton
from ...selects import LabelledSelect
from ...modals import PlayerIdModal
from ...types import (
    AdminSection,
    PlayerAction,
)

if TYPE_CHECKING:
    from discord import Embed, ui
    from bot.icons import IconRegistry
    from api.moderation import PlayerRecord
    from ..views.admin import AdminView


__all__ = (
    "PlayerInspectorPage",
)


class PlayerInspectorPage(AdminPage):
    """
    One player's state, and every action that can be taken on them.

    Never reached without a record. The section select opens an ID modal
    instead of this page, and the page is built from whatever that modal
    resolved, so there is no state where the inspector is showing nobody
    and its controls are live.

    Actions are a select, navigation is buttons
    ------------------------------------------
    The row of action buttons this replaced reflowed as a player's status
    changed: Unban appeared only for a banned account, which moved Delete
    one place to the right. An admin who had learned a position was
    pressing a different button on the next player. A select carries each
    action's own label, and the only buttons left are Back, Refresh and
    Search.

    What the select offers, rather than what exists
    ----------------------------------------------
    Unban appears only for a banned ID and Restore only for a deleted
    account, because offering a no-op invites the reading that it did
    something. Delete stays for a deleted account, since a soft-deleted
    row is still purgeable and its own modal carries that choice.

    Ban survives an ID with no account, because a ban is recorded against
    the Discord ID and has no foreign key to `players`. Those are exactly
    the IDs an admin most needs to ban.
    """

    ACTION_ROW = 1

    def __init__(
        self,
        view:       AdminView,
        icons:      IconRegistry,
        record:     PlayerRecord,
        avatar_url: str | None = None,
    ) -> None:
        super().__init__(view, icons, section=AdminSection.PLAYER)
        self._record     = record
        self._avatar_url = avatar_url

    # ── Build ─────────────────────────────────────────────────────────────────

    def build_embed(self) -> Embed:
        return PlayerInspectorEmbed(
            icons      = self._icons,
            record     = self._record,
            avatar_url = self._avatar_url,
        )

    def build_controls(self) -> list[ui.Item]:
        return [
            LabelledSelect(
                icons       = self._icons,
                rows        = self._available_actions(),
                on_click    = self._view.run_action,
                placeholder = "Take an action...",
                row         = self.ACTION_ROW,
            ),
        ]

    def build_navigation(self) -> list[ui.Item]:
        """
        The Search button, for looking up a second player in place.

        Navigation rather than an action, so it sits on the control row
        beside Back. Without it the only way to reach another player would
        be Back and then the section select again.
        """
        return [
            ModalButton(
                modal = PlayerIdModal(on_submit=self._view.inspect_player_id),
                emoji = self._icons.get_ui("user_search"),
                label = "Search",
                row   = self.CONTROL_ROW,
            ),
        ]

    # ── Actions ───────────────────────────────────────────────────────────────

    def _available_actions(self) -> list[PlayerAction]:
        """
        The actions this player's status admits, in display order.

        Returns
        -------
        `list[PlayerAction]`
            Ban always; the rest according to the record. Never empty, so
            the select is never disabled.
        """
        record  = self._record
        actions = [PlayerAction.BAN]

        if record.status is AccountStatus.BANNED:
            actions.append(PlayerAction.UNBAN)

        if record.exists:
            actions.append(PlayerAction.DELETE)
        if record.status is AccountStatus.DELETED:
            actions.append(PlayerAction.RESTORE)

        if record.exists:
            actions += [
                PlayerAction.BALANCE,
                PlayerAction.XP,
                PlayerAction.PITY,
            ]

        return actions
