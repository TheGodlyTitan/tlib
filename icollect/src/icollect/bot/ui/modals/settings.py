from __future__ import annotations
from typing import TYPE_CHECKING

from discord import (
    SelectOption,
    ui,
)

from .generics import BaseModal

if TYPE_CHECKING:
    from typing import Awaitable, Callable
    from discord import Interaction
    from lib.enums import (
        SettingChoice,
        Setting,
    )

    type ModeCallback = Callable[
        [Interaction, Setting, SettingChoice],
        Awaitable[None],
    ]


__all__ = (
    "SettingModeModal",
)


class SettingModeModal(BaseModal):
    """
    Collects the chosen value for a setting that is not a toggle.

    A toggle needs no modal: picking it in the menu's select inverts
    it, and that is the whole gesture. A mode has three values and no
    inverse, so it needs a control that states them — which is this.

    Why a modal rather than a second select on the menu
    ---------------------------------------------------
    The menu's rows are spoken for: the settings select, the page
    select, and the row carrying Back and Delete Account. A third
    select would have to appear and disappear as a mode setting was
    picked, which reflows the menu under the player's cursor and puts
    the Delete Account button somewhere different depending on what
    they last touched.

    A modal also makes the change explicit. Submitting is the write; a
    dismissed modal leaves the setting alone, which a select on the
    menu could not offer — picking an option there *is* the write.

    Why the modal holds a select and not a text field
    -------------------------------------------------
    A Discord modal used to hold text inputs only, which would have
    made a multi-value setting a typed string with a parse-error path
    to design. `ui.Label` takes any component, so the modal offers the
    accepted values as options and a submission cannot name one that
    is not among them.

    Driven by the setting
    ---------------------
    The title, the options, their copy and the values a submission may
    carry all come from the setting's own `SettingSpec`, so this is
    not a Play Mode modal — it is the modal any choice setting gets.
    Account Timezone is the second, and it cost an enum and a table
    entry.

    That is also the one bound on a choice enum: a Discord select
    holds twenty-five options and `_build_options` renders one per
    accepted value, so an enum with a twenty-sixth member would render
    a modal Discord refuses.
    """

    def __init__(
        self,
        setting:   Setting,
        current:   SettingChoice,
        on_submit: ModeCallback,
    ) -> None:
        super().__init__(title=setting.label)

        self._setting   = setting
        self._on_submit = on_submit

        self._choice = ui.Label(
            text        = setting.label,
            description = setting.spec.description[:100],
            component   = ui.Select(
                placeholder = "Select a value...",
                min_values  = 1,
                max_values  = 1,
                options     = self._build_options(setting, current),
            ),
        )
        self.add_item(self._choice)

    # ── Options ───────────────────────────────────────────────────────────────

    @staticmethod
    def _build_options(
        setting: Setting,
        current: SettingChoice,
        /,
    ) -> list[SelectOption]:
        """
        One option per value the setting accepts, in declaration order.

        The current value is marked `default`, unlike the menu's own
        selects: this control has not written anything yet, so showing
        what the setting is now is what the player needs to decide
        whether to change it.

        Parameters
        ----------
        setting : `Setting`
            The setting being changed, read for its accepted values.
        current : `SettingChoice`
            The player's current value, marked as selected.

        Returns
        -------
        `list[SelectOption]`
            The options, in the setting's declaration order.
        """
        return [
            SelectOption(
                label       = choice.label,
                value       = choice.value,
                description = choice.description[:100],
                default     = choice is current,
            )
            for choice in setting.spec.choices
        ]

    # ── Submission ────────────────────────────────────────────────────────────

    async def on_submit(self, interaction: Interaction) -> None:
        """
        Hand the chosen value to the menu, which writes it.

        A submission carrying nothing this setting accepts is answered
        and dropped rather than raising, the same way the selects on
        the menu itself drop one. Discord will not produce one from the
        options above, so this is the crafted-interaction case rather
        than a case the player can reach.

        The accepted set is read off the setting, so a timezone cannot
        be submitted for Play Mode even though both are spelled as a
        slug by the time Discord sends it back.

        Parameters
        ----------
        interaction : `discord.Interaction`
            The submission to answer.
        """
        accepted = {
            choice.value: choice
            for choice in self._setting.spec.choices
        }
        chosen = [
            accepted[value]
            for value in self._choice.component.values
            if value in accepted
        ]

        if not chosen:
            await interaction.response.defer()
            return

        await self._on_submit(interaction, self._setting, chosen[0])
