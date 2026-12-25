"""
Profile Embeds
~~~~~~~~~~~~~~
A player's standing in one read, and the notice shown when the player
asked about has no standing to show.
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
    from discord import Member, User
    from bot.icons import IconRegistry
    from lib.enums import Currency
    from api.profiles import PlayerProfile


__all__ = (
    "ProfileUnavailableEmbed",
    "ProfileEmbed",
)

class ProfileEmbed(Embed):
    """
    One player's profile, as `/me`, `/profile` and the context menu all
    render it.

    `is_self` changes the wording, and gates exactly one figure: the
    footer's visitor count, which is the owner's to know and nobody
    else's. Every other number is shown to anybody who can open the
    profile, so there is nothing more for the flag to hide: the pity
    counter and XP are both absent from `PlayerProfile` altogether, and
    balances are public by decision. A per-player privacy toggle belongs
    to a settings extension that does not exist yet, and when it arrives
    it gates a field rather than a view.

    `currencies` comes from config and decides both which balances
    appear and their order. A currency the player holds no row for
    still renders, at zero: `get_balances` zero-fills every member, and
    a missing row and an empty wallet are the same thing to a player.

    The achievement figure is public, and only a figure
    ---------------------------------------------------
    `achievements` arrives as the pair of integers and not as the
    board they came from, so the page a player reads about what they
    have not earned has no route onto somebody else's profile. Both
    figures count visible definitions only, which is what keeps a
    hidden achievement out of a count a stranger can read.

    None omits the line, which covers the feature being switched off
    and a file with nothing in it alike.
    """

    def __init__(
        self,
        icons:         IconRegistry,
        profile:       PlayerProfile,
        user:          User | Member,
        *,
        currencies:    Sequence[Currency],
        catalog_cards: int,
        achievements:  tuple[int, int] | None = None,
        is_self:       bool = False,
    ) -> None:
        self._icons        = icons
        self._profile      = profile
        self._user         = user
        self._currencies   = currencies
        self._catalog      = catalog_cards
        self._achievements = achievements
        self._is_self      = is_self

        super().__init__(
            description = self._build_description(),
            color       = Color.blurple(),
            timestamp   = utils.utcnow(),
        )

        self.set_thumbnail(url=user.display_avatar.url)
        self._add_balances()
        self._set_footer()

    # ── Description ───────────────────────────────────────────────────────────

    def _build_description(self) -> str:
        """The heading, the player, their level, and when they joined."""
        profile = self._profile
        heading = "Your Profile" if self._is_self else f"{self._user.name}"
        avatar  = self._icons.get_ui("user")
        star    = self._icons.get_ui("circle_star")
        cards   = self._icons.get_ui("playing_cards_fan")

        lines = [
            f"> - {avatar}  <@{profile.player_id}>",
            f"> - {star}  **Level:** `{profile.level}`",
            f"> - {cards}  **Cards:** `{profile.copies:,}`"
            f"{self._completion()}",
        ]

        if self._achievements is not None:
            earned, total = self._achievements
            trophy        = self._icons.get_ui("trophy")
            lines.append(
                f"> - {trophy}  **Achievements:** "
                f"`{earned}` / `{total}`",
            )

        if profile.registered_at is not None:
            clock = self._icons.get_ui("clock")
            since = utils.format_dt(profile.registered_at, "D")
            lines.append(f"> - {clock}  **Registered:** {since}")

        return (
            f"**```{heading}```**\n"
            + "\n".join(lines)
            + "\n\n"
        )

    # ── Fields ────────────────────────────────────────────────────────────────

    def _add_balances(self) -> None:
        """The configured currencies, in configured order."""
        held = self._profile.balances or {}
        icon = self._icons.get_ui("wallet")

        lines = [
            f"- {self._icons.get_currency(currency)}  "
            f"**{currency.label}:** `{held.get(currency, 0):,}`"
            for currency in self._currencies
        ]

        self.add_field(
            name   = f"{icon}   Balance",
            value  = ">>> " + "\n".join(lines),
            inline = True,
        )

    # ── Footer ────────────────────────────────────────────────────────────────

    def _set_footer(self) -> None:
        """
        Today's unique visitors, on the owner's own profile only.

        Plain text with no icon, because a footer renders neither a
        custom emoji nor markdown.

        The owner's own view is not counted as a visit, so the figure on
        their profile is other players and only other players.
        """
        if not self._is_self:
            return

        visitors = self._profile.visitors
        plural   = "visitor" if visitors == 1 else "visitors"

        self.set_footer(text=f"{visitors:,} {plural} today")

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _completion(self) -> str:
        """
        The share of the catalog the player's distinct cards cover.

        Empty when the catalog reports nothing, which is what an unbuilt
        catalog looks like. Dividing by it would be a crash, and "0%"
        would be a claim about the player rather than about the content.
        """
        total = self._catalog

        if total <= 0:
            return ""

        share = self._profile.distinct_cards / total * 100
        return f"  *({share:.1f}%)*"

class ProfileUnavailableEmbed(Embed):
    """
    Shown when the player asked about has no profile to display.

    One embed for three states, deliberately. An ID that never
    registered, a soft-deleted account and a banned one all land here
    and all read the same, so nothing a player can run tells them which
    of the three a target is in. A banned player hears about their ban
    from the accounts refusal when they try to play, never from somebody
    else's `/profile`.

    The copy says "may not", not "has not", because the embed genuinely
    does not know which case it is answering.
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
            "**```No Profile```**\n"
            f"> {info_icon} There's nothing to show for **{user.name}**.\n"
            "> -# They may not have started collecting yet."
        )

        super().__init__(
            description = description,
            color       = Color.greyple(),
            timestamp   = utils.utcnow(),
        )
