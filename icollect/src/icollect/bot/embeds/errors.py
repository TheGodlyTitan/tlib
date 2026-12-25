"""
Error Embeds
~~~~~~~~~~~~
Every refusal whose wording is fixed at import time.

A refusal is four strings and an icon: a heading, a lead, the sentence
itself, and an optional footnote. `ErrorEmbed` holds the layout and the
subclasses declare only those, so a new refusal is six lines and reads
the same as every other one. Anything that has to interpolate runtime
state — a username, a card, a cap — builds its own description and
belongs in the feature module instead.
"""
from __future__ import annotations
from typing import TYPE_CHECKING, ClassVar

import discord
from discord import utils

if TYPE_CHECKING:
    from bot.icons import IconRegistry


__all__ = (
    "ErrorEmbed",
    "UnexpectedErrorEmbed",
    "UnderMaintenanceEmbed",
    "CommandDisabledEmbed",
    "AccessDeniedEmbed",
    "RateLimitedEmbed",
    "ComingSoonEmbed",
    "RegistrationClosedEmbed",
    "RestorationClosedEmbed",
    "DeletionCancelledEmbed",
    "DeletionClosedEmbed",
    "PoolUnavailableEmbed",
    "ChallengeFailedEmbed",
    "TimezoneRefusedEmbed",
)


ERROR_COLOR = discord.Color.red()
WARN_COLOR  = discord.Color.orange()


# ── Base ──────────────────────────────────────────────────────────────────────

class ErrorEmbed(discord.Embed):
    """
    One refusal, laid out the way every refusal is laid out.

    Subclasses declare the class attributes below and nothing else. The
    `message` is formatted against any keyword arguments passed through,
    which is how a refusal quotes a figure it was handed without needing
    its own `__init__`.

    Parameters
    ----------
    icons : `IconRegistry`
        Resolves the glyph named by `icon`.
    **fields
        Substituted into `message`. Omitted entirely for a refusal whose
        sentence carries no placeholder.

    Attributes
    ----------
    heading : `str`
        The code block at the top of the embed.
    icon : `str`
        Name of the UI icon, looked up with `IconRegistry.get_ui`.
    lead : `str`
        Short bolded opener before the message, e.g. "Sorry!".
    message : `str`
        The sentence itself. May carry `str.format` placeholders.
    note : `str` | `None`
        A subtext footnote under the message. None omits the line.
    embed_color : `discord.Color`
        The sidebar colour. Red unless a subclass says otherwise.
    """

    heading:     ClassVar[str]
    icon:        ClassVar[str]
    lead:        ClassVar[str]
    message:     ClassVar[str]
    note:        ClassVar[str | None]    = None
    embed_color: ClassVar[discord.Color] = ERROR_COLOR

    def __init__(self, icons: IconRegistry, **fields: object) -> None:
        message = self.message.format(**fields) if fields else self.message

        description = (
            f"**```{self.heading}```**\n"
            f"> - {icons.get_ui(self.icon)}  **{self.lead}** *{message}*"
        )

        if self.note:
            description += f"\n> -# {self.note}"

        super().__init__(
            description = description,
            color       = self.embed_color,
            timestamp   = utils.utcnow(),
        )


# ── Global ────────────────────────────────────────────────────────────────────

class UnexpectedErrorEmbed(ErrorEmbed):
    """
    Last resort, shown when nothing else claimed the error.

    Takes an override so a caller that knows what went wrong can say so
    without declaring a subclass for a one-off sentence.
    """

    heading = "Unexpected Error"
    icon    = "triangle_alert"
    lead    = "Oops!"
    message = "An unexpected error occurred. Please try again later."

    def __init__(
        self,
        icons:   IconRegistry,
        message: str | None = None,
    ) -> None:
        if message:
            self.message = message

        super().__init__(icons)


class UnderMaintenanceEmbed(ErrorEmbed):
    """Shown when a player attempts an action that is under maintenance."""

    heading = "Under Maintenance"
    icon    = "settings"
    lead    = "Sorry!"
    message = "This feature is temporarily unavailable."
    note    = "Please check back later!"


class CommandDisabledEmbed(ErrorEmbed):
    """Shown when a player invokes a command that has been disabled."""

    heading = "Command Unavailable"
    icon    = "message_square_warning"
    lead    = "Sorry!"
    message = "This command has been disabled."
    note    = "Please check back later!"


class AccessDeniedEmbed(ErrorEmbed):
    """
    Shown when a player invokes a restricted command.

    Also the admin panel's refusal, which is why it lives here rather
    than in the admin cog: a non-admin reaching `/admin` is told the
    same thing as a non-admin reaching anything else gated.
    """

    heading = "Access Denied"
    icon    = "shield_ban"
    lead    = "Nope!"
    message = "You do not have permission to use this command."


class RateLimitedEmbed(ErrorEmbed):
    """
    Shown when a player invokes a command that is on cooldown.

    Parameters
    ----------
    icons : `IconRegistry`
        Resolves the clock glyph.
    retry_after : `float`
        Seconds until the cooldown expires.
    """

    heading = "Rate Limited"
    icon    = "clock_alert"
    lead    = "Slow Down!"
    message = "Try again in `{retry_after:.1f}s`."

    def __init__(self, icons: IconRegistry, retry_after: float) -> None:
        super().__init__(icons, retry_after=retry_after)


class ComingSoonEmbed(ErrorEmbed):
    """Shown when a player invokes an unimplemented command or page."""

    heading = "Coming Soon"
    icon    = "clock_alert"
    lead    = "Sorry!"
    message = "This feature is unavailable at this time."


# ── Accounts ──────────────────────────────────────────────────────────────────

class RegistrationClosedEmbed(ErrorEmbed):
    """Shown when a player attempts /register while onboarding is closed."""

    heading = "Registration Closed"
    icon    = "lock"
    lead    = "Sorry!"
    message = "Player registration is currently closed."
    note    = "Please check back later!"


class RestorationClosedEmbed(ErrorEmbed):
    """Shown when a player attempts /restore while restoration is disabled."""

    heading = "Restoration Closed"
    icon    = "lock"
    lead    = "Sorry!"
    message = "Account restoration is currently disabled."
    note    = "Please check back later!"


class DeletionCancelledEmbed(ErrorEmbed):
    """
    Shown when a player submits the delete modal without typing the
    confirmation word.

    A modal cannot reject a field and reopen itself, so the refusal is
    reported and the player presses the button again.
    """

    heading     = "Deletion Cancelled"
    icon        = "circle_x"
    lead        = "Error!"
    message     = "Your confirmation did not match, so nothing was deleted."
    note        = "Your account is untouched."
    embed_color = WARN_COLOR


class DeletionClosedEmbed(ErrorEmbed):
    """Shown when a player attempts a deletion while it is disabled."""

    heading = "Deletion Closed"
    icon    = "lock"
    lead    = "Sorry!"
    message = "Account deletion is currently disabled."
    note    = "Please check back later!"


# ── Draw ──────────────────────────────────────────────────────────────────────

class PoolUnavailableEmbed(ErrorEmbed):
    """
    Shown when there is nothing drawable to give the player.

    Distinct from the feature being switched off: draws are open and the
    player is eligible, but the pool is empty — an unsynced catalog, or a
    filter that matches nothing. Worth its own refusal so the player is
    not told a feature is disabled when it is not.
    """

    heading     = "No Cards Available"
    icon        = "info"
    lead        = "Sorry!"
    message     = "There are no cards to draw from right now."
    note        = "This is being looked at — please check back shortly."
    embed_color = WARN_COLOR


class ChallengeFailedEmbed(ErrorEmbed):
    """
    Shown when a challenge is failed or left to expire.

    States plainly that nothing was spent, because the first thing a
    player will wonder is whether they lost a draw. They did not — the
    draw is refused before anything is written.
    """

    heading = "Check Failed"
    icon    = "triangle_alert"
    lead    = "Cancelled!"
    message = "That check did not pass, so the draw was cancelled."
    note    = "Nothing was spent — run `/draw` to try again."


class TimezoneRefusedEmbed(ErrorEmbed):
    """
    Shown when a timezone modal submission is refused.

    This happens when both inputs are filled, or when the text input
    contains an invalid IANA timezone key.
    """

    heading     = "Timezone Refused"
    icon        = "triangle_alert"
    lead        = "Sorry!"
    message     = "Please choose either the select menu or type a timezone, not both."
    embed_color = WARN_COLOR
