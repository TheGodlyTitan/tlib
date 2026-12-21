"""
Catalog Embeds
~~~~~~~~~~~~~~
The catalog browser's one embed that is not a page: the miss.

Everything the browser renders when a lookup succeeds is built by
`cogs/catalog/pages/`, which composes per-entity rather than declaring
an embed class per view.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from discord import (
    Embed,
    Color,
    utils,
)

if TYPE_CHECKING:
    from bot.icons import IconRegistry


__all__ = (
    "CatalogNotFoundEmbed",
)

class CatalogNotFoundEmbed(Embed):
    """
    Shown when a catalog lookup finds nothing.

    Distinguishes the two ways a lookup can miss. An ID that exists in the
    database but not in the catalog means the catalog was built before that
    content was synced. The user did nothing wrong and retrying will not
    help, so the embed says a rebuild is pending instead of implying a
    typo.

    Parameters
    ----------
    icons : `IconRegistry`
        Resolves the alert icon.
    entity_type : `str`
        What was looked for — "Card", "Expansion", "Series", "Category".
    entity_id : `str`
        The ID that missed.
    in_database : `bool`
        Whether the entity exists in the database but not in the catalog.
    """

    def __init__(
        self,
        icons:       IconRegistry,
        entity_type: str,
        entity_id:   str,
        *,
        in_database: bool = False,
    ) -> None:
        self._icons       = icons
        self._entity_type = entity_type
        self._entity_id   = entity_id
        self._in_database = in_database

        super().__init__(
            description = self._build_description(),
            color       = Color.orange(),
            timestamp   = utils.utcnow(),
        )

    def _build_description(self) -> str:
        icon   = self._icons.get_ui("triangle_alert")  # "alert" was never a defined icon
        entity = self._entity_type.lower()

        lines = [f"**```{self._entity_type} Not Found```**"]

        if self._in_database:
            lines += [
                f"> - {icon} `{self._entity_id}` is not in the current catalog.",
                f"> - -# It exists in the database, so the catalog has not been",
                f"> - -# rebuilt since this {entity} was synced. Try again after",
                f"> - -# the next restart.",
            ]
        else:
            lines.append(
                f"> - {icon} No {entity} found matching `{self._entity_id}`."
            )

        return "\n".join(lines)
