"""
Achievement Embeds
~~~~~~~~~~~~~~~~~~
What a player is told when they earn something, and the page listing
what they have earned and what is left.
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
    from typing import Sequence
    from discord import Member, User
    from lib.enums import (
        AchievementGroup,
        Currency,
    )
    from bot.icons import IconRegistry
    from api.achievements import (
        AchievementDefinition,
        AchievementEntry,
        AchievementBoard,
    )


__all__ = (
    "AchievementsEarnedEmbed",
    "AchievementsEmbed",
)


class AchievementsEarnedEmbed(Embed):
    """
    Tells a player what they just earned, and what it paid.

    One message for however many landed at once. Earning two is rare
    and only happens to a player whose first evaluation comes late, but
    a message each would arrive as a column of near-identical embeds
    under the thing they were actually doing.

    A hidden achievement is named here
    ----------------------------------
    `hidden` conceals an entry until it is earned, and this is the
    moment it is earned. Withholding the name here would leave the
    player with a reward and no idea what for.

    Carries no name or avatar. The message is sent only to the player
    it is about, on the interaction they are already looking at.

    Parameters
    ----------
    icons : `IconRegistry`
        The bot's icon registry.
    earned : `Sequence[AchievementDefinition]`
        What was earned, in the order the service returned. Never
        empty; the caller decides whether there is anything to say.
    """

    def __init__(
        self,
        icons:  IconRegistry,
        earned: Sequence[AchievementDefinition],
    ) -> None:
        self._icons  = icons
        self._earned = earned

        super().__init__(
            description = self._build_description(),
            color       = Color.gold(),
            timestamp   = utils.utcnow(),
        )

        self._add_rewards()

    # ── Description ───────────────────────────────────────────────────────────

    def _build_description(self) -> str:
        """The heading, then one line per achievement earned."""
        medal = self._icons.get_ui("medal")
        count = len(self._earned)
        lines = [
            f"> {medal}  **{definition.name}**\n"
            f"> -# {definition.description}"
            for definition in self._earned
        ]

        heading = "Achievement Earned"
        if count > 1:
            noun    = plural(count, "Achievement")
            heading = f"{count} {noun} Earned"

        return f"**```{heading}```**\n" + "\n".join(lines)

    # ── Fields ────────────────────────────────────────────────────────────────

    def _add_rewards(self) -> None:
        """
        What the whole lot paid, summed.

        Dropped entirely when nothing was paid, which is what a
        definition with no reward block means. A field reading "no
        reward" would turn an achievement that is its own reward into a
        small disappointment.

        Summed across the earned rather than listed per achievement.
        The ledger is where each payment is itemised; this is a player
        being told what arrived in their balance.
        """
        xp:       int                 = 0
        earnings: dict[Currency, int] = {}

        for definition in self._earned:
            reward = definition.reward

            if reward is None:
                continue

            xp += reward.xp
            for currency, amount in reward.currency.items():
                earnings[currency] = earnings.get(currency, 0) + amount

        lines = []

        if xp:
            icon = self._icons.get_ui("xp")
            lines.append(f"- {icon}  `{xp:,}` XP")

        lines += [
            f"- {self._icons.get_currency(currency)}  `{amount:,}`"
            for currency, amount in earnings.items()
        ]

        if not lines:
            return

        coins = self._icons.get_ui("hand_coins")

        self.add_field(
            name   = f"{coins}   Reward",
            value  = ">>> " + "\n".join(lines),
            inline = False,
        )


class AchievementsEmbed(Embed):
    """
    One page of a player's achievements, as a table of what they hold
    and what is left.

    Only ever their own. Nothing here takes a target: the command has
    no user parameter and the profile button appears on nobody else's
    profile, which is how a page of concealed hints stays private.

    An unearned hidden achievement is not a row
    -------------------------------------------
    The service drops it before this sees the board, so there is no
    rule here about concealment and no placeholder row counting the
    secrets. The total is over what a player can see is there, which
    is why it can be smaller than the rows on screen: an earned hidden
    one shows and still moves nothing.

    One group at a time
    -------------------
    The board handed in is already narrowed to the group named, so the
    standing reads that group's figures and the heading names it. Rows
    keep the file's order within the group, which clusters a ladder
    together because the file writes one that way.

    The heading names the group rather than each row doing so, which
    keeps a page boundary from stranding a heading on one page with
    its rows on the next. A row carries its difficulty instead, the
    one piece of its own a reader cannot infer from where it is.

    Parameters
    ----------
    icons : `IconRegistry`
        The bot's icon registry.
    board : `AchievementBoard`
        The player's standing in the group being shown.
    user : `User` | `Member`
        The player reading, who is always the player it is about.
    rows : `Sequence[AchievementEntry]`
        The entries falling on this page.
    group : `AchievementGroup` | `None`
        The group being shown, named in the heading. None leaves the
        heading off, which is what an empty board gets.
    """

    def __init__(
        self,
        icons: IconRegistry,
        board: AchievementBoard,
        user:  User | Member,
        rows:  Sequence[AchievementEntry],
        group: AchievementGroup | None = None,
    ) -> None:
        self._icons = icons
        self._board = board
        self._user  = user
        self._rows  = rows
        self._group = group

        super().__init__(
            description = self._build_description(),
            color       = Color.blurple(),
            timestamp   = utils.utcnow(),
        )

        self.set_thumbnail(url=user.display_avatar.url)
        
    # ── Description ───────────────────────────────────────────────────────────

    def _build_description(self) -> str:
        """The heading, the standing, and the rows of this page."""
        icons  = self._icons
        board  = self._board
        avatar = icons.get_ui("user")
        trophy = icons.get_ui("trophy")

        return (
            "**```Your Achievements```**\n"
            f"> - {avatar}  <@{self._user.id}>\n"
            f"{self._build_group_line()}"
            f"> - {trophy}  **Earned:** `{board.earned}` of "
            f"`{board.total}`\n"
            "\n"
            f"{self._build_table()}"
        )

    def _build_group_line(self) -> str:
        """
        The line naming the group the standing and the rows
        belong to.

        Above the count rather than below it, because it says
        what the count counts.

        Empty when there is no group, which is an empty board.
        Kept on a board with one group, where it labels what is
        on screen rather than offering anywhere to go: the select
        is the control that comes and goes with there being a
        choice.

        Returns
        -------
        `str`
            The line, newline terminated, or nothing at all.
        """
        group = self._group

        if group is None:
            return ""

        icon = self._icons.get_enum(group)
        return f"> - {icon}  **Group:** {group.label}\n"

    # ── Table ─────────────────────────────────────────────────────────────────

    def _build_table(self) -> str:
        """
        One line per entry, or the line that says there are none.

        An unearned entry keeps its name and description: the
        description is the hint, and withholding it would leave a
        player nothing to aim at.

        Returns
        -------
        `str`
            The rows, newline separated.
        """
        if not self._rows:
            return "> -# *Nothing defined yet.*\n"

        return "\n".join(self._build_row(entry) for entry in self._rows)

    def _build_row(self, entry: AchievementEntry, /) -> str:
        """
        Render one entry.

        Parameters
        ----------
        entry : `AchievementEntry`
            The achievement and whether it is held.

        Returns
        -------
        `str`
            Two lines: the mark and the name, then the hint.
        """
        definition = entry.definition
        earned_at  = entry.earned_at

        if earned_at is None:
            mark = self._icons.get_ui("lock")
            when = ""
        else:
            mark  = self._icons.get_ui("medal")
            stamp = utils.format_dt(earned_at, "R")
            when  = f" {stamp}"

        tier = self._icons.get_enum(definition.difficulty)

        return (
            f"> {mark} {tier}  **{definition.name}**{when}\n"
            f"> -# {definition.description}"
        )
