from __future__ import annotations
from typing import TYPE_CHECKING

from discord import Embed, Color, utils

from api.accounts import AccountStatus

if TYPE_CHECKING:
    from bot.icons import IconRegistry
    from api.moderation import PlayerRecord


__all__ = (
    "PlayerInspectorEmbed",
)

STATUS_COLORS = {
    AccountStatus.ACTIVE:  Color.green(),
    AccountStatus.DELETED: Color.orange(),
    AccountStatus.BANNED:  Color.red(),
    AccountStatus.NONE:    Color.greyple(),
}


class PlayerInspectorEmbed(Embed):
    """
    One player's full state, reached only once an ID has been given.

    Coloured by status rather than uniformly, because the status is the
    field every other one is read in light of. A balance on a banned
    account means something different from the same balance on an active
    one.

    An ID with no account renders as one statement
    ----------------------------------------------
    No balances, no progress, no collection. Every one of those fields
    would read zero, and six zeroes look like a player who has done
    nothing rather than an ID that was never registered.

    A ban is the exception and is still shown, because a ban is recorded
    against the Discord ID with no foreign key to `players`. Hiding it
    would mean a moderation panel that cannot see a live ban.

    Zero balances are dropped
    -------------------------
    A currency the player holds none of says nothing, and the list is
    read to find what they do hold. A player holding nothing at all gets
    one line saying so rather than a column of zeroes.
    """

    def __init__(
        self,
        icons:      IconRegistry,
        record:     PlayerRecord,
        avatar_url: str | None = None,
    ) -> None:
        self._icons  = icons
        self._record = record

        super().__init__(
            description = self._build_description(),
            color       = STATUS_COLORS.get(record.status, Color.blurple()),
            timestamp   = utils.utcnow(),
        )

        if avatar_url is not None:
            self.set_thumbnail(url=avatar_url)

        if record.exists:
            self._build_fields(record)
        elif record.ban_reason is not None:
            self._add_ban(record)

    def _build_description(self) -> str:
        record = self._record
        icons  = self._icons

        lines = [
            f"> - {icons.get_ui('id_card')}  **ID:** `{record.player_id}`",
        ]

        if record.exists or record.status is AccountStatus.BANNED:
            lines.append(f"> - **Status:** `{record.status.label}`")

        if not record.exists:
            lines.append("> -# *No account exists for this ID.*")
        else:
            if record.registered_at is not None:
                lines.append(
                    f"> - **Registered:** "
                    f"{utils.format_dt(record.registered_at, 'R')}",
                )
            if record.deleted_at is not None:
                lines.append(
                    f"> - **Deleted:** "
                    f"{utils.format_dt(record.deleted_at, 'R')}",
                )

        return (
            "**```Player Inspector```**\n"
            f"> - {icons.get_ui('circle_user_round')} <@{record.player_id}>\n"
            + "\n".join(lines)
            + "\n\n"
        )

    def _build_fields(self, record: PlayerRecord) -> None:
        if record.ban_reason is not None:
            self._add_ban(record)

        self._add_balances(record)
        self._add_progress(record)
        self._add_activity(record)

    def _add_ban(self, record: PlayerRecord) -> None:
        lines = [f"- **Reason:** `{record.ban_reason}`"]

        if record.banned_by is not None:
            lines.append(f"- **By:** <@{record.banned_by}>")
        if record.banned_at is not None:
            when = utils.format_dt(record.banned_at, "R")
            lines.append(f"- **When:** {when}")

        self.add_field(
            name   = f"{self._icons.get_ui('shield_ban')}   Ban",
            value  = ">>> " + "\n".join(lines),
            inline = False,
        )

    def _add_balances(self, record: PlayerRecord) -> None:
        balances = record.balances or {}
        held     = [
            f"- {self._icons.get_currency(currency)}  "
            f"**{currency.label}:** `{amount:,}`"
            for currency, amount in balances.items()
            if amount
        ]

        value = ">>> " + "\n".join(held) if held else "> -# *Holds nothing.*"

        self.add_field(
            name   = f"{self._icons.get_ui('wallet')}   Balances",
            value  = value,
            inline = True,
        )

    def _add_progress(self, record: PlayerRecord) -> None:
        self.add_field(
            name   = f"{self._icons.get_ui('trending_up')}   Progress",
            value  = ">>> " + "\n".join([
                f"- **Level:** `{record.level}`",
                f"- **XP:** `{record.xp:,}`",
                f"- **Pity:** `{record.pity}`",
            ]),
            inline = True,
        )

    def _add_activity(self, record: PlayerRecord) -> None:
        lines = [
            f"- **Copies:** `{record.copies:,}`",
            f"- **Draws:** `{record.draws:,}`",
        ]

        if record.last_draw_at is not None:
            lines.append(
                f"- **Last draw:** {utils.format_dt(record.last_draw_at, 'R')}",
            )

        self.add_field(
            name   = f"{self._icons.get_ui('activity')}   Activity",
            value  = ">>> " + "\n".join(lines),
            inline = False,
        )
