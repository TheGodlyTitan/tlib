"""
Payment Embeds
~~~~~~~~~~~~~~
A transfer's two receipts and its refusal, plus the paged history.

The refusal takes its wording from the caller rather than declaring it,
because `payments/error_resolver.py` words one line per error and a
subclass per error would be a dozen classes saying the same shape.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from discord import (
    Embed,
    Color,
    utils,
)

if TYPE_CHECKING:
    from typing import Sequence
    import discord
    from bot.icons import IconRegistry
    from database.models import PaymentHistory
    from api.payments import TransferResult


__all__ = (
    "PaymentReceivedEmbed",
    "PaymentRefusedEmbed",
    "TransactionsEmbed",
    "PaymentSentEmbed",
)

class PaymentSentEmbed(Embed):
    """
    Confirms a completed transfer to the sender.

    Reports the sender's own remaining balance and not the recipient's.
    Both are on the `TransferResult`, but what the other player now
    holds is their business — the command is ephemeral and tells the
    payer only what their own side of it cost.
    """

    def __init__(
        self,
        icons:     IconRegistry,
        recipient: discord.User | discord.Member,
        result:    TransferResult,
    ) -> None:
        currency = result.currency
        coins    = icons.get_currency(currency)

        description = (
            "**```Payment Sent```**\n"
            f"> {coins} Sent `{result.amount:,}` **{currency.label}**"
            f" to **{recipient.display_name}**.\n"
            f"> -# You now hold `{result.sender_balance:,}`."
        )

        super().__init__(
            description = description,
            color       = Color.green(),
            timestamp   = utils.utcnow(),
        )


class PaymentReceivedEmbed(Embed):
    """
    Tells a player, in their DMs, that another player paid them.

    The counterpart to `PaymentSentEmbed`, and the mirror image of what
    it shows: the recipient reads their own resulting balance and never
    the sender's. Both figures are on the `TransferResult`, and what
    the payer has left is their business.

    Sent only to a player whose `Setting.PAYMENT_RECEIPTS` is on, and
    only after the transfer has committed. A receipt therefore always
    describes currency the recipient already holds.
    """

    def __init__(
        self,
        icons:  IconRegistry,
        sender: discord.User | discord.Member,
        result: TransferResult,
    ) -> None:
        currency = result.currency
        coins    = icons.get_currency(currency)

        description = (
            "**```Payment Received```**\n"
            f"> {coins} **{sender.display_name}** sent you"
            f" `{result.amount:,}` **{currency.label}**.\n"
            f"> -# You now hold `{result.recipient_balance:,}`."
        )

        super().__init__(
            description = description,
            color       = Color.green(),
            timestamp   = utils.utcnow(),
        )


class PaymentRefusedEmbed(Embed):
    """
    Explains why a transfer was refused, in the shape every refusal
    shares.

    One class for all five of them rather than five near-identical
    subclasses. Each refusal differs only in its heading, its one line
    of explanation and its hint, so the wording is chosen by
    `resolve_payment_embed` from the error it caught and the layout lives
    here. Nothing moved whenever this is sent.

    Parameters
    ----------
    icons : `IconRegistry`
        The bot's icon registry, for the warning glyph.
    title : `str`
        The heading, in the code-block style every embed here uses.
    line : `str`
        The refusal itself, one sentence.
    hint : `str` | `None`
        What the player can do about it. Omitted entirely when there is
        nothing useful to suggest, rather than padded with a restatement
        of the line above.
    """

    def __init__(
        self,
        icons:  IconRegistry,
        *,
        title:  str,
        line:   str,
        hint:   str | None = None,
    ) -> None:
        warning = icons.get_ui("triangle_alert")

        description = (
            f"**```{title}```**\n"
            f"> {warning} {line}"
        )

        if hint is not None:
            description += f"\n> -# {hint}"

        super().__init__(
            description = description,
            color       = Color.red(),
            timestamp   = utils.utcnow(),
        )


class TransactionsEmbed(Embed):
    """
    One page of a player's own transactions, as a table.

    Each row is a direction arrow, the currency, the signed figure, who
    the other party was and when it happened. Only the figure is padded
    inside a code span, because a mention and a Discord timestamp both
    render at a width this layer cannot know. They sit at the end of
    the row for that reason.

    Direction is read from the sign of `amount`, the way the log stores
    it, so one list holds what the player sent and what they received
    without the rows being fetched or counted separately.

    Two sequences, because the header and the table answer different
    questions. The counts are of every entry read; the table is the
    page. A reader turning a page therefore sees the same totals move
    nowhere, which is what a total is for.

    The counterparty is mentioned rather than named. A mention costs no
    lookup, survives a rename, and a log row this old can name a player
    who has left every guild the bot is in. A row with nobody on the
    far side names its reason instead, which is what a purchase from
    the bot has in place of a second player.
    """

    def __init__(
        self,
        icons:   IconRegistry,
        user:    discord.User | discord.Member,
        entries: Sequence[PaymentHistory],
        rows:    Sequence[PaymentHistory],
    ) -> None:
        self._icons   = icons
        self._user    = user
        self._entries = entries
        self._rows    = rows

        super().__init__(
            description = self._build_description(),
            color       = Color.blurple(),
            timestamp   = utils.utcnow(),
        )

        self.set_thumbnail(url=user.display_avatar.url)

    # ── Description ───────────────────────────────────────────────────────────

    def _build_description(self) -> str:
        icons   = self._icons
        entries = self._entries

        avatar   = icons.get_ui("user")
        out      = icons.get_ui("trending_down")
        incoming = icons.get_ui("trending_up")

        sent     = sum(1 for entry in entries if entry.amount < 0)
        received = len(entries) - sent

        return (
            "**```Transactions```**\n"
            f"> {avatar} <@{self._user.id}>\n"
            f"> - {out}  **Sent:** `{sent}`\n"
            f"> - {incoming}  **Received:** `{received}`\n"
            "\n"
            f"{self._build_table()}"
        )

    # ── Table ─────────────────────────────────────────────────────────────────

    def _build_table(self) -> str:
        rows = self._rows

        if not rows:
            return "> -# *Nothing yet. Pay a player with* `/pay`*.*\n"

        # Padded to the widest figure on this page rather than to a
        # fixed column, so a page of small payments does not carry the
        # gutter a seven digit one would need.
        width = max(len(f"{row.amount:+,}") for row in rows)

        return "\n".join(self._build_row(row, width) for row in rows)

    def _build_row(
        self,
        row:   PaymentHistory,
        width: int,
    ) -> str:
        icons  = self._icons
        amount = row.amount

        arrow = (
            icons.get_ui("trending_up") if amount > 0
            else icons.get_ui("trending_down")
        )
        coins  = icons.get_currency(row.currency)
        figure = f"{amount:+,}".rjust(width)
        when   = utils.format_dt(row.paid_at, "R")

        return (
            f"{arrow} "
            f"{coins} "
            f"**`{figure}`** "
            f"{self._format_party(row)} "
            f"{when}"
        )

    @staticmethod
    def _format_party(row: PaymentHistory, /) -> str:
        """
        Name the other side of one movement.

        A transfer carries the other player, so the row mentions them.
        Anything a player did with the bot carries nobody, and reads as
        its reason instead.

        Parameters
        ----------
        row : `PaymentHistory`
            The entry being rendered.

        Returns
        -------
        `str`
            A mention, or the reason in title case.
        """
        if row.counterparty_id is None:
            return f"**{row.type.value.title()}**"
        return f"<@{row.counterparty_id}>"
