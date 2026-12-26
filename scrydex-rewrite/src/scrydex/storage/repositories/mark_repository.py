from __future__ import annotations
from typing import TYPE_CHECKING

from scrydex.account import Feature

from .repository import Repository

if TYPE_CHECKING:
    from collections.abc import Sequence


__all__ = (
    "MarkRepository",
)


class MarkRepository(Repository):
    """When each expansion's data was last said to have changed.

    Marks are numbered in the order they were made. They are kept in the
    file, since one process can take the events and another buy the cards.

    A game is given by its `table_prefix`.
    """

    async def last(self) -> int:
        """Return the number of the newest mark, or 0."""
        return await self.scalar(
            "SELECT coalesce(max(mark), 0) FROM scrydex_marks",
        )

    async def add(
        self, prefix: str, expansion_ids: Sequence[str], feature: Feature,
    ) -> None:
        """Mark expansions, in place of their earlier mark."""
        for expansion_id in expansion_ids:
            await self.execute(
                "INSERT OR REPLACE INTO scrydex_marks "
                "(prefix, expansion_id, feature) VALUES (?, ?, ?)",
                (prefix, expansion_id, feature.value),
            )

    async def since(
        self, prefix: str, mark: int,
    ) -> list[tuple[str, Feature]]:
        """Return what was marked after `mark`, as expansion and feature."""
        rows = await self.fetchall(
            "SELECT expansion_id, feature FROM scrydex_marks "
            "WHERE mark > ? AND prefix = ?",
            (mark, prefix),
        )
        return [
            (row["expansion_id"], Feature(row["feature"])) for row in rows
        ]
