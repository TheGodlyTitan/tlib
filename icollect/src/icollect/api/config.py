from __future__ import annotations

from pydantic import BaseModel

from .content import ContentConfig
from .accounts import AccountsAPIConfig
from .achievements import AchievementsAPIConfig
from .dailies import DailiesAPIConfig
from .economy  import EconomyConfig
from .draw     import DrawAPIConfig
from .grading  import GradingAPIConfig
from .leveling import LevelingAPIConfig
from .payments import PaymentsAPIConfig
from .settings import SettingsAPIConfig
from .wishlist import WishlistAPIConfig


__all__ = (
    "APIConfig",
)


class APIConfig(BaseModel):
    """
    The rules the API reads, one section per feature.

    A field lives where its value is decided, not where it is read. A
    game rule belongs here even when a cog also reads it — how long a
    deleted account is kept is the same number for every client — and
    a presentation decision stays on `DiscordConfig`.

    Defined under `api/` rather than in `icollect/config/`
    -----------------------------------------------------
    `config/` already imports this module for its own section, so
    `api/` must not import `config/` back. Keeping
    the model here is what lets `iCollectAPI` take its own config
    without reaching up a stratum for it.

    No switches
    -----------
    The `enabled` flags stay on `DiscordConfig`. The API has no
    toggle: every provider is always on, and a switch decides whether
    *this* client offers the feature, which is the admin panel's
    business rather than the service layer's.

    Every section is optional, except `content`
    -------------------------------------------
    The same as `DiscordConfig`'s. A section left out of
    `config/icollect.yml` is None, and the state it would configure
    stays on its empty default rather than failing startup: a game
    with no accounts section has no status to cache.

    `content` is the one exception, because the pipeline it configures
    has no empty default to fall back on. `SyncConfig.source` names
    the YAML tree and there is nothing sensible to guess, so a
    deployment missing `config/api/content.yml` raises `ConfigError`
    before the gateway connects.

    Attributes
    ----------
    content : `ContentConfig`
        What the YAML sync reads and how the catalog is built from the
        rows it writes. Required.
    accounts : `AccountsAPIConfig` | `None`
        What a registration grants, what a deletion does, the status
        cache and the retention policy, or None if unconfigured.
    achievements : `AchievementsAPIConfig` | `None`
        Every achievement the game defines, or None if unconfigured.
        The definitions live here rather than in the cog because they
        are rules a second client would have to agree about.
    dailies : `DailiesAPIConfig` | `None`
        What a daily claim pays, and what the streak and milestone
        ladders add to it, or None if unconfigured. The figures live
        here because a claim is paid by the service layer, and a
        second client would pay the same amounts.
    economy : `EconomyConfig` | `None`
        How often the buffered currency movements are written out, or
        None if unconfigured.
    draw : `DrawAPIConfig` | `None`
        What a draw rolls against and what it pays, or None if
        unconfigured.
    grading : `GradingAPIConfig` | `None`
        What a grading submission costs, how long it takes, how many a
        player may have out, and how likely each grade is, or None if
        unconfigured.
    leveling : `LevelingAPIConfig` | `None`
        The unlock curve, or None if unconfigured.
    payments : `PaymentsAPIConfig` | `None`
        The transfer rules and the spam windows, or None if
        unconfigured.
    settings : `SettingsAPIConfig` | `None`
        Which preferences a player may change, or None if
        unconfigured.
    wishlist : `WishlistAPIConfig` | `None`
        How many prints a player may want at once, or None if
        unconfigured.
    """

    content:      ContentConfig

    accounts:     AccountsAPIConfig      | None = None
    achievements: AchievementsAPIConfig  | None = None
    dailies:      DailiesAPIConfig       | None = None
    economy:      EconomyConfig          | None = None
    draw:         DrawAPIConfig          | None = None
    grading:      GradingAPIConfig       | None = None
    leveling:     LevelingAPIConfig      | None = None
    payments:     PaymentsAPIConfig      | None = None
    settings:     SettingsAPIConfig      | None = None
    wishlist:     WishlistAPIConfig      | None = None
