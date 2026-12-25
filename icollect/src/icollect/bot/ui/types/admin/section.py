from __future__ import annotations

from enum import StrEnum, auto


__all__ = (
    "AdminSection",
)


class AdminSection(StrEnum):
    """
    The panels `/admin` can show.

    One enum rather than a list of buttons: the menu select, the page
    router and the "where am I" heading all read the same three display
    properties off the member, so adding a panel means adding a member
    and a page, not touching three files that must agree.

    Members
    -------
    BOT : `AdminSection`
        Process health: uptime, latency, shards, catalog and pool state.
    GAME : `AdminSection`
        The hub the six `AnalyticsScope` panels hang off.
    EXTENSIONS : `AdminSection`
        Per-extension enable/disable switches.
    PLAYER : `AdminSection`
        Look one player up and act on them.
    OPERATIONS : `AdminSection`
        Content resync, catalog and pool rebuilds, pool reports.
    SIMULATOR : `AdminSection`
        Roll the real pools without writing anything.
    """

    BOT        = auto()
    GAME       = auto()
    EXTENSIONS = auto()
    PLAYER     = auto()
    OPERATIONS = auto()
    SIMULATOR  = auto()

    # ── Display ───────────────────────────────────────────────────────────────

    @property
    def label(self) -> str:
        """Short display name, for the select option and page heading."""
        return {
            AdminSection.BOT:        "Bot Analytics",
            AdminSection.GAME:       "Game Analytics",
            AdminSection.EXTENSIONS: "Extension Controls",
            AdminSection.PLAYER:     "Player Inspector",
            AdminSection.OPERATIONS: "Operations",
            AdminSection.SIMULATOR:  "Draw Simulator",
        }[self]

    @property
    def summary(self) -> str:
        """One-line description, for the select option subtitle."""
        return {
            AdminSection.BOT:        "Uptime, latency, catalog and pool health",
            AdminSection.GAME:       "Six scopes over the game's own figures",
            AdminSection.EXTENSIONS: "Turn extensions on and off",
            AdminSection.PLAYER:     "Inspect and moderate one player",
            AdminSection.OPERATIONS: "Resync content, rebuild catalog, pools",
            AdminSection.SIMULATOR:  "Roll the real pools, write nothing",
        }[self]

    @property
    def icon(self) -> str:
        """UI icon key for this section."""
        return {
            AdminSection.BOT:        "chart_column",
            AdminSection.GAME:       "trophy",
            AdminSection.EXTENSIONS: "boxes",
            AdminSection.PLAYER:     "user_search",
            AdminSection.OPERATIONS: "settings",
            AdminSection.SIMULATOR:  "rotate_ccw",
        }[self]
