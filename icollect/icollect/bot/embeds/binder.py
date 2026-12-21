"""
Binder Embeds
~~~~~~~~~~~~~
A player's collection, drawn as a binder: the front page that states
what it comes to series by series, the table of every copy they own,
one copy in full, and the page shown when they own nothing yet.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from discord import (
    Embed,
    Color,
    utils,
    Emoji,
)

from .helpers import text_bar

if TYPE_CHECKING:
    from typing import Sequence
    from discord import User, Member
    from bot.icons import IconRegistry
    # Type-only, and deliberately so: `bot.ui` imports this package at
    # runtime, so an import of it here would close that circle.
    from bot.ui.types import BinderScope
    from lib.enums import SeriesCategory
    from api.collection import (
        CollectionHoldings,
        ExpansionHolding,
        SeriesHolding,
        CopyHolding,
    )


__all__ = (
    "BinderTableEmbed",
    "BinderEmptyEmbed",
    "BinderMenuEmbed",
    "CopyEmbed",
)


class BinderEmptyEmbed(Embed):
    """
    Shown when there is no collection to open.

    One situation rather than three. It carried a `scope`, a `name` and
    a `known` flag because `/binder` took a series, an expansion and a
    card, each autocompleted against the catalog rather than the
    collection — so a player could name something they owned nothing
    in, or type an ID matching nothing at all, and saying "you own
    nothing here" about an expansion that does not exist would be
    technically true and useless.

    The command takes no parameters now and the scope select offers only
    what the player holds, so neither case is reachable and an empty
    collection is the only empty answer left.

    Somebody else's empty binder
    ----------------------------
    `View Cards` opens any player's collection, so this also answers
    for a target holding nothing — and for one with no account, a
    deleted account or a ban. All four read the same, the way
    `ProfileUnavailableEmbed` does: nothing a player can run tells
    them which of the four a target is in. The prompt to draw is
    dropped, since it is not the reader who owns nothing.

    Parameters
    ----------
    icons : `IconRegistry`
        Resolves the embed's icons.
    user : `User` | `Member` | `None`
        The player whose binder is empty, when it is not the reader's
        own. None words it in the second person.
    """

    def __init__(
        self,
        icons: IconRegistry,
        user:  User | Member | None = None,
    ) -> None:
        self._icons = icons
        self._user  = user

        super().__init__(
            description = self._build_description(),
            color       = Color.greyple(),
            timestamp   = utils.utcnow(),
        )

    # ── Description ───────────────────────────────────────────────────────────

    def _build_description(self) -> str:
        book = self._icons.get_ui("book_image")
        user = self._user

        if user is not None:
            return (
                "**```Empty Binder```**\n"
                f"> {book} There's nothing to show for **{user.name}**.\n"
                "> -# They may not have started collecting yet."
            )

        return (
            "**```Empty Binder```**\n"
            f"> {book} You haven't collected any cards yet.\n"
            "> -# Use `/draw` to pull your first one."
        )


class BinderMenuEmbed(Embed):
    """
    The binder's front page: what the collection comes to, series by
    series.

    Where `/binder` opens. The table used to be the first screen, which
    answered "what do I own" and nothing above it: a player with three
    thousand copies across seventeen series arrived at twelve of them
    in no stated context, and the only way to see the shape of the
    collection was to scope one series at a time and read the header.

    Each row is a series: its mascot, a bar, how far through it the
    player is, and how many cards they hold there. The bar is drawn in
    text rather than from the `progress_*` emoji `ui.yml` carries,
    because a ten-cell emoji bar is up to 550 characters and a page of
    them does not fit in one description. `helpers.text_bar` holds the
    arithmetic.

    Completion and holdings are different figures
    ---------------------------------------------
    The bar and its percentage are distinct cards held against the
    cards the series has, which is the only reading of "how far
    through" that cannot exceed 100%. The count beside it is every copy
    held there, which is what a player means by how many cards they
    own. A series can therefore read 6% and 43 cards, and both are
    true: forty-three cards owned, a small fraction of the series
    collected.

    The series total itself is deliberately not shown. A binder is not
    a checklist of the game, and the figure a player is asked to read
    is their own progress rather than the size of what is left.
    """

    BAR_WIDTH = 10

    def __init__(
        self,
        icons:    IconRegistry,
        holdings: CollectionHoldings,
        rows:     Sequence[SeriesHolding],
        category: SeriesCategory | None = None,
    ) -> None:
        self._icons    = icons
        self._holdings = holdings
        self._rows     = rows
        self._category = category

        super().__init__(
            description = self._build_description(),
            color       = Color.blurple(),
            timestamp   = utils.utcnow(),
        )

    # ── Description ───────────────────────────────────────────────────────────

    def _build_description(self) -> str:
        icons    = self._icons
        holdings = self._holdings

        book   = icons.get_ui("book_image")
        deck   = icons.get_ui("playing_cards")
        layers = icons.get_ui("layers")
        clock  = icons.get_ui("clock")

        return (
            f"**```{self._title()}```**\n"
            f"> - {book}  **Cards:** `{holdings.copy_total:,}`\n"
            f"> - {deck}  **Variants:** `{self._variants():,}`\n"
            f"> - {layers}  **Graded:** `{self._graded():,}`\n"
            f"> - {clock}  **Newest:** {self._newest()}\n"
            "\n"
            f"{self._build_table()}"
        )

    def _title(self) -> str:
        """
        Name the binder, and the category whose series are listed.

        A page is a category, so the heading is the only place a player
        reads which one they are on: the pagination control counts the
        pages without naming them.
        """
        if self._category is None:
            return "Binder"
        return f"Binder - {self._category.label}"

    def _variants(self) -> int:
        """
        How many held copies are of a variant print.

        Counted over the copies and not the prints: two Holofoil
        Charizards are two variant cards to the player holding them.
        """
        return sum(
            1 for row in self._holdings.copies if not row.print.is_primary
        )

    def _graded(self) -> int:
        """How many held copies carry a grade."""
        return sum(1 for row in self._holdings.copies if row.copy.is_graded)

    def _newest(self) -> str:
        """
        When the most recent copy was obtained.

        The flat list is newest first, so this is its head and costs no
        scan. Rendered through `format_dt`, which Discord shows in the
        viewer's own timezone.
        """
        copies = self._holdings.copies

        if not copies:
            return "`Never`"
        return utils.format_dt(copies[0].copy.obtained_at, "R")

    # ── Table ─────────────────────────────────────────────────────────────────

    def _build_table(self) -> str:
        rows = self._rows

        if not rows:
            return "> -# *No series found.*\n"

        # Both columns are padded to the widest cell on this page
        # rather than to a fixed width, so each keeps one straight
        # edge however long its longest entry is. Series differ by an
        # order of magnitude in how much of them a player holds, and
        # their names run from "Base" to "HeartGold & SoulSilver" —
        # which a fixed width either cuts off or pads past.
        names  = max(len(row.series.name) for row in rows)
        counts = max(len(f"{row.copies:,}") for row in rows)

        return "\n".join(
            self._build_row(row, names, counts) for row in rows
        )

    def _build_row(
        self,
        row:    SeriesHolding,
        names:  int,
        counts: int,
    ) -> str:
        series   = row.series
        name     = f"{series.name:<{names}}"
        held     = f"{row.copies:,}"
        fraction = self._fraction(row)

        return (
            f"{self._icons.get_mascot(series.id)} "
            f"`{text_bar(fraction, self.BAR_WIDTH)}` "
            f"`{round(fraction * 100):>3}%` "
            f"**`{name}`** "
            f"`x{held:>{counts}}`"
        )

    @staticmethod
    def _fraction(row: SeriesHolding) -> float:
        """
        How much of a series the player has collected, 0.0 to 1.0.

        Distinct cards held over the cards the series has. A series the
        catalog has authored no cards for reads as nothing collected
        rather than dividing by zero — a player cannot hold a card that
        does not exist, so the honest answer is an empty bar.
        """
        total = row.series.card_count
        return row.cards / total if total else 0.0


class BinderTableEmbed(Embed):
    """
    Every copy a player owns, as one table.

    What the series to expansion to card walk was replaced by: a row
    here names a copy the player holds, which no page of that walk
    could.

    Three icons lead the row — the card's type, its rarity, then the
    copy's grade — followed by the collector number, the print's name
    and the tag. The expansion symbol led the row for one revision and
    was taken off again: it cost 55 characters a row at worst case,
    which is four rows of the page, and the scope a player browses
    under is already named in the header. The number carries no set
    total either, for the same reason the symbol went.

    The name cell carries the variant, because `Print.name`
    already returns "Charizard [Holofoil]" and the primary print
    returns the bare card name. It is padded to a fixed width inside a
    code span, and a longer name is cut rather than allowed to run, so
    the grade and tag columns land in the same place on every row.
    Discord renders proportional text everywhere else and an unaligned
    table of fifteen rows is unreadable.

    One emoji per rarity
    --------------------
    `IconRegistry.get_rarity` repeats its emoji by the rarity's
    configured count, up to four for the Pocket rarities, so the cell
    is built from `get_enum` instead. A four-diamond cell and a
    one-star cell are different widths, which would shift every column
    after rarity on every row, and the repeat also multiplies what is
    the most expensive character in the description.

    The header, and what scoping restores
    -------------------------------------
    Unscoped the header counts the whole collection. Scoped to a
    series or an expansion it reads held against total, which is the
    completion figure the expansion rows of the old walk carried.
    """

    NAME_WIDTH   = 25
    NUMBER_WIDTH = 4

    def __init__(
        self,
        icons:    IconRegistry,
        holdings: CollectionHoldings,
        scope:    BinderScope,
        options:  BinderOptions,
        rows:     Sequence[CopyHolding],
    ) -> None:
        self._icons    = icons
        self._holdings = holdings
        self._scope    = scope
        self._options  = options
        self._rows     = rows

        super().__init__(
            description = self._build_description(),
            color       = Color.blurple(),
            timestamp   = utils.utcnow(),
        )

    # ── Description ───────────────────────────────────────────────────────────

    def _build_description(self) -> str:
        icons   = self._icons
        options = self._options

        book   = icons.get_ui("book_image")
        fan    = icons.get_ui("playing_cards_fan")
        order  = icons.get_ui(options.order.icon)
        funnel = icons.get_ui("funnel")

        return (
            "**```Binder```**\n"
            f"> - {book}  **Cards:** {self._cards()}\n"
            f"> - {fan}  **Copies:** {self._copies()}\n"
            f"> - {self._scope_icon()}  "
            f"**Showing:** `{self._scope.label}`\n"
            f"> - {order}  **Order By:** `{options.order.value}`\n"
            f"> - {funnel}  **Filters:** {self._build_filters()}\n"
            "\n"
            f"{self._build_table()}"
        )

    def _build_filters(self) -> str:
        """
        Name the filters in effect, on one line.

        The names and not the values. The card catalog spends a line
        per filter listing what was chosen, which it can afford; this
        header sits above fifteen rows that already account for most of
        a 4,096-character description, and a filter set that listed
        every chosen rarity and grade could run to several lines.
        """
        active = self._options.filters.active

        if not active:
            return "`None`"
        return ", ".join(f"`{name}`" for name in active)

    def _scope_icon(self) -> str:
        """The icon for whatever the table is currently showing."""
        scope = self._scope

        if scope.expansion is not None:
            return self._icons.get_expansion(scope.expansion.id)
        if scope.series is not None:
            return self._icons.get_mascot(scope.series.id)
        return self._icons.get_ui("library_big")

    def _cards(self) -> str:
        """
        Render the cards held, against the total once scoped.

        The whole collection has no total to count against: a binder is
        not a checklist of the game, and the figure a collector reads is
        held-against-total within one set. Scoping is what makes that
        denominator exist, which is the trade the flat table makes.
        """
        scope    = self._scope
        holdings = self._holdings

        if scope.expansion is not None:
            held = holdings.expansion_by_id(scope.expansion.id)
            return self._progress(held, scope.expansion.card_count)
        if scope.series is not None:
            held = holdings.series_by_id(scope.series.id)
            return self._progress(held, scope.series.card_count)

        return f"`{holdings.card_total:,}`"

    def _copies(self) -> str:
        """Render the copies held under the current scope."""
        scope    = self._scope
        holdings = self._holdings

        if scope.expansion is not None:
            held = holdings.expansion_by_id(scope.expansion.id)
        elif scope.series is not None:
            held = holdings.series_by_id(scope.series.id)
        else:
            return f"`{holdings.copy_total:,}`"

        return f"`{held.copies if held is not None else 0:,}`"

    @staticmethod
    def _progress(
        held:  ExpansionHolding | SeriesHolding | None,
        total: int,
    ) -> str:
        """Render a held count against a total, zero when nothing is held."""
        cards = held.cards if held is not None else 0
        return f"`{cards:,}`/`{total:,}`"

    # ── Table ─────────────────────────────────────────────────────────────────

    def _build_table(self) -> str:
        if not self._rows:
            return "> -# *No copies found.*\n"
        return "\n".join(self._build_row(row) for row in self._rows)

    def _build_row(self, row: CopyHolding) -> str:
        icons = self._icons
        card  = row.card
        copy  = row.copy
        name  = self._format_name(row.print.name)

        return (
            f"{icons.get_card(card.supertype, card.energy, card.subtypes)} "
            f"{icons.get_enum(card.rarity)} "
            f"{icons.get_grade(copy.grade)} "
            f"{self._format_number(card.number)} "
            f"**`{name}`** "
            f"*`(#{copy.tag})`*"
        )

    @classmethod
    def _format_name(cls, name: str) -> str:
        """
        Pad a print's name to the name column, cutting an overlong one.

        Padding alone does not align a column that something overflows,
        and two cells of different widths put the grade and the tag in a
        different place on every row. The catalog's tables pad without
        cutting, which is fine for a card list of one expansion and not
        for a table carrying three columns after the name.
        """
        if len(name) > cls.NAME_WIDTH:
            return f"{name[: cls.NAME_WIDTH - 1]}…"
        return f"{name:<{cls.NAME_WIDTH}}"

    @classmethod
    def _format_number(cls, number: str) -> str:
        """
        Render a collector number, right-aligned in its column.

        The number alone, without the set total the catalog's tables
        print beside it. A total is only meaningful beside the set it
        counts, and the row does not name one — the header names the
        scope instead, which is where a player reads what they are
        looking at.

        Padded as text rather than through `int`, because a collector
        number is not always numeric: "SWSH284", "TG12" and "H5" are
        all real, and one longer than the column widens that row rather
        than being cut, since a truncated number identifies nothing.
        """
        return f"`#{number:>{cls.NUMBER_WIDTH}}`"


class CopyEmbed(Embed):
    """
    One copy a player owns, in full.

    The screen the rebuild exists for. Every fact here is the copy's
    own and none of it was reachable before: the tag the schema has
    maintained on every issued copy since the beginning, the grade, the
    provenance, the position in the print's global run, and whether the
    holder is the first owner.

    Timestamps go through `discord.utils.format_dt`, which renders in
    the viewer's own timezone, so the stored UTC value needs no
    conversion here.

    Artwork is the print's, falling back to the card's through
    `Print.artwork_url`, so a variant with no art of its own
    still shows the card.
    """

    def __init__(
        self,
        icons:   IconRegistry,
        holding: CopyHolding,
    ) -> None:
        self._icons   = icons
        self._holding = holding

        card = holding.card

        super().__init__(
            description = self._build_description(),
            color       = Color.blurple(),
            timestamp   = utils.utcnow(),
        )

        artwork = holding.print.artwork_url
        if artwork:
            self.set_image(url=artwork)

        artist = card.artist
        self.set_footer(
            text = f"{card.id} • Art by {artist}" if artist else card.id,
        )

    # ── Description ───────────────────────────────────────────────────────────

    def _build_description(self) -> str:
        lines = [
            "**```Binder Copy```**",
            *self._card_lines(),
            "",
            *self._copy_lines(),
        ]
        return "\n".join(lines) + "\n"

    def _card_lines(self) -> list[str]:
        """Render what the copy is: the card, its rarity and its print."""
        icons   = self._icons
        holding = self._holding
        card    = holding.card
        print_  = holding.print

        card_icon = icons.get_card(card.supertype, card.energy, card.subtypes)
        symbol    = icons.get_expansion(card.expansion_id)
        variant   = print_.variant or "Normal"
        deck      = self._print_icon(variant)
    
        return [
            f"> - {card_icon}  **Card: `{card.name}`** *`#{card.number}`*",
            f"> - {icons.get_rarity(card.rarity)}  "
            f"**Rarity: `{card.rarity.label}`**",
            f"> - {symbol}  **Expansion: `{self._origin()}`**",
            f"> - {deck}  **Print: `{variant}`**",
        ]

    def _copy_lines(self) -> list[str]:
        """Render what is this copy's alone: tag, grade, provenance."""
        icons = self._icons
        copy  = self._holding.copy

        tag      = icons.get_ui("tag")
        sequence = icons.get_ui("hash")
        source   = icons.get_ui("sparkles")
        owner    = icons.get_ui("user")
        state    = icons.get_ui("check")

        obtained = utils.format_dt(copy.obtained_at, "R")
        first = f"<@{copy.originator_id}>" + (
            " *(You)*" if copy.is_native else ""
        )
        original = " *(the first ever issued)*" if copy.is_original else ""

        return [
            f"> - {tag}  **Tag: `#{copy.tag}`**",
            f"> - {icons.get_grade(copy.grade)}  **Grade: {self._grade()}**",
            f"> - {sequence}  **Copy: `#{copy.print_sequence}`{original}**",
            f"> - {source}  **Source: `{copy.source.capitalize()}`**, "
            f"{obtained}",
            f"> - {owner}  **First Owner:** {first}",
            f"> - {state}  **Status: `{copy.state.capitalize()}`**",
        ]

    def _print_icon(self, variant: str) -> Emoji:
        if variant == "1st Edition":
            return self._icons.get_ui("first_edition")
        if variant == "Pokémon League":
            return self._icons.get_ui("pokemon_league")
        return self._icons.get_ui("playing_cards")
        
    def _grade(self) -> str:
        """
        Render the grade, with when it was graded.

        An ungraded copy says so rather than reading as a grade of
        zero: `CopyGrade.UNGRADED` exists so the icon has something to
        resolve, not so a player is told their card scored nothing.
        """
        copy = self._holding.copy

        if not copy.is_graded:
            return "`Ungraded`"

        grade = copy.grade
        line  = f"`{grade.label} ({grade.value:g})`"

        if copy.graded_at is None:
            return line

        return f"{line}"

    def _origin(self) -> str:
        """
        Name where the card comes from, naming the set only when it
        differs.

        A single-set expansion shares its name with its set, so printing
        both would read "Jungle - Jungle".
        """
        card = self._holding.card
        if card.set.name == card.expansion.name:
            return card.expansion.name
        return f"{card.expansion.name} - {card.set.name}"
