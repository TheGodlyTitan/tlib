from __future__ import annotations
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence
    from lib.types import PlayerID
    from .types import DrawEntry


__all__ = (
    "DrawBuffer",
    "draw_buffer",
)


class DrawBuffer:
    """
    Holds draw log entries until a flush writes them in one batch.

    One buffer per process, reached through `draw_buffer()`. A draw
    appends its `draw_history` row here instead of inserting it, and
    `DrawFlushJob` drains it.

    Any read of the draw log must take `entries` as its newer half, or a
    buffered draw goes uncounted by recency, the lifetime count and the
    first-of-day check. Unbounded and unsynchronised: every caller runs
    on the event loop and no method here awaits.
    """

    def __init__(self) -> None:
        self._entries: list[DrawEntry] = []

    # ── Buffering ─────────────────────────────────────────────────────────────

    def add(self, *entries: DrawEntry) -> None:
        """Buffer entries, in the order given."""
        self._entries.extend(entries)

    def discard(self, entries: Sequence[DrawEntry]) -> None:
        """
        Drop entries whose draw was rolled back.

        Matched by identity, not equality: two draws of the same print in
        the same second are equal as values. Entries already flushed are
        not found and are ignored.
        """
        dropped = {id(entry) for entry in entries}
        self._entries = [
            entry for entry in self._entries if id(entry) not in dropped
        ]

    def drain(self) -> list[DrawEntry]:
        """
        Take every entry and remove it from the buffer.

        Returns
        -------
        `list[DrawEntry]`
            The entries, oldest first, or an empty list.
        """
        entries, self._entries = self._entries, []
        return entries

    def restore(self, entries: Sequence[DrawEntry]) -> None:
        """Put drained entries back, ahead of anything buffered since."""
        self._entries[:0] = entries

    # ── Reads ─────────────────────────────────────────────────────────────────

    def entries(self, *, player_id: PlayerID | None = None) -> list[DrawEntry]:
        """
        Return buffered entries, oldest first.

        Parameters
        ----------
        player_id : `PlayerID` | `None`
            Scope to one player. `None` spans every player.

        Returns
        -------
        `list[DrawEntry]`
            A copy, oldest first, or an empty list.
        """
        # ponytail: a scan per read. The backlog is the draw rate times
        # the flush interval, and `/draw` is cooldown limited, so it is
        # tens of entries. Index by player if that ever stops holding.
        if player_id is None:
            return list(self._entries)

        return [
            entry for entry in self._entries if entry.player_id == player_id
        ]

    # ── State ─────────────────────────────────────────────────────────────────

    @property
    def pending(self) -> int:
        """How many entries are waiting to be written."""
        return len(self._entries)

    @property
    def is_empty(self) -> bool:
        """Whether there is nothing to write."""
        return not self._entries

    def clear(self) -> None:
        """
        Forget every entry, as a restart would.

        Every entry dropped is a `draw_history` row that will never
        exist. Nothing in the running bot calls this.
        """
        self._entries.clear()


# ── Shared State ──────────────────────────────────────────────────────────────

_BUFFER = DrawBuffer()


def draw_buffer() -> DrawBuffer:
    """
    Return the draw buffer this process shares.

    Every `DrawService` appends to this one unless handed another.
    """
    return _BUFFER
