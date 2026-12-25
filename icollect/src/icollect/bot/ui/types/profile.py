from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    Protocol,
    runtime_checkable,
)
from dataclasses import dataclass

if TYPE_CHECKING:
    from lib.types import PlayerID
    from .generics import ButtonCallback


__all__ = (
    "ProfileSection",
    "ProfileEntry",
)


@dataclass(frozen=True)
class ProfileEntry:
    """
    One feature's row on a profile's navigation select.

    What the hub needs of a section and no more: the text, the
    subtitle, the icon key and what to run when it is picked. A
    section used to hand over a `ui.Button` instead, which carried the
    first three and was never drawn as a button once the row of them
    became one select — so the four `Open*Button` classes that existed
    only to be read for their label are gone and this is what replaced
    them.

    Satisfies `LabelledOption`, so `LabelledSelect` renders a profile's
    sections the way it already renders the admin panel's. `value` is
    the label, which is unique across a profile: the sections are
    distinct features and two of them sharing a name would read as one
    option twice whatever the value said.

    Attributes
    ----------
    label : `str`
        The option's text, naming the feature as a player knows it.
    summary : `str`
        The line under the label, saying what opening it shows.
    icon : `str`
        The option's emoji, as a key in `ui.yml`.
    on_click : `ButtonCallback`
        Called with the interaction when the option is picked. A
        section carrying a target closes over it, since the hub passes
        back nothing but the interaction.
    """

    label:    str
    summary:  str
    icon:     str
    on_click: ButtonCallback

    @property
    def value(self) -> str:
        """The string Discord returns when this option is picked."""
        return self.label


@runtime_checkable
class ProfileSection(Protocol):
    """
    What a feature has to offer to appear on a profile.

    The profile is the entry point for every per-player feature, and
    four more are queued behind the wishlist: settings, statistics,
    achievements and binders. Each is its own extension with its own
    commands and its own `enabled` switch, so the profile cannot
    import them and must not grow a branch per feature.

    Structural rather than inherited
    --------------------------------
    A `Protocol` is satisfied by having the method, so a section never
    imports this module to declare that it is one. The dependency runs
    one way: the profile knows the shape, the sections know nothing.
    `ProfileView` resolves each section by name through `bot.get_cog`
    and asks whatever it finds, so a feature that is not loaded and a
    feature with nothing to show are the same answer.

    `runtime_checkable` so the view can test for the method rather
    than catching `AttributeError`. That checks the method exists and
    nothing about its signature, which is all the view needs before
    calling it inside its own guard.

    A description rather than a component
    -------------------------------------
    A section returns a `ProfileEntry`, not the control that renders
    it. The hub draws one select for every section, so what a section
    hands over has to be the option's text and its handler; a
    component would be a second opinion about how the profile's
    navigation is drawn, held by every feature.

    The feature decides whether it applies
    --------------------------------------
    `is_self` is the one fact the hub knows and a section cannot
    infer, so it is passed in and the section answers. Settings
    returns None when it is not your own profile and its option simply
    does not appear. The hub holds no rule about who may see what,
    which is what stops it growing a permission model it would then
    have to keep correct for five features.
    """

    def profile_entry(
        self,
        target_id: PlayerID,
        *,
        is_self:   bool,
    ) -> ProfileEntry | None:
        """
        Return this feature's option for one profile, or None.

        Parameters
        ----------
        target_id : `PlayerID`
            The player whose profile is being rendered, who is not
            necessarily the viewer.
        is_self : `bool`
            Whether the viewer is that player.

        Returns
        -------
        `ProfileEntry` | `None`
            The option to offer, or None when this feature does not
            apply to this profile.
        """
        ...
