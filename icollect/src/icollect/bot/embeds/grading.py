"""
Grading Embeds
~~~~~~~~~~~~~~
The board of slots, the quote a player confirms before paying, the
receipt a claim sends, the DM a finished wait sends, the scale behind
the Guide button, the log behind the History button, and the refusals
the service raises.

Timestamps go through `discord.utils.format_dt`, which renders in the
viewer's own timezone, so a stored UTC value needs no conversion here.
"""
from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    ClassVar,
)

from discord import (
    Embed,
    Color,
    utils,
)

from lib.enums import CopyGrade

from .helpers import (
    text_bar,
    duration,
)

if TYPE_CHECKING:
    from typing import Sequence
    from bot.icons import IconRegistry
    from api.grading import (
        PendingSubmission,
        GradingBoard,
        GradingClaim,
        GradingSlot,
        ClaimResult,
    )


__all__ = (
    "GradingSubmittedEmbed",
    "GradingHistoryEmbed",
    "GradingRefusedEmbed",
    "GradingConfirmEmbed",
    "GradingReadyEmbed",
    "GradingGuideEmbed",
    "GradingBoardEmbed",
    "GradingClaimEmbed",
)

class GradingBoardEmbed(Embed):
    """
    Every slot a player has at the grader, and the room left over.

    One block per live submission and one line per free slot, so the
    board always reads as the same number of rows and a player can see
    what they are not using.

    A running slot shows the ungraded icon
    --------------------------------------
    `GradingSlot.grade` is None until the wait is over, which
    `IconRegistry.get_grade` resolves to `CopyGrade.UNGRADED` — art
    that exists for exactly this. The grade is on the row from the
    moment it was submitted, and withholding it here is what stops the
    wait being skippable by anything that can read a board.

    The countdown is a snapshot
    ---------------------------
    Every figure comes off the slots as the board was read, so between
    a slot finishing and a Refresh this screen says "running" about a
    card that is ready. The alternative is a background task editing
    live messages, which the project has no machinery for. The Refresh
    button is the answer, and it is on the page.
    """

    BAR_CHAR_WIDTH: ClassVar[int] = 12
    """The number of cells in the grading progress-bar"""
    
    def __init__(
        self,
        icons: IconRegistry,
        board: GradingBoard,
    ) -> None:
        self._icons = icons
        self._board = board

        super().__init__(
            description = self._build_description(),
            color       = Color.blurple(),
            timestamp   = utils.utcnow(),
        )

        self.set_footer(
            text = f"{board.live} of {board.capacity} slots in use",
        )

    # ── Description ───────────────────────────────────────────────────────────

    def _build_description(self) -> str:
        board = self._board
        lines = ["**```Card Grading```**"]

        if board.is_empty:
            lines.extend(self._empty_lines())
        else:
            for index, slot in enumerate(board.slots, start=1):
                lines.extend(self._slot_lines(index, slot))
                lines.append("")

        lines.extend(self._free_lines())
        return "\n".join(lines) + "\n"

    def _empty_lines(self) -> list[str]:
        """Say what the screen is for, when there is nothing on it."""
        layers = self._icons.get_ui("layers")

        return [
            f"> - {layers}  **No cards at the grader.**",
            "> -# Pick a slot below and type a copy's tag to send one.",
            "",
        ]

    def _slot_lines(self, index: int, slot: GradingSlot) -> list[str]:
        """
        Render one submission: what it is, what it scored, and when.

        The slot number leads, because the select below acts on slot
        *n* through option *n* and the two have to be readable
        together.
        """
        icons = self._icons
        card  = slot.card
        row   = slot.submission

        card_icon = icons.get_card(card.supertype, card.energy, card.subtypes)
        symbol    = icons.get_expansion(card.expansion_id)
        rarity    = icons.get_rarity(card.rarity)
        tag       = icons.get_ui("tag")
        clock     = icons.get_ui("clock")
        
        lines = [
            f"**`Slot {index}`** {symbol} {card_icon}  **`{card.name}`**"
            f" *`#{card.number}`*",
            f"> - {tag}  **Tag:** `#{slot.tag}`",
            f"> - {rarity}  **Rarity:** `{card.rarity.label}`"
        ]

        if slot.is_finished:
            lines.append(
                f"> - {icons.get_grade(slot.grade)}  "
                f"**Graded: `{slot.grade.label} ({slot.grade.value:g})`**",
            )
            lines.append("> -# Ready to claim.")
            return lines

        when = utils.format_dt(row.finishes_at, "R")
        lines.append(
            f"> - {clock}  *Finishes {when}*"
        )
        
        progress = text_bar(slot.elapsed, self.BAR_CHAR_WIDTH)
        lines.append(
            f"> - {icons.get_ui("loader")}  `{progress}`",
        )
        return lines

    def _free_lines(self) -> list[str]:
        """Render one line per slot the player is not using."""
        board = self._board
        empty = self._icons.get_ui("image_plus")
        info  = self._icons.get_ui("info")
        return [
            f"{empty}  **`Slot {index}`** *`Empty`*\n"
            f"> - {info}  *Use the menu to submit a card.*\n"
            for index in range(board.live + 1, board.capacity + 1)
        ]


class GradingConfirmEmbed(Embed):
    """
    What a submission would cost, before any currency moves.

    The screen the whole confirm flow exists for. A tag names a card
    the player has not seen the price of, because the cost comes off
    the card's rarity, so the figure is put here and the Confirm
    button is the only way past it. Nothing else in the game takes
    currency without the figure on screen first.

    The cost comes through the service rather than off
    `bot.app_config.api.grading`, because the figure and the refusals
    have to agree and the refusals are the service's.
    """

    def __init__(
        self,
        icons:   IconRegistry,
        pending: PendingSubmission,
    ) -> None:
        self._icons   = icons
        self._pending = pending

        super().__init__(
            description = self._build_description(),
            color       = Color.gold(),
            timestamp   = utils.utcnow(),
        )

        artwork = pending.print.artwork_url
        if artwork:
            self.set_thumbnail(url=artwork)

    # ── Description ───────────────────────────────────────────────────────────

    def _build_description(self) -> str:
        icons   = self._icons
        pending = self._pending
        card    = pending.card

        card_icon = icons.get_card(card.supertype, card.energy, card.subtypes)
        symbol    = icons.get_expansion(card.expansion_id)
        rarity    = icons.get_rarity(card.rarity)
        coins     = icons.get_currency(pending.currency)
        currency  = pending.currency.label
        tag       = icons.get_ui("tag")
        clock     = icons.get_ui("clock")

        lines = [
            "**```Confirm Grading```**",
            f"> - {card_icon}  **Card: `{card.name}`** *`#{card.number}`*",
            f"> - {rarity}  **Rarity: `{card.rarity.label}`**",
            f"> - {symbol}  **Expansion: `{card.expansion.name}`**",
            f"> - {tag}  **Tag: `#{pending.tag}`**",
            "",
            f"> - {coins}  **Cost: `{pending.cost:,}` {currency}**",
            f"> - {clock}  **Takes: `{duration(pending.duration)}`**",
            "> -# The cost is spent when you confirm. Cancelling a"
            " submission does not refund it.",
        ]
        return "\n".join(lines) + "\n"


class GradingSubmittedEmbed(Embed):
    """
    The receipt for a card just sent away.

    Sent as a short-lived follow-up under the binder's copy page, the
    way `GradingClaimEmbed` goes under the board: the player reads
    what they paid and when it is back without losing the screen they
    were on.

    Only the binder's button sends this. The board's own submission
    redraws into a slot that already answers both figures, so a
    receipt there would restate the screen it arrived under; the copy
    page says `Status: Grading` and nothing about the wait, which is
    the half this carries.

    Reads the slot `submit` returned rather than re-reading the copy,
    so the message does not depend on that write having been flushed.
    """

    def __init__(
        self,
        icons: IconRegistry,
        slot:  GradingSlot,
    ) -> None:
        card = slot.card
        row  = slot.submission

        card_icon = icons.get_card(card.supertype, card.energy, card.subtypes)
        symbol    = icons.get_expansion(card.expansion_id)
        coins     = icons.get_currency(row.currency)
        tag       = icons.get_ui("tag")
        clock     = icons.get_ui("clock")

        currency = row.currency.label
        when     = utils.format_dt(slot.finishes_at, "R")

        description = (
            "**```Card Sent```**\n"
            f"> - {card_icon}  **Card:** **`{card.name}`**"
            f" *`#{card.number}`*\n"
            f"> - {tag}  **Tag:** `#{slot.tag}`\n"
            f"> - {symbol}  **Set:** `{card.expansion.name}`\n\n"
            f"> - {coins}  **Paid: `{row.cost:,}` {currency}**\n"
            f"> - {clock}  **Ready {when}**\n"
            "> -# Recalling it early does not refund the cost.\n"
        )

        super().__init__(
            description = description,
            color       = Color.blurple(),
            timestamp   = utils.utcnow(),
        )


class GradingReadyEmbed(Embed):
    """
    Tells a player, in their DMs, that a card is back from the grader.

    Carries the tag rather than the grade, which stays withheld until
    the claim reveals it.

    Carries no name or avatar. The message is sent only to the player
    it is about, and nobody else can be looking at it.
    """

    def __init__(
        self,
        icons: IconRegistry,
        slot:  GradingSlot,
    ) -> None:
        card = slot.card

        card_icon = icons.get_card(card.supertype, card.energy, card.subtypes)
        symbol    = icons.get_expansion(card.expansion_id)
        tag       = icons.get_ui("tag")
        check     = icons.get_ui("circle_check")

        when = utils.format_dt(slot.finishes_at, "R")

        description = (
            "**```Grading Finished```**\n"
            f"> - {card_icon}  **Card:** **`{card.name}`**"
            f" *`#{card.number}`*\n"
            f"> - {tag}  **Tag:** `#{slot.tag}`\n"
            f"> - {symbol}  **Set:** `{card.expansion.name}`\n\n"
            f"> - {check}  **Finished {when}**\n"
            "> -# Run `/grading` to claim it and see the grade.\n"
        )

        super().__init__(
            description = description,
            color       = Color.green(),
            timestamp   = utils.utcnow(),
        )


class GradingClaimEmbed(Embed):
    """
    The grade a claimed copy came back with.

    Sent as a short-lived follow-up under the board rather than as the
    board itself, so the player reads the result without losing the
    screen they were on.

    Takes the grade off the `ClaimResult` rather than off the copy it
    was just written to, which is what keeps the message from
    depending on that write having been flushed.
    """

    def __init__(
        self,
        icons:  IconRegistry,
        result: ClaimResult,
    ) -> None:
        grade = result.grade
        card  = result.card

        card_icon = icons.get_card(card.supertype, card.energy, card.subtypes)
        expansion_icon = icons.get_expansion(card.expansion_id)
        tag = icons.get_ui("tag")
        grade_icon = icons.get_grade(grade)
        info = icons.get_ui("info")
        
        description = (
            "**```Card Graded```**\n"
            f"> - {card_icon}  **Card:** **`{card.name}`** *`#{card.number}`*\n"
            f"> - {tag}  **Tag:** `#{result.tag}`\n"
            f"> - {expansion_icon}  **Set:** `{card.expansion.name}`\n"
            f"> - {grade_icon}  **Grade: `{grade.label} ({grade.value:g})`**\n\n"
        )

        super().__init__(
            description = description,
            color       = Color.green(),
            timestamp   = utils.utcnow(),
        )


class GradingGuideEmbed(Embed):
    """
    What sending a card away commits a player to, over the scale it
    comes back on.

    The prose is the description and the thirteen tiers are two
    columns under it, because the tiers are the reference a player
    comes back for and the rules are read once.

    Thirteen rows off `CopyGrade`, ascending, split at the halfway
    mark. The enum declares the order and stays the only statement of
    it, so a tier added there appears in a column with no edit and
    the split moves to accommodate it.

    No rate, no weight, no curve
    ----------------------------
    Enforced by what the embed is handed: the icon registry and no
    config, so there is no weight table in reach to render. A scale
    bounded at 10.0 says nothing about how often 10.0 comes back.

    `UNGRADED` is not a row
    -----------------------
    It is not an outcome a card can receive, and `copies.grade`
    carries a CHECK rejecting its value of zero. Its art stays in use
    on the binder's copy page and on a slot still running.
    """

    def __init__(
        self,
        icons: IconRegistry,
    ) -> None:
        self._icons = icons

        super().__init__(
            description = self._build_description(),
            color       = Color.blurple(),
            timestamp   = utils.utcnow(),
        )

        self._build_fields()

    # ── Description ───────────────────────────────────────────────────────────

    def _build_description(self) -> str:
        """
        The rules, with no figure among them.

        What a submission costs and how long it takes both come off
        the card's rarity, so the only honest place for those numbers
        is the confirm screen for the card in hand. Cancelling is the
        last line rather than a section of its own: it is one
        sentence, and it is the one a player wants before they commit
        rather than after.
        """
        icons = self._icons

        lines = [
            "**```Grading Guide```**",
            f"> - {icons.get_ui("medal")}  Send a card away and it comes"
            " back with a grade on it, for good.",
            f"> - {icons.get_ui("hand_coins")}  What it costs and how long"
            " it takes depend on the card's rarity. Both are shown"
            " before you send it.",
            f"> - {icons.get_ui("boxes")}  A card at the grader stays in"
            " your binder. Nothing else can use it until it is back.",
            f"> - {icons.get_ui("check")}  A card that has already been"
            " graded cannot be graded again.",
            f"> - {icons.get_ui("circle_x")}  Recall a card at any time and"
            " it comes back ungraded. What you paid is not refunded.",
        ]
        return "\n".join(lines) + "\n"

    # ── Fields ────────────────────────────────────────────────────────────────

    def _build_fields(self) -> None:
        """
        The scale, as two inline fields Discord sets side by side.

        One field of thirteen rows would be a column of names down the
        left of an otherwise empty embed. Two is the shape the notes
        ask of the history page for the same reason.
        """
        tiers = [
            grade for grade in CopyGrade
            if grade is not CopyGrade.UNGRADED
        ]
        split = (len(tiers) + 1) // 2

        self.add_field(
            name   = f"{self._icons.get_ui("medal")}   Grades",
            value  = self._column(tiers[:split]),
            inline = True,
        )

        # The right column heads the same pair, so it carries a
        # zero-width space rather than a second heading.
        self.add_field(
            name   = "\u200b",
            value  = self._column(tiers[split:]),
            inline = True,
        )

    def _column(self, tiers: list[CopyGrade]) -> str:
        """Render one run of tiers as a quoted block, one per line."""
        icons = self._icons

        return ">>> " + "\n".join(
            f"{icons.get_grade(grade)}  **{grade.label}**"
            f"  `{grade.short}`  `{grade.value:.1f}`"
            for grade in tiers
        )


class GradingHistoryEmbed(Embed):
    """
    One page of what a player has had graded, as a single table.

    Claims only, which the service's read already guarantees: a
    cancelled submission is a card that was never graded, and the
    grade it rolled is never put on a screen. This embed is handed a
    list it cannot widen.

    The counts are of every claim read, not of the page
    ---------------------------------------------------
    `TransactionsEmbed`'s rule, for the same reason: a total that
    moved as a reader turned pages would not be a total. The rows are
    the page; the figures above them are the log.

    One table rather than two columns
    ---------------------------------
    A description holds 4,096 characters against a field's 1,024, so
    the rows go in the description and the page is one run of them.
    A row costs four emoji and a timestamp before any of the card's
    name: at the longest art in the registry that is 271 characters,
    which is what `ROWS_PER_PAGE` on the page is sized against.
    `NAME_WIDTH` cuts the overflow, because a name is the one part of
    a row that degrades legibly. A clipped timestamp or a clipped
    emoji ID both render as literal text.

    The name is padded to the longest on the page, so the dates share
    one left edge. Padding to the page rather than to `NAME_WIDTH`
    keeps a history of short names from carrying a column of spaces.

    The date renders in the viewer's timezone
    -----------------------------------------
    `discord.utils.format_dt` with the short-date style, so the
    stored UTC value needs no conversion and a player in any zone
    reads their own day.
    """

    # What a card's name is cut to, counting the ellipsis.
    NAME_WIDTH: ClassVar[int] = 34
    
    # Extra padding after the card name
    EXTRA_PAD: ClassVar[int] = 3
    
    # Groupings of grades to display as counters.
    STANDARD_GRADES: ClassVar[frozenset[CopyGrade]] = frozenset((
        CopyGrade.POOR,
        CopyGrade.FAIR,
        CopyGrade.GOOD,
        CopyGrade.VERY_GOOD,
        CopyGrade.FINE,
    ))
    PREMIUM_GRADES: ClassVar[frozenset[CopyGrade]] = frozenset((
        CopyGrade.FINE_PLUS,
        CopyGrade.NEAR_EXCELLENT,
        CopyGrade.EXCELLENT,
        CopyGrade.EXCELLENT_PLUS,
        CopyGrade.NEAR_MINT
    ))
    ELITE_GRADES: ClassVar[frozenset[CopyGrade]] = frozenset((
        CopyGrade.NEAR_MINT,
        CopyGrade.MINT,
        CopyGrade.GEM_MINT,
        CopyGrade.PRISTINE,
    ))
    
    def __init__(
        self,
        icons:  IconRegistry,
        claims: Sequence[GradingClaim],
        rows:   Sequence[GradingClaim],
    ) -> None:
        self._icons  = icons
        self._claims = claims
        self._rows   = rows

        super().__init__(
            description = self._build_description(),
            color       = Color.blurple(),
            timestamp   = utils.utcnow(),
        )

    # ── Description ───────────────────────────────────────────────────────────
    
    def _build_description(self) -> str:
        """The heading, the totals, and the page's rows beneath."""
        icons     = self._icons
        total     = len(self._claims)
        elites    = self._count_grouping(self.ELITE_GRADES)
        premiums  = self._count_grouping(self.PREMIUM_GRADES)
        standards = self._count_grouping(self.STANDARD_GRADES)
        
        lines = [
            "**```Grading History```**",
            f"> - {icons.get_ui("layers")}  **Total Grades: `{total:,}`**",
            f">   - {icons.get_ui("sparkles")}  **Elite: `{elites:,}`**",
            f">   - {icons.get_ui("sparkle")}  **Premium: `{premiums:,}`**",
            f">   - {icons.get_ui("astroid")}  **Standard: `{standards:,}`**",
            "",
        ]

        if not total:
            lines.append(
                "> -# Nothing graded yet. Send a card to the grader and"
                " claim it to start this list.",
            )
        else:
            lines.append(self._build_table())

        return "\n".join(lines) + "\n"

    def _count_grouping(self, grouping: frozenset[CopyGrade]) -> int:
        return sum(
            claim.grade in grouping
            for claim in self._claims
        )
            
    # ── Table ─────────────────────────────────────────────────────────────────
    
    def _build_table(self) -> str:
        """Render the page's rows as one quoted block, one per line."""
        names = [self._format_name(claim.card.name) for claim in self._rows]
        width = max(len(name) for name in names) + self.EXTRA_PAD

        return ">>> " + "\n".join(
            self._build_row(claim, name, width)
            for claim, name in zip(self._rows, names)
        )

    def _build_row(self, claim: GradingClaim, name: str, width: int) -> str:
        """
        Render one claim: what it scored, what it was, and when.

        The grade leads, because the icon is the column a player scans
        and the name is what they read once they have found the row.
        """
        icons = self._icons
        card  = claim.card

        return (
            f"{icons.get_grade(claim.grade)} "
            f"{icons.get_expansion(card.expansion_id)} "
            f"{icons.get_rarity(card.rarity)} "
            f"{icons.get_card(card.supertype, card.energy, card.subtypes)} "
            f"**`{name:<{width}}`** "
            f"{utils.format_dt(claim.resolved_at, "d")}"
        )

    @classmethod
    def _format_name(cls, name: str) -> str:
        """Cut a card's name to the width a row allows."""
        if len(name) > cls.NAME_WIDTH:
            return f"{name[: cls.NAME_WIDTH - 1]}…"
        return name


class GradingRefusedEmbed(Embed):
    """
    Explains why a submission, a cancellation or a claim was refused.

    One class for all seven refusals rather than seven near-identical
    subclasses, which is the shape `PaymentRefusedEmbed` already takes:
    each differs only in its heading, its one line of explanation and
    its hint, so the wording is chosen by the resolver from the error
    it caught and the layout lives here.

    Nothing moved and nothing was written whenever this is sent. Every
    refusal the service raises is raised before its first write, or
    inside a transaction that then rolls back as one unit.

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
        nothing useful to suggest, rather than padded with a
        restatement of the line above.
    """

    def __init__(
        self,
        icons: IconRegistry,
        *,
        title: str,
        line:  str,
        hint:  str | None = None,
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
