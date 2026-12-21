from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass
from types import MappingProxyType
from enum import (
    StrEnum,
    auto,
)
from zoneinfo import ZoneInfo

if TYPE_CHECKING:
    from typing import Mapping


__all__ = (
    "SettingChoice",
    "SettingValue",
    "SettingGroup",
    "NotifyTarget",
    "SettingSpec",
    "PlayMode",
    "SETTINGS",
    "Setting",
)


class SettingGroup(StrEnum):
    """
    Which page of the settings menu a setting appears on.

    `GENERAL` is the page the menu opens on and holds the settings
    that belong to no one feature. Every other member is a feature's
    own page, reached from the menu's navigation select.

    Declaration order is menu order, and `GENERAL` is first because it
    is the page a player arrives at.

    Members
    -------
    `GENERAL`      - Settings that are not any one feature's business.
    `DRAW`         - Settings for drawing cards.
    `LEVELING`     - Settings for levels and unlocks.
    `PROFILE`      - Settings for what a profile shows other players.
    `PAYMENTS`     - Settings for player-to-player payments.
    `WISHLIST`     - Settings for the cards a player wants.
    `ACHIEVEMENTS` - Settings for what a player has earned.
    `DAILIES`      - Settings for the daily reward.
    `GRADING`      - Settings for sending a card away to be graded.
    `BINDER`       - Settings for browsing a collection.
    """

    GENERAL      = auto()
    DRAW         = auto()
    LEVELING     = auto()
    PROFILE      = auto()
    PAYMENTS     = auto()
    WISHLIST     = auto()
    ACHIEVEMENTS = auto()
    DAILIES      = auto()
    GRADING      = auto()
    BINDER       = auto()


class PlayMode(StrEnum):
    """
    How the bot formats an embed for one player's client.

    Nothing reads this yet: every embed renders the same for either
    client. The setting exists ahead of that work so a player's choice
    is already recorded when the formatting lands, rather than
    defaulting the whole player base on the day it ships.

    Members
    -------
    `PC`      - Longer embeds carrying more information.
    `MOBILE`  - Compressed embeds carrying less.
    `DYNAMIC` - Whichever matches the player's current presence.
    """

    PC      = auto()
    MOBILE  = auto()
    DYNAMIC = auto()

    # ── Copy ──────────────────────────────────────────────────────────────────

    @property
    def label(self) -> str:
        """
        Human-readable display label.

        A table rather than title case, because `PC` is an initialism
        that `"pc".title()` renders as `Pc`.
        """
        return _PLAY_MODES[self][0]

    @property
    def description(self) -> str:
        """One line saying what choosing this mode does."""
        return _PLAY_MODES[self][1]


# Each mode's label and its one line of player-facing copy. Beside the
# enum rather than on it, matching `SETTINGS` below: the member names
# the mode, the table carries the wording.
_PLAY_MODES: Mapping[PlayMode, tuple[str, str]] = MappingProxyType({
    PlayMode.PC: (
        "PC",
        "Longer embeds carrying more information.",
    ),
    PlayMode.MOBILE: (
        "Mobile",
        "Compressed embeds carrying less information.",
    ),
    PlayMode.DYNAMIC: (
        "Dynamic",
        "Matched to your Discord presence automatically.",
    ),
})


class NotifyTarget(StrEnum):
    """
    Where one kind of message reaches a player.

    `CHANNEL` is an ephemeral followup on the interaction that earned
    the message, so it arrives where the player is standing and nobody
    else sees it. `DM` is a direct message, which a player who has
    closed theirs cannot be sent.

    A setting taking this is stored in a typed column, which raises on
    a value naming no member rather than falling back. Retiring one of
    these costs a migration that rewrites every row holding it.

    Members
    -------
    `OFF`     - Nothing is sent.
    `CHANNEL` - An ephemeral followup, where the player already is.
    `DM`      - A direct message from the bot.
    """

    OFF     = auto()
    CHANNEL = auto()
    DM      = auto()

    # ── Copy ──────────────────────────────────────────────────────────────────

    @property
    def label(self) -> str:
        """
        Human-readable display label.

        A table rather than title case, because `DM` is an initialism
        that `"dm".title()` renders as `Dm`.
        """
        return _NOTIFY_TARGETS[self][0]

    @property
    def description(self) -> str:
        """One line saying where this target puts the message."""
        return _NOTIFY_TARGETS[self][1]


# Each target's label and its one line of player-facing copy. Beside
# the enum rather than on it, matching `_PLAY_MODES` above.
_NOTIFY_TARGETS: Mapping[NotifyTarget, tuple[str, str]] = MappingProxyType({
    NotifyTarget.OFF: (
        "Off",
        "Don't send this one at all.",
    ),
    NotifyTarget.CHANNEL: (
        "Channel",
        "Where you are, visible only to you.",
    ),
    NotifyTarget.DM: (
        "DM",
        "A direct message from the bot.",
    ),
})


type SettingChoice = PlayMode | ZoneInfo | NotifyTarget
"""A setting's value when it is picked from a list, not flipped."""


type SettingValue = bool | SettingChoice
"""One setting's effective value — a toggle, a mode, or a zone."""


# How a boolean is spelled in `player_settings.value`. Words rather than
# "1" and "0", so a row stays readable next to a `dynamic` on the row
# below it.
_TRUE  = "true"
_FALSE = "false"


@dataclass(frozen=True, slots=True)
class SettingSpec:
    """
    Everything about a setting that its name cannot carry.

    The default's *type* is the setting's type
    -----------------------------------------
    `player_settings.value` is one text column holding every setting,
    so a row's meaning depends on which setting it is for. `kind`
    reads that off `default`, which means a spec cannot declare one
    type and default to another: `SettingSpec(default=True)` is a
    toggle and `SettingSpec(default=PlayMode.DYNAMIC)` is a mode, with
    no second field to disagree.

    That is also what makes a non-boolean setting cost nothing but an
    entry here — no column, and no migration.

    Attributes
    ----------
    group : `SettingGroup`
        The page this setting appears on. Explicit rather than derived
        from the member's name: `PUBLIC_BALANCES` is a profile setting
        while `PAYMENT_RECEIPTS` is a payments one, and no prefix
        separates them.
    default : `SettingValue`
        The value a player who has never changed this one holds. A
        player who has changed it has a row, and the row wins.
    description : `str`
        One line of player-facing copy saying what the setting does.
    label : `str` | `None`
        Display label, when the one derived from the member's name is
        wrong. `None` for all but `LEVEL_UP_MESSAGES`, which is
        hyphenated, and `PUBLIC_VIEWS`, which reads as View Counts.
    """

    group:       SettingGroup
    default:     SettingValue
    description: str
    label:       str | None = None

    # ── Value Type ────────────────────────────────────────────────────────────

    @property
    def kind(self) -> type[bool] | type[SettingChoice]:
        """The type this setting's value takes, read off `default`."""
        return type(self.default)

    @property
    def is_toggle(self) -> bool:
        """Whether this setting is a plain on/off switch."""
        return self.kind is bool

    @property
    def choices(self) -> tuple[SettingChoice, ...]:
        """
        Every value this setting accepts, in declaration order.

        What the mode modal offers, and the modal renders one option
        per entry, so a choice enum may hold no more than the
        twenty-five a Discord select takes. A toggle has no choices to
        offer — picking it inverts it — so this is empty for one
        rather than `(True, False)`.

        Returns
        -------
        `tuple[SettingChoice, ...]`
            The accepted values, or an empty tuple for a toggle.
        """
        if self.is_toggle or not issubclass(self.kind, StrEnum):
            return ()
        return tuple(self.kind)

    # ── Storage ───────────────────────────────────────────────────────────────

    def decode(self, stored: str, /) -> SettingValue:
        """
        Read one stored value back as the type this setting takes.

        Parameters
        ----------
        stored : `str`
            The text held in `player_settings.value`.

        Returns
        -------
        `SettingValue`
            The decoded value.

        Raises
        ------
        ValueError
            If a mode setting's stored text names no member. A toggle
            cannot raise: anything that is not `"true"` reads as off.
        """
        if self.is_toggle:
            return stored == _TRUE
        return self.kind(stored)

    @staticmethod
    def encode(value: SettingValue, /) -> str:
        """
        Render one value as the text to store for it.

        Parameters
        ----------
        value : `SettingValue`
            The value to store.

        Returns
        -------
        `str`
            Its stored form.
        """
        if isinstance(value, bool):
            return _TRUE if value else _FALSE

        if isinstance(value, ZoneInfo):
            return value.key

        return value.value


class Setting(StrEnum):
    """
    Identifies one per-player preference.

    Values are stored as lowercase slugs in `player_settings`, one row
    per setting a player has changed. A player with no row holds the
    default, so a member can be added here without touching the schema
    and without backfilling a row per player.

    Everything but the name lives in `SETTINGS`
    -------------------------------------------
    A member's page, default, type and copy are all entries in the
    table below, which is the one to read and to edit. None of them is
    derivable from the name — `PUBLIC_BALANCES` and `PAYMENT_RECEIPTS`
    sit on different pages with no prefix to tell them apart, and
    `PLAY_MODE` is not a toggle at all.

    An earlier version did derive the page, from a `NOTIFY_` prefix on
    every notification setting. Feature pages ended that: Level-Up
    Messages and Payment Receipts are both notifications and both
    belong to a feature rather than to a page of their own.

    Which settings a player can actually *see* lives in
    `config/game/settings.yml`, for the same reason the level an
    `Unlock` arrives at lives in `leveling.yml`: a toggle a player can
    flip that changes nothing is worse than no toggle, so an operator
    lists one as its consumer ships. Code names the member, config
    reveals it.

    Members
    -------
    General:
        `PLAY_MODE`, `ACCOUNT_TIMEZONE`, `GAME_ANNOUNCEMENTS`
    Draw:
        `DRAW_IMAGES`, `DRAW_BROADCAST`, `DRAW_REVEALS`,
        `CONFIRM_DISCARDS`
    Leveling:
        `LEVEL_UP_MESSAGES`
    Profile:
        `PUBLIC_PROFILE`, `PUBLIC_BALANCES`, `PUBLIC_VIEWS`
    Payments:
        `ACCEPT_PAYMENTS`, `PAYMENT_RECEIPTS`
    Wishlist:
        `PUBLIC_WISHLIST`
    Achievements:
        `ACHIEVEMENT_NOTIFICATIONS`
    Grading:
        `CONFIRM_GRADING`, `GRADING_NOTIFICATIONS`
    Binder:
        `PUBLIC_BINDER`
    """

    # ── General ───────────────────────────────────────────────────────────────

    PLAY_MODE          = auto()
    ACCOUNT_TIMEZONE   = auto()
    GAME_ANNOUNCEMENTS = auto()

    # ── Draw ──────────────────────────────────────────────────────────────────

    DRAW_IMAGES      = auto()
    DRAW_BROADCAST   = auto()
    DRAW_REVEALS     = auto()
    CONFIRM_DISCARDS = auto()

    # ── Leveling ──────────────────────────────────────────────────────────────

    LEVEL_UP_MESSAGES = auto()

    # ── Profile ───────────────────────────────────────────────────────────────

    PUBLIC_PROFILE  = auto()
    PUBLIC_BALANCES = auto()
    PUBLIC_VIEWS    = auto()

    # ── Payments ──────────────────────────────────────────────────────────────

    ACCEPT_PAYMENTS  = auto()
    PAYMENT_RECEIPTS = auto()

    # ── Wishlist ──────────────────────────────────────────────────────────────

    PUBLIC_WISHLIST = auto()

    # ── Achievements ──────────────────────────────────────────────────────────

    ACHIEVEMENT_NOTIFICATIONS = auto()

    # ── Grading ───────────────────────────────────────────────────────────────

    CONFIRM_GRADING       = auto()
    GRADING_NOTIFICATIONS = auto()

    # ── Binder ────────────────────────────────────────────────────────────────

    PUBLIC_BINDER = auto()

    # ── Metadata ──────────────────────────────────────────────────────────────

    @property
    def spec(self) -> SettingSpec:
        """This setting's page, default, type and copy, from `SETTINGS`."""
        return SETTINGS[self]

    @property
    def group(self) -> SettingGroup:
        """Which page of the settings menu this one appears on."""
        return SETTINGS[self].group

    @property
    def default(self) -> SettingValue:
        """The value this holds for a player who has never changed it."""
        return SETTINGS[self].default

    @property
    def label(self) -> str:
        """
        Human-readable display label.

        The member's name in title case, unless its spec overrides it.
        """
        override = SETTINGS[self].label
        if override is not None:
            return override
        return self.name.replace("_", " ").title()


# ── Table ─────────────────────────────────────────────────────────────────────

SETTINGS: Mapping[Setting, SettingSpec] = MappingProxyType({

    # ── General ───────────────────────────────────────────────────────────────

    Setting.PLAY_MODE: SettingSpec(
        group       = SettingGroup.GENERAL,
        default     = PlayMode.DYNAMIC,
        description = "How embeds are sized for your Discord client.",
    ),
    Setting.ACCOUNT_TIMEZONE: SettingSpec(
        group       = SettingGroup.GENERAL,
        default     = ZoneInfo("Etc/UTC"),
        description = "The zone your daily reward resets at midnight in.",
    ),
    Setting.GAME_ANNOUNCEMENTS: SettingSpec(
        group       = SettingGroup.GENERAL,
        default     = True,
        description = "DM you when an announcement goes out to everyone.",
    ),

    # ── Draw ──────────────────────────────────────────────────────────────────

    Setting.DRAW_IMAGES: SettingSpec(
        group       = SettingGroup.DRAW,
        default     = True,
        description = "Show the card's image when you draw it.",
    ),
    Setting.DRAW_BROADCAST: SettingSpec(
        group       = SettingGroup.DRAW,
        default     = True,
        description = "Announce your rarest pulls to the server.",
    ),
    Setting.DRAW_REVEALS: SettingSpec(
        group       = SettingGroup.DRAW,
        default     = True,
        description = "Hide a rare pull behind the card back first.",
    ),
    Setting.CONFIRM_DISCARDS: SettingSpec(
        group       = SettingGroup.DRAW,
        default     = True,
        description = "Ask you to confirm before a drawn card is binned.",
    ),

    # ── Leveling ──────────────────────────────────────────────────────────────

    Setting.LEVEL_UP_MESSAGES: SettingSpec(
        group       = SettingGroup.LEVELING,
        default     = NotifyTarget.CHANNEL,
        description = "Where you hear about a level you just reached.",
        label       = "Level-Up Messages",
    ),

    # ── Profile ───────────────────────────────────────────────────────────────

    Setting.PUBLIC_PROFILE: SettingSpec(
        group       = SettingGroup.PROFILE,
        default     = True,
        description = "Let other players open your profile.",
    ),
    Setting.PUBLIC_BALANCES: SettingSpec(
        group       = SettingGroup.PROFILE,
        default     = True,
        description = "Let other players see your balances.",
    ),
    Setting.PUBLIC_VIEWS: SettingSpec(
        group       = SettingGroup.PROFILE,
        default     = True,
        description = "Count the players who open your profile.",
        label       = "View Counts",
    ),

    # ── Payments ──────────────────────────────────────────────────────────────

    Setting.ACCEPT_PAYMENTS: SettingSpec(
        group       = SettingGroup.PAYMENTS,
        default     = True,
        description = "Let other players send you currency.",
    ),
    Setting.PAYMENT_RECEIPTS: SettingSpec(
        group       = SettingGroup.PAYMENTS,
        default     = True,
        description = "DM you a receipt when another player pays you.",
    ),

    # ── Wishlist ──────────────────────────────────────────────────────────────

    Setting.PUBLIC_WISHLIST: SettingSpec(
        group       = SettingGroup.WISHLIST,
        default     = True,
        description = "Let other players read your wishlist.",
    ),

    # ── Achievements ──────────────────────────────────────────────────────────

    Setting.ACHIEVEMENT_NOTIFICATIONS: SettingSpec(
        group       = SettingGroup.ACHIEVEMENTS,
        default     = NotifyTarget.DM,
        description = "Where you hear about an achievement you earned.",
    ),

    # ── Grading ───────────────────────────────────────────────────────────────

    Setting.CONFIRM_GRADING: SettingSpec(
        group       = SettingGroup.GRADING,
        default     = True,
        description = "Ask you to confirm before a card is sent away.",
    ),
    Setting.GRADING_NOTIFICATIONS: SettingSpec(
        group       = SettingGroup.GRADING,
        default     = True,
        description = "DM you when a card is back from the grader.",
    ),

    # ── Binder ────────────────────────────────────────────────────────────────

    Setting.PUBLIC_BINDER: SettingSpec(
        group       = SettingGroup.BINDER,
        default     = True,
        description = "Let other players browse your binder.",
    ),
})
