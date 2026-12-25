from __future__ import annotations
from typing import TYPE_CHECKING
import logging

from .base import BaseView
from ..selects import LabelledSelect
from ..types import ProfileSection

if TYPE_CHECKING:
    from typing import Sequence
    from discord import Interaction
    from lib.types import PlayerID
    from bot.client import BotClient
    from ..types import ProfileEntry


__all__ = (
    "ProfileView",
)


LOG = logging.getLogger(__name__)


class ProfileView(BaseView):
    """
    The profile's navigation: one select, one option per feature.

    The profile is the entry point for every per-player feature, and
    this is the whole of the mechanism. It reads an ordered list of
    section names from config, resolves each by name through
    `bot.get_cog`, and offers whatever comes back. Adding the fifth
    feature costs one method on its own cog and one line in
    `profile.yml`, and costs this class nothing.

    Why one select rather than a row of buttons
    -------------------------------------------
    Five buttons fill a Discord component row, and the sections
    outgrew it. A select holds twenty-five options, so the sixth
    feature is a config line rather than a redesign, and each option
    carries a line of its own saying what it opens — which a button
    had nowhere to put.

    Why the list is config rather than discovery
    --------------------------------------------
    Scanning every loaded cog for the method would register a feature
    automatically, and would leave the option order to whatever order
    the loader happened to use. Ordering has to be decided somewhere,
    and `profile.yml` is the file an operator can review, matching how
    `currencies` already decides what a profile shows and in what
    order. The cost is that a new feature needs a config line or its
    option does not appear, and the symptom is silence.

    Why a section cannot break the profile
    --------------------------------------
    Every call reaches into a package this one does not own. An
    exception from any `profile_entry` would otherwise surface as a
    failed `/me` rather than as one missing option, so each is caught
    and logged with the section's name and the rest still render. That
    is `ExtensionLoader`'s rule applied one level down: a profile
    missing one option beats no profile.

    Components
    ----------
    One `LabelledSelect`, carrying an option per configured section
    that offered one. Absent entirely when none did.
    """

    PLACEHOLDER = "Open a feature..."

    def __init__(
        self,
        bot:       BotClient,
        *,
        target_id: PlayerID,
        is_self:   bool,
        sections:  Sequence[str],
        timeout:   float = 180.0,
    ) -> None:
        super().__init__(timeout=timeout)

        entries = self._entries(bot, sections, target_id, is_self=is_self)

        if entries:
            self.add_item(LabelledSelect(
                icons       = bot.icons,
                rows        = entries,
                on_click    = self._open,
                placeholder = self.PLACEHOLDER,
            ))

    # ── Sections ──────────────────────────────────────────────────────────────

    @classmethod
    def _entries(
        cls,
        bot:       BotClient,
        sections:  Sequence[str],
        target_id: PlayerID,
        *,
        is_self:   bool,
    ) -> list[ProfileEntry]:
        """
        Ask every configured section for its option, in order.

        Parameters
        ----------
        bot : `BotClient`
            The bot, for its cog registry.
        sections : `Sequence[str]`
            The section cog names, as `profile.yml` lists them.
        target_id : `PlayerID`
            The player whose profile is being rendered.
        is_self : `bool`
            Whether the viewer is that player.

        Returns
        -------
        `list[ProfileEntry]`
            What the sections offered, in configured order. Empty when
            none of them did.
        """
        entries = []

        for name in sections:
            entry = cls._entry(bot, name, target_id, is_self=is_self)
            if entry is not None:
                entries.append(entry)

        return entries

    @staticmethod
    def _entry(
        bot:       BotClient,
        name:      str,
        target_id: PlayerID,
        *,
        is_self:   bool,
    ) -> ProfileEntry | None:
        """
        Ask one named section for its option.

        Parameters
        ----------
        bot : `BotClient`
            The bot, for its cog registry.
        name : `str`
            The section's cog name, as `profile.yml` lists it.
        target_id : `PlayerID`
            The player whose profile is being rendered.
        is_self : `bool`
            Whether the viewer is that player.

        Returns
        -------
        `ProfileEntry` | `None`
            The option, or None when the section is not loaded, does
            not implement the protocol, has nothing to show, or
            raised.
        """
        cog = bot.get_cog(name)

        if not isinstance(cog, ProfileSection):
            # Not loaded, or loaded and not a section. Both are
            # ordinary: a feature listed before it is built, and a cog
            # with nothing to put on a profile.
            return None

        try:
            return cog.profile_entry(target_id, is_self=is_self)
        except Exception:
            LOG.exception("Profile section %r failed to build its entry", name)
            return None

    # ── Selection ─────────────────────────────────────────────────────────────

    @staticmethod
    async def _open(interaction: Interaction, entry: ProfileEntry) -> None:
        """
        Hand the pick to whichever section offered it.

        The hub answers nothing itself: the section opens its own
        screen over this message or beside it, as that feature decides.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The pick to answer.
        entry : `ProfileEntry`
            The option that was picked.
        """
        await entry.on_click(interaction)

    # ── State ─────────────────────────────────────────────────────────────────

    @property
    def is_empty(self) -> bool:
        """
        Whether no section contributed anything.

        The caller sends a bare embed rather than an empty view, so a
        profile with no sections configured renders exactly as it did
        before this class existed.
        """
        return not self.children
