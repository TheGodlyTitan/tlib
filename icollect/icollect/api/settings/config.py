from __future__ import annotations

from pydantic import (
    field_validator,
    BaseModel,
    Field,
)
from utils.pydantic import validate_unique

from lib.enums import (
    SettingGroup,
    Setting,
)


__all__ = (
    "SettingsAPIConfig",
)


class SettingsAPIConfig(BaseModel):
    """
    Which preferences a player may change.

    One ordered list, which is the whole of what the API enforces: a
    change to a setting absent from it is refused. The menu's pages
    are derived from each setting's own `SettingSpec.group`, so a
    setting cannot be listed under a page that is not its own, and a
    page with nothing listed for it is hidden.

    Attributes
    ----------
    visible_order : `tuple[Setting, ...]`
        Every setting a player may change, in display order. Read from
        the file's `visible` key. A setting may not appear twice.
    """

    # ── Attributes ────────────────────────────────────────────────────────────

    visible_order: tuple[Setting, ...] = Field(alias="visible")

    # ── Pages ─────────────────────────────────────────────────────────────────

    def page(self, group: SettingGroup, /) -> tuple[Setting, ...]:
        """
        Return the settings one page shows, in display order.

        Returns
        -------
        `tuple[Setting, ...]`
            That page's settings, or empty when nothing is listed for
            it.
        """
        return tuple(
            setting for setting in self.visible_order
            if setting.group is group
        )

    @property
    def shown(self) -> tuple[SettingGroup, ...]:
        """
        Every page with something on it, in menu order.

        Ordered by `SettingGroup`'s declaration rather than by the
        list, so the menu is stable however the YAML is written.
        """
        return tuple(
            group for group in SettingGroup
            if self.page(group)
        )

    @property
    def visible(self) -> frozenset[Setting]:
        """Every setting a player may change, across every page."""
        return frozenset(self.visible_order)

    # ── Validation ────────────────────────────────────────────────────────────

    @field_validator("visible_order")
    @classmethod
    def validate_visible(
        cls,
        value: tuple[Setting, ...],
    ) -> tuple[Setting, ...]:
        """
        Require each setting to be listed at most once.

        Raises
        ------
        `ValueError`
            If a setting is listed twice.
        """
        validate_unique(value, label="setting")
        return value
