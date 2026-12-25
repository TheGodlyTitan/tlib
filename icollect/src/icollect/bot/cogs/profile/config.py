from __future__ import annotations

from pydantic import (
    BaseModel,
    Field,
)

from lib.enums import Currency


class ProfileCogConfig(BaseModel):
    """
    Profile configuration for this client: the master switch, which
    balances a profile shows, and what it links to.

    All three are decisions about how this client draws a profile. The
    service layer answers what a player's standing *is* —
    `ProfileService.load` returns every balance a player holds — and
    which two of those are worth a reader's attention, and which
    features a profile offers a button to, are presentation rather
    than a rule a second client would honour. There is no
    `APIConfig.profile`.

    `currencies` is ordered, and the embed renders it in the order
    given. Nine currencies exist and seven of them are ticket types
    bought from the bot rather than held against other players, so a
    profile that rendered every balance a player owns would bury the
    two figures that say something about their standing.

    Attributes
    ----------
    enabled : `bool`
        Master switch for the extension. When False every entry point
        refuses, the context menu included.
    currencies : `list[Currency]`
        The balances a profile shows, in display order. At least one.
    sections : `list[str]`
        Extension names whose controls appear on a profile, in option
        order. Each is resolved by cog name at render time, so a name
        with nothing loaded behind it is skipped rather than an error:
        a feature can be listed before it is built. Empty renders a
        profile with no navigation at all.
    """

    # ── Attributes ────────────────────────────────────────────────────────────

    enabled:    bool
    currencies: list[Currency] = Field(min_length=1)
    sections:   list[str]
