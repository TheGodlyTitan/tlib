from __future__ import annotations

from enum import StrEnum, auto


__all__ = (
    "AnalyticsScope",
)


class AnalyticsScope(StrEnum):
    """
    The slices the Game Analytics hub can open.

    Each member is one panel over one subject, loaded on its own. The
    previous single panel ran every aggregate for every render, so reading
    the circulation paid for the draw tallies; a scope per subject is what
    lets a page query only what it shows.

    Members
    -------
    COMMANDS : `AnalyticsScope`
        Application command usage on this process.
    DATABASE : `AnalyticsScope`
        File size, page layout and per-table row counts.
    ACCOUNTS : `AnalyticsScope`
        Active, deleted and banned player counts.
    ECONOMY : `AnalyticsScope`
        Total held per currency.
    CONTENT : `AnalyticsScope`
        Catalog totals, prints per series, and copies issued.
    DRAWS : `AnalyticsScope`
        Draw totals, pity share, and the most-drawn prints, expansions
        and series.
    """

    COMMANDS = auto()
    DATABASE = auto()
    ACCOUNTS = auto()
    ECONOMY  = auto()
    CONTENT  = auto()
    DRAWS    = auto()

    # ── Display ───────────────────────────────────────────────────────────────

    @property
    def label(self) -> str:
        """Short display name, for the select option and page heading."""
        return {
            AnalyticsScope.COMMANDS: "Command Analytics",
            AnalyticsScope.DATABASE: "Database Analytics",
            AnalyticsScope.ACCOUNTS: "Account Analytics",
            AnalyticsScope.ECONOMY:  "Economy Analytics",
            AnalyticsScope.CONTENT:  "Content Analytics",
            AnalyticsScope.DRAWS:    "Draw Analytics",
        }[self]

    @property
    def summary(self) -> str:
        """One-line description, for the select option subtitle."""
        return {
            AnalyticsScope.COMMANDS: "Which commands get used, and how often",
            AnalyticsScope.DATABASE: "Size, page layout and row counts",
            AnalyticsScope.ACCOUNTS: "Active, deleted and banned players",
            AnalyticsScope.ECONOMY:  "Total held per currency",
            AnalyticsScope.CONTENT:  "Catalog totals and copies issued",
            AnalyticsScope.DRAWS:    "Draws, pity share and what gets pulled",
        }[self]

    @property
    def icon(self) -> str:
        """UI icon key for this scope."""
        return {
            AnalyticsScope.COMMANDS: "summary",
            AnalyticsScope.DATABASE: "database",
            AnalyticsScope.ACCOUNTS: "circle_user_round",
            AnalyticsScope.ECONOMY:  "landmark",
            AnalyticsScope.CONTENT:  "book_image",
            AnalyticsScope.DRAWS:    "hand_coins",
        }[self]
