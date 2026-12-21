"""
Leveling Embeds
~~~~~~~~~~~~~~~
A player's progression, and the notice that it moved. The bar itself
is `helpers.progress_bar`, which draws the cells `ui.yml` names.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from discord import (
    Embed,
    Color,
    utils,
)

from .helpers import progress_bar

if TYPE_CHECKING:
    from discord import Member, User
    from bot.icons import IconRegistry
    from api.leveling import PlayerProgression, XPGrant


__all__ = (
    "LevelUpEmbed",
    "LevelEmbed",
)


class LevelEmbed(Embed):
    """
    One player's progression, as `/level` renders it.

    Only ever their own. XP is private, and nothing here takes a
    target: the command has no user parameter and the profile button
    appears on nobody else's profile. See `PlayerProgression`, which
    is built for the reader and no one else.

    Why there is no XP requirement on the page
    ------------------------------------------
    Total XP earned is shown. How much the next level costs, and how
    much of it is left, are not — the bar carries that, and carries it
    as an impression rather than a number. A player should be able to
    see they are nearly there without being able to work out that they
    are 83 XP short, which is the difference between a progression
    they feel and one they arithmetic their way through.
    """

    def __init__(
        self,
        icons:       IconRegistry,
        progression: PlayerProgression,
        user:        User | Member,
        *,
        bar_width:   int,
    ) -> None:
        self._icons       = icons
        self._progression = progression
        self._user        = user
        self._bar_width   = bar_width

        super().__init__(
            description = self._build_description(),
            color       = Color.blurple(),
            timestamp   = utils.utcnow(),
        )

        self.set_thumbnail(url=user.display_avatar.url)
        self._add_progress()
        self._add_next_unlock()

    # ── Description ───────────────────────────────────────────────────────────

    def _build_description(self) -> str:
        """The heading and the player."""
        avatar = self._icons.get_ui("user")

        return (
            "**```Your Level```**\n"
            f"> - {avatar}  <@{self._user.id}>\n\n"
        )

    # ── Fields ────────────────────────────────────────────────────────────────

    def _add_progress(self) -> None:
        """The level, the XP earned, and the bar between them."""
        progression = self._progression
        icon        = self._icons.get_ui("trending_up")
        star        = self._icons.get_ui("circle_star")
        sparkles    = self._icons.get_ui("sparkles")

        bar   = progress_bar(self._icons, progression.progress, self._bar_width)
        lines = [
            f"- {star}  **Level:** `{progression.level}`",
            f"- {sparkles}  **XP:** `{progression.xp:,}`",
        ]

        if progression.is_max:
            lines.append(f"{bar} *(max level)*")
        else:
            lines.append(bar)

        self.add_field(
            name   = f"{icon}   Progress",
            value  = ">>> " + "\n".join(lines),
            inline = False,
        )

    def _add_next_unlock(self) -> None:
        """
        What arrives next, and when.

        Dropped entirely once nothing further is reachable, whether
        the player holds every unlock or the rest have no level yet.
        A field reading "nothing left" is worse than no field: it
        turns the end of the curve into a small disappointment on a
        page that otherwise only reports progress.
        """
        upcoming = self._progression.next_unlock

        if upcoming is None:
            return

        icon  = self._icons.get_ui("lock")
        count = len(self._progression.unlocked)

        self.add_field(
            name  = f"{icon}   Next Unlock",
            value = (
                ">>> "
                f"- **{upcoming.unlock.label}** at level "
                f"`{upcoming.level}`\n"
                f"-# {count} unlocked so far"
            ),
            inline = False,
        )


class LevelUpEmbed(Embed):
    """
    Tells a player they just levelled up.

    Reports the level reached rather than the levels crossed. One grant
    can cross two thresholds, and a player who gained enough XP for two
    at once cares what they are now.

    The unlock line is dropped on a level that carries nothing, which
    is most of them: twelve levels out of a hundred grant a feature.
    Padding the other eighty-eight with "no new features" would turn
    every level-up into a small disappointment.

    Carries no name or avatar. The message is sent only to the player
    it is about, on the interaction they are already looking at.

    Parameters
    ----------
    icons : `IconRegistry`
        The bot's icon registry.
    grant : `XPGrant`
        The grant that crossed the threshold. Its `levelled_up` is
        assumed true; the caller decides whether there is anything to
        announce.
    """

    def __init__(
        self,
        icons: IconRegistry,
        grant: XPGrant,
    ) -> None:
        trophy = icons.get_ui("trophy")

        description = (
            "**```Level Up```**\n"
            f"> {trophy}  You reached level `{grant.level}`."
        )

        if grant.unlocked:
            star   = icons.get_ui("star_plus")
            earned = ", ".join(
                f"**{unlock.label}**" for unlock in grant.unlocked
            )
            description += f"\n> {star}  Unlocked {earned}."

        super().__init__(
            description = description,
            color       = Color.gold(),
            timestamp   = utils.utcnow(),
        )
