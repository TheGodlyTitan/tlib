from __future__ import annotations
from typing import TYPE_CHECKING

from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from discord import ui, SelectOption

from .generics import BaseModal
from bot.errors import TimezoneRefused

if TYPE_CHECKING:
    from typing import Callable, Awaitable
    from discord import Interaction
    from bot.ui.config import UIConfig
    from lib.enums import Setting, SettingChoice

    type TimezoneCallback = Callable[
        [Interaction, Setting, SettingChoice],
        Awaitable[None]
    ]

__all__ = (
    "TimezoneModal",
)


class TimezoneModal(BaseModal):
    """
    Collects a timezone value for the ACCOUNT_TIMEZONE setting.

    Renders a select menu of 25 suggested timezones from UIConfig,
    with the current zone marked as default, plus a text input for
    any IANA key the select does not offer.

    Attributes
    ----------
    ui_config : `UIConfig`
        The UI configuration holding the timezone suggestions.
    setting : `Setting`
        The setting being changed (always ACCOUNT_TIMEZONE).
    _on_submit : `Callable`
        The callback to invoke with the chosen value.
    """

    def __init__(
        self,
        ui_config: UIConfig,
        current: ZoneInfo,
        on_submit: TimezoneCallback,
    ) -> None:
        super().__init__(title="Account Timezone")

        self._ui_config = ui_config
        self._on_submit = on_submit

        self._select_input = ui.Label(
            text="Select a timezone",
            description="Choose one of the suggested timezones.",
            component=ui.Select(
                placeholder="Select a timezone...",
                min_values=0,
                max_values=1,
                options=self._build_options(current),
                required=False,
            ),
        )
        self.add_item(self._select_input)

        self._text_input = ui.TextInput(
            label="Or type an IANA timezone key",
            placeholder="e.g. Asia/Kolkata",
            max_length=64,
            required=False,
        )
        self.add_item(self._text_input)

    # ── Options ──────────────────────────────────────────────────────

    def _build_options(self, current: ZoneInfo) -> list[SelectOption]:
        """Build timezone options, marking the current zone as default."""
        current_key = current.key

        return [
            SelectOption(
                label=option.label,
                value=option.value,
                default=option.value == current_key,
            )
            for option in self._ui_config.timezones
        ]

    # ── Submission ───────────────────────────────────────────────────

    async def on_submit(self, interaction: Interaction) -> None:
        """Resolve and submit the selected or manually entered timezone."""

        select_values = self._select_input.component.values
        text_value = self._text_input.value.strip()

        # Neither input provided.
        if not select_values and not text_value:
            await interaction.response.defer()
            return

        # Both inputs provided.
        if select_values and text_value:
            raise TimezoneRefused(
                "Please choose either the select menu or type a timezone, not both."
            )

        # Resolve the selected timezone.
        if select_values:
            timezone_key = select_values[0]
        else:
            timezone_key = text_value

        try:
            zone = ZoneInfo(timezone_key)
        except (ZoneInfoNotFoundError, ValueError):
            raise TimezoneRefused(
                f"`{timezone_key}` is not a valid IANA timezone key."
            )

        from lib.enums import Setting

        await self._on_submit(
            interaction,
            Setting.ACCOUNT_TIMEZONE,
            zone,
        )

