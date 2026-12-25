"""
Wishlist Embeds
~~~~~~~~~~~~~~~
The cards a player wants, the confirmation that the list changed, and
the two refusals that quote a figure: the cap that was hit, and the
player whose list cannot be shown.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from discord import (
    Embed,
    Color,
    utils,
)

from .helpers import plural

if TYPE_CHECKING:
    from discord import Member, User
    from bot.icons import IconRegistry
    from api.content import Print, Card
    from api.wishlist import WishlistSnapshot, WishlistFullError


__all__ = (
    "WishlistUnavailableEmbed",
    "WishlistFullEmbed",
    "WishUpdatedEmbed",
    "WishlistEmbed",
)

class WishlistEmbed(Embed):
    """
    One player's wishlist, as a table of the prints they want.

    Each row is type icon, rarity icon, and the print named as
    `Clefable #1 [Reverse Holo]`: the card's name, its collector
    number, then the variant. The variant is the whole difference
    between the two tables and the reason the wishlist needs its own,
    since it is what makes two wished prints of one card read as two
    distinguishable rows rather than as the same card twice.

    Every ancestor is reached by walking the print (`print_.card`,
    `print_.card.set`) rather than looked up by ID, which is what the
    catalog graph is for.
    """

    NAME_WIDTH = 30

    def __init__(
        self,
        icons:    IconRegistry,
        snapshot: WishlistSnapshot,
        user:     User | Member,
        *,
        is_self:  bool = False,
    ) -> None:
        self._icons    = icons
        self._snapshot = snapshot
        self._user     = user
        self._is_self  = is_self

        super().__init__(
            description = self._build_description(),
            color       = Color.blurple(),
            timestamp   = utils.utcnow(),
        )

        self.set_thumbnail(url=user.display_avatar.url)

    # ── Description ───────────────────────────────────────────────────────────

    def _build_description(self) -> str:
        snapshot = self._snapshot
        icons    = self._icons
        heading  = "Your Wishlist" if self._is_self else f"{self._user.name}"

        avatar = icons.get_ui("user")
        star   = icons.get_ui("star")

        return (
            f"**```{heading}```**\n"
            f"> {avatar} <@{snapshot.player_id}>\n"
            f"> - {star}  **Wishes:** `{snapshot.count}`"
            f" / `{snapshot.capacity}`\n"
            "\n"
            f"{self._build_table()}"
        )

    # ── Table ─────────────────────────────────────────────────────────────────

    def _build_table(self) -> str:
        snapshot = self._snapshot

        if snapshot.is_empty:
            return f"> -# *{self._empty_line()}*\n"

        return "\n".join(
            self._build_row(print_) for print_ in snapshot.prints
        )

    def _empty_line(self) -> str:
        """Word the empty list for whoever is reading it."""
        if self._is_self:
            return "Nothing here yet. Add a card from *`/catalog card`*."
        return f"{self._user.name} isn't looking for anything."

    def _build_row(self, print_: Print) -> str:
        icons = self._icons
        card  = print_.card

        card_icon = icons.get_card(card.supertype, card.energy, card.subtypes)
        name      = self._format_name(print_)

        return (
            f"{card_icon} "
            f"{icons.get_rarity(card.rarity)} "
            f"**`{name:<{self.NAME_WIDTH}}`**"
        )

    @staticmethod
    def _format_name(print_: Print) -> str:
        """
        Name one print as `Clefable #1 [Reverse Holo]`.

        The number is the card's own, without the set total: a
        wishlist mixes sets, so a denominator next to every row would
        be noise rather than context.
        """
        name = f"{print_.card.name} #{print_.card.number}"
        if print_.variant:
            return f"{name} [{print_.variant}]"
        return name


class WishlistFullEmbed(Embed):
    """
    Shown when a submit would take a player past their slot count.

    Names the overflow rather than only the limit, because a submit can
    add several prints at once and "you are 3 over" tells a player how
    many boxes to untick. Nothing was written when this is sent.
    """

    def __init__(
        self,
        icons: IconRegistry,
        error: WishlistFullError,
    ) -> None:
        warning = icons.get_ui("triangle_alert")

        description = (
            "**```Wishlist Full```**\n"
            f"> {warning} That would want `{error.wanted}` prints,"
            f" and you have room for `{error.capacity}`.\n"
            f"> -# Untick `{error.overflow}` more, or clear a card you"
            " no longer want."
        )

        super().__init__(
            description = description,
            color       = Color.red(),
            timestamp   = utils.utcnow(),
        )


class WishUpdatedEmbed(Embed):
    """
    Confirms what a card's wishes were reconciled to.

    Reports the card rather than the whole list, because that is what
    the submit changed. Ticking nothing is a removal and says so.
    """

    def __init__(
        self,
        icons: IconRegistry,
        card:  Card,
        kept:  int,
        total: int,
        cap:   int,
    ) -> None:
        star = icons.get_ui("star")

        if kept:
            line = (
                f"> {star} Wanting `{kept}`"
                f" {plural(kept, 'print')}"
                f" of **{card.name}**.\n"
            )
        else:
            line = f"> {star} **{card.name}** is off your wishlist.\n"

        super().__init__(
            description = (
                "**```Wishlist Updated```**\n"
                f"{line}"
                f"> -# Using `{total}` of `{cap}` slots."
            ),
            color       = Color.green(),
            timestamp   = utils.utcnow(),
        )


class WishlistUnavailableEmbed(Embed):
    """
    Shown when the player asked about has no wishlist to display.

    One embed for three states, matching `ProfileUnavailableEmbed`. An
    ID that never registered, a soft-deleted account and a banned one
    all land here and all read the same, so nothing a player can run
    tells them which of the three a target is in.

    Its own class rather than the profile's, because the copy differs
    and because importing it would make the wishlist depend on the
    profile package at runtime, which the hub seam exists to avoid.
    """

    def __init__(
        self,
        icons: IconRegistry,
        user:  User | Member,
    ) -> None:
        self._icons = icons
        self._user  = user

        info_icon = icons.get_ui("info")

        description = (
            "**```No Wishlist```**\n"
            f"> {info_icon} There's nothing to show for **{user.name}**.\n"
            "> -# They may not have started collecting yet."
        )

        super().__init__(
            description = description,
            color       = Color.greyple(),
            timestamp   = utils.utcnow(),
        )
