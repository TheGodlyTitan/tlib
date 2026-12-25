"""
Dailies Embeds
~~~~~~~~~~~~~~
The board behind `/daily`, over a calendar of the month so far, and the
reveal a claim sends under it.

The board carries no reward figure, because `DailyBoard` has no field
able to hold one. The reveal carries every figure, because it is
returned by the one call that has just paid them.

The next claim is `discord.utils.format_dt` of the next midnight in
the player's own `ACCOUNT_TIMEZONE`, which Discord then renders in the
viewer's clock. Both halves matter: the zone decides when the reset
actually is, and the relative rendering means a player is told "in 7
hours" rather than a time they have to convert.
"""
from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    ClassVar,
)
from datetime import (
    timedelta,
    datetime,
    time,
)
import calendar

from discord import (
    Embed,
    Color,
    utils,
)

from .helpers import plural

if TYPE_CHECKING:
    from datetime import date
    from bot.icons import IconRegistry
    from api.dailies import (
        ClaimResult,
        DailyBoard,
    )


__all__ = (
    "DailyBoardEmbed",
    "DailyClaimEmbed",
)


# Unicode squares rather than registered emoji. Five icon keys and
# thirty-one registry lookups per render buy nothing a square does not
# already say, and the glyphs are legible on every client without the
# registry having loaded.
CLAIMED  = "\N{LARGE GREEN SQUARE}"
MISSED   = "\N{LARGE RED SQUARE}"
TODAY    = "\N{LARGE BLUE SQUARE}"
UPCOMING = "\N{LARGE YELLOW SQUARE}"
BLANK    = "\N{BLACK LARGE SQUARE}"


class DailyBoardEmbed(Embed):
    """
    A player's attendance this month, and when the next claim opens.

    A block of five figures over the calendar: the lifetime count, the
    run they are on, the longest they have ever been on, the next rung
    of the month's milestone ladder, and the relative timestamp of
    their next midnight.

    No reward figure, and none is possible
    -------------------------------------
    `DailyBoard` carries no currency amount, no XP and no card, so this
    embed cannot leak what a claim pays even by accident. What a claim
    paid is `DailyClaimEmbed`'s, sent once, after it was paid.

    The week starts on Sunday, and that is not configurable
    -------------------------------------------------------
    The week start, the glyph set and the header are all fixed here. A
    config section for a drawing is the kind of dial `CLAUDE.md`
    refuses, and an operator who wants Monday first edits this module.

    No legend under the grid
    ------------------------
    Five glyphs and five labels is a block as tall as the calendar it
    explains, for a colour scheme a player reads once. Green is
    claimed, red is missed, yellow is today: the grid says it without
    being told.

    Why a day before registration is blank
    --------------------------------------
    A missed day is one the player could have claimed and did not.
    Before they registered there was nothing to claim, so those days
    render as `BLANK`: the glyph means nothing happened and nothing
    could have.
    """

    # Sunday to Saturday as regional indicators, because a text header
    # and a row of emoji cannot be made to line up: a monospace
    # character is one width and an emoji is another, so the columns
    # drift whatever padding is tried. A regional indicator is exactly
    # as wide as the square under it, which makes the alignment exact
    # rather than approximate. The word joiner between them carries no
    # width and is what stops a pair being read as a flag — MT is
    # Malta.
    HEADERS: ClassVar[str] = "\N{WORD JOINER}".join(
        chr(0x1F1E6 + ord(letter) - ord("A")) for letter in "SMTWTFS"
    )

    def __init__(
        self,
        icons: IconRegistry,
        board: DailyBoard,
    ) -> None:
        self._icons = icons
        self._board = board

        super().__init__(
            description = self._build_description(),
            color       = Color.green() if board.claimed_today
                          else Color.blurple(),
            timestamp   = utils.utcnow(),
        )

        self.set_footer(
            text = f"{board.month_claims} claimed this month",
        )

    # ── Description ───────────────────────────────────────────────────────────

    def _build_description(self) -> str:
        board  = self._board
        icons  = self._icons

        gift   = icons.get_ui("gift")
        flame  = icons.get_ui("flame")
        popper = icons.get_ui("party_popper")
        clock  = icons.get_ui("calander_clock")

        lines = [
            "**```Daily Reward```**",
            f"> - {gift}  **Total Claimed:** `{board.total}`",
            f"> - {flame}  **Current Streak:** `{board.streak}`",
            f"> - {flame}  **Longest Streak:** `{board.longest_streak}`",
            f"> - {popper}  **Next Milestone:** {self._milestone_value()}",
            f"> - {clock}  **Next Claim:** {self._next_claim_value()}",
            "",
            *self._calendar_lines(),
        ]
        return "\n".join(lines) + "\n"

    def _milestone_value(self) -> str:
        """
        Render the next milestone threshold the month has not reached.

        The threshold alone, never what reaching it pays: the contents
        stay hidden until the claim that lands on it, the same as the
        daily reward itself. How far along the month is is the footer's,
        which already counts it.
        """
        next_ = self._board.next_milestone

        if next_ is None:
            return "`All reached`"

        return f"`{next_}`"

    def _next_claim_value(self) -> str:
        """
        Render when the next claim opens, in the viewer's own zone.

        Not inside backticks, unlike every other value on the block: a
        `<t:...:R>` renders as a timestamp only as markdown, and code
        formatting would print the raw tag.
        """
        if not self._board.claimed_today:
            return "**`Now`**"

        return utils.format_dt(self._next_reset(), "R")

    def _next_reset(self) -> datetime:
        """
        The player's own midnight that opens the next claim.

        Built from the board's zone rather than resolved here, so the
        instant this renders and the day the calendar above it draws
        are the same read.
        """
        tomorrow = self._board.today + timedelta(days=1)
        zone     = self._board.timezone

        return datetime.combine(tomorrow, time(), tzinfo=zone)

    # ── The Calendar ──────────────────────────────────────────────────────────

    def _calendar_lines(self) -> list[str]:
        """
        Render the month as a grid of glyphs, one row per week.

        `monthdayscalendar` returns the month as weeks of day numbers
        with `0` for the padding either end, so one pass over it picks
        a glyph per cell and every row is exactly seven wide. The
        calendar is built on `SUNDAY` rather than read off the module,
        whose own week starts on Monday.
        """
        board = self._board
        today = board.today
        weeks = calendar.Calendar(calendar.SUNDAY).monthdayscalendar(
            today.year,
            today.month,
        )

        lines = [f"> {self.HEADERS}"]

        for week in weeks:
            cells = "".join(
                BLANK if day == 0
                else self._glyph(today.replace(day=day))
                for day in week
            )
            lines.append(f"> {cells}")

        return lines

    def _glyph(self, day: date) -> str:
        """
        Pick the glyph for one day of the month.

        Parameters
        ----------
        day : `date`
            The day to render.

        Returns
        -------
        `str`
            Claimed if the day is in `claimed_days`, today if it is
            today and unclaimed, blank if it fell before the player
            registered, missed if it is earlier than today, and
            upcoming otherwise.
        """
        board = self._board

        if day in board.claimed_days:
            return CLAIMED

        if day == board.today:
            return TODAY

        if day < board.registered_on:
            return BLANK

        return MISSED if day < board.today else UPCOMING


class DailyClaimEmbed(Embed):
    """
    What one claim paid, as a follow-up under the board.

    Sent once, by the view that has just claimed, so the player reads
    the reveal without losing the screen they were on. Nothing else in
    the feature renders a figure.

    The milestone is named rather than described
    --------------------------------------------
    A claim that landed on a threshold says which one, because the
    amounts above it are the whole of what it paid and repeating them
    as a separate block would say the same thing twice.
    """

    def __init__(
        self,
        icons:  IconRegistry,
        result: ClaimResult,
    ) -> None:
        self._icons  = icons
        self._result = result

        super().__init__(
            description = self._build_description(),
            color       = Color.gold(),
            timestamp   = utils.utcnow(),
        )

    # ── Description ───────────────────────────────────────────────────────────

    def _build_description(self) -> str:
        result = self._result
        icons  = self._icons

        flame = icons.get_ui("flame")

        lines = [
            "**```Daily Claimed```**",
            f"> - {flame}  **Streak:** `{result.streak}`"
            f" {plural(result.streak, "day")}",
        ]

        if result.xp:
            sparkles = icons.get_ui("sparkles")
            lines.append(f"> - {sparkles}  **Experience:** `+{result.xp}` XP")

        lines.extend(self._currency_lines())

        if result.is_milestone:
            trophy = icons.get_ui("trophy")
            lines.append(
                f"> - {trophy}  **Milestone:**"
                f" `{result.milestone}` claims this month",
            )

        lines.extend(self._card_lines())

        return "\n".join(lines) + "\n"

    def _currency_lines(self) -> list[str]:
        """One line per currency credited, with the balance it reached."""
        result = self._result

        return [
            f"> - {self._icons.get_currency(currency)}"
            f"  **{currency.label}:** `+{amount}`"
            f" *`({result.balances.get(currency, 0)})`*"
            for currency, amount in result.earnings.items()
        ]

    def _card_lines(self) -> list[str]:
        """
        One line per copy minted, naming the card and its tag.

        `CardReward.count` is capped at 5, so the block is bounded by
        the config rather than by a slice here.
        """
        icons = self._icons
        lines = []

        for granted in self._result.cards:
            card = granted.card
            icon = icons.get_card(card.supertype, card.energy, card.subtypes)

            lines.append(
                f"> - {icon}  **`{card.name}`** *`#{card.number}`*"
                f"  `#{granted.tag}`",
            )

        return lines
