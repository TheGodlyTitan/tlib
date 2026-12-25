from __future__ import annotations
from typing import TYPE_CHECKING

from pydantic import (
    model_validator,
    ValidationError,
    BaseModel,
    Field,
)

from errors import ConfigError
from utils.logging import LoggingConfig

from bot import BotConfig
from database import DatabaseConfig
from pools import PoolsConfig
from api.config import APIConfig

from bot.cogs.accounts import AccountsCogConfig
from bot.cogs.catalog import CatalogCogConfig
from bot.cogs.wishlist import WishlistCogConfig, MAX_SELECT_OPTIONS
from bot.cogs.binder import BinderCogConfig
from bot.cogs.settings import SettingsCogConfig
from bot.cogs.payments import PaymentsCogConfig
from bot.cogs.draw import DrawCogConfig
from bot.cogs.grading import GradingCogConfig
from bot.cogs.dailies import DailiesCogConfig
from bot.cogs.admin import AdminCogConfig
from bot.cogs.leveling import LevelingCogConfig
from bot.cogs.profile import ProfileCogConfig
from bot.cogs.achievements import AchievementsCogConfig

from bot.ui.config import UIConfig

from .loaders import (
    compose_yaml,
    compose_json,
)

if TYPE_CHECKING:
    from typing import Any, Mapping
    from pathlib import Path


class DiscordConfig(BaseModel):
    """
    How this client offers each feature, and whether it offers it at
    all.

    A master switch over a Discord command is a decision about this
    client rather than a rule a second client would honour, so a
    feature whose every rule is the service layer's carries its
    section here and nowhere else. For most of them that section is
    the switch and nothing else. The few that carry more each keep a
    choice no other client would make — a card held face down, a
    channel told about a rare pull, the width of an XP bar, which
    buttons a profile offers.

    Why a section is read rather than copied
    ----------------------------------------
    The admin panel assigns `enabled` on the loaded config, so a cog
    answers from the section object itself: either handed to it by its
    `setup(bot)` or read off `BotClient.app_config.discord.<name>` at
    the point of use. Both reach the same object. What a cog must not
    do is copy a field out of one at construction and answer from the
    copy.

    Every section is optional
    -------------------------
    A section left out of `config/icollect.yml` is None, and
    `ExtensionLoader` skips the matching extension rather than handing
    its `setup(bot)` a None to unpack. One missing entry therefore
    costs that one feature, not the whole startup. The alternative, a
    required field per extension, meant a feature nobody wanted still
    needed a YAML file on disk.

    Absence is not the admin switch. A section that is present with
    `enabled: false` loads and refuses; a section that is absent never
    loads at all, so there is nothing for the panel to toggle.

    Attributes
    ----------
    accounts : `AccountsCogConfig` | `None`
        Whether the account commands are offered, and which of them,
        or None if unconfigured.
    draw : `DrawCogConfig` | `None`
        How a draw is shown, and whether it is offered at all, or
        None if unconfigured.
    admin : `AdminCogConfig` | `None`
        Who may open the admin panel and how it is shown, or None
        if unconfigured.
    leveling : `LevelingCogConfig` | `None`
        Whether the leveling page is offered, and how it is shown, or
        None if unconfigured.
    profile : `ProfileCogConfig` | `None`
        What a profile shows and what it links to, and whether it is
        offered at all, or None if unconfigured.
    achievements : `AchievementsCogConfig` | `None`
        Whether achievements are offered at all, or None if
        unconfigured. The switch is its whole section: every
        achievement the game defines is `APIConfig.achievements`.
    catalog : `CatalogCogConfig` | `None`
        Whether the catalog is offered at all, or None if
        unconfigured.
    binder : `BinderCogConfig` | `None`
        Whether the binder is offered at all, or None if
        unconfigured.
    grading : `GradingCogConfig` | `None`
        Whether `/grading` is offered at all, or None if unconfigured.
        The switch is its whole section: what a submission costs, how
        long it takes and what it rolls are all `APIConfig.grading`.
    dailies : `DailiesCogConfig` | `None`
        Whether `/daily` is offered at all, or None if unconfigured.
        The switch is its whole section: what a claim pays and when
        the day turns over are both `APIConfig.dailies`.
    wishlist : `WishlistCogConfig` | `None`
        Whether the wishlist is offered at all, or None if
        unconfigured.
    settings : `SettingsCogConfig` | `None`
        Whether the settings menu is offered at all, or None if
        unconfigured.
    payments : `PaymentsCogConfig` | `None`
        Whether `/pay` is offered at all, or None if unconfigured.
    """

    accounts:     AccountsCogConfig     | None = None
    draw:         DrawCogConfig         | None = None
    admin:        AdminCogConfig        | None = None
    leveling:     LevelingCogConfig     | None = None
    profile:      ProfileCogConfig      | None = None
    achievements: AchievementsCogConfig | None = None
    catalog:      CatalogCogConfig      | None = None
    binder:       BinderCogConfig       | None = None
    grading:      GradingCogConfig      | None = None
    dailies:      DailiesCogConfig      | None = None
    wishlist:     WishlistCogConfig     | None = None
    settings:     SettingsCogConfig     | None = None
    payments:     PaymentsCogConfig     | None = None
    ui:           UIConfig              | None = None


class ICollectConfig(BaseModel):
    """
    Master configuration for the full iCollect program.

    Composed once at startup and treated as immutable thereafter —
    nothing should mutate a loaded config or hold a stale reference
    expecting it to reflect a later reload. The one exception is the
    extension switch, which the admin panel assigns in place.

    Three ways in, and only one of them validates
    ---------------------------------------------
    `from_dict` is the primitive: it validates a composed mapping and
    performs no IO, so a config can be built from a literal with no
    file on disk. `from_yaml` and `from_json` each read an index of
    section name to file path, resolve those paths relative to the
    index's own directory, and hand the result to `from_dict`. The
    reading lives in `loaders.py`, so the file format on disk is not
    this class's business and every domain model stays file-agnostic.

    Attributes
    ----------
    logging : `LoggingConfig`
        Handler setup and per-module log level overrides.
    database : `DatabaseConfig`
        Database connection, engine, and data sync settings.
    pools : `PoolsConfig`
        Draw pool definitions.
    bot : `BotConfig`
        Discord client settings.
    api : `APIConfig`
        Per-feature rules the service layer reads, authored under
        `config/api/` and defined in the packages that read them.
        Required, because its `content` section is.
    discord : `DiscordConfig`
        Per-feature presentation for this client, read by each cog as
        `BotClient.app_config.discord.<name>`.
    """

    logging:  LoggingConfig
    database: DatabaseConfig
    pools:    PoolsConfig
    bot:      BotConfig

    api:     APIConfig
    discord: DiscordConfig = Field(default_factory=DiscordConfig)

    # ── Construction ──────────────────────────────────────────────────────────

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> ICollectConfig:
        """
        Validate an already-composed mapping of section to settings.

        The primitive the other two end in, and the only one that
        validates. Performs no IO, so a caller holding its data from
        anywhere — a test literal, an environment, another process —
        needs no file on disk to build a config.

        Parameters
        ----------
        data : `Mapping[str, Any]`
            One entry per section, keyed by field name. `bot.token` and
            `database.url` are expected to be filled already; nothing
            here reads the environment.

        Returns
        -------
        `ICollectConfig`
            The validated config.

        Raises
        ------
        `ConfigError`
            If the mapping fails validation, including the
            cross-section pool id check.
        """
        try:
            return cls.model_validate(data)
        except ValidationError as e:
            raise ConfigError(f"Invalid config: {e}") from e

    @classmethod
    def from_yaml(cls, path: Path) -> ICollectConfig:
        """
        Compose the config from a YAML index and validate it.

        Parameters
        ----------
        path : `Path`
            The index file mapping each section to its own config
            file. Every path it names resolves relative to this file's
            parent directory, so the set can move as a directory.

        Returns
        -------
        `ICollectConfig`
            The validated config.

        Raises
        ------
        `ConfigError`
            If the index or any file it names is missing or malformed,
            or if the composed whole fails validation.
        `MissingEnvironmentVariable`
            If ICOLLECT_DISCORD_TOKEN or ICOLLECT_DATABASE_URL is unset.
        """
        return cls.from_dict(compose_yaml(path))

    @classmethod
    def from_json(cls, path: Path) -> ICollectConfig:
        """
        Compose the config from a JSON index and validate it.

        Costs one line, because the index names sections and file paths
        and nothing about that shape is YAML's. `config/` on disk stays
        YAML; what an operator writes there stopped being this class's
        business.

        Parameters
        ----------
        path : `Path`
            The index file mapping each section to its own config file,
            resolved the same way as `from_yaml`'s.

        Returns
        -------
        `ICollectConfig`
            The validated config.

        Raises
        ------
        `ConfigError`
            If the index or any file it names is missing or malformed,
            or if the composed whole fails validation.
        `MissingEnvironmentVariable`
            If ICOLLECT_DISCORD_TOKEN or ICOLLECT_DATABASE_URL is unset.
        """
        return cls.from_dict(compose_json(path))

    # ── Global Validators ─────────────────────────────────────────────────────
    
    @model_validator(mode="after")
    def validate_active_pool_ids(self) -> ICollectConfig:
        """
        Check that pool ids used across the bot reference a real pool
        defined in pools.yml.

        Two sections name a pool: `draw` rolls one and falls back to
        another, and a `dailies` reward that pays cards rolls the one
        it names. A section left unconfigured leaves nothing to check,
        and a config naming no pool at all passes. The pools
        themselves still load: they are built from the catalog
        regardless of who draws from them.

        Parameters
        ----------
        None

        Returns
        -------
        ICollectConfig
            This instance, unchanged, once validated.

        Raises
        ------
        ValueError
            If any referenced pool id isn't defined in pools.yml.
        """
        draw    = self.api.draw
        dailies = self.api.dailies

        used_ids: set[str] = set()

        if draw is not None:
            used_ids |= {
                draw.pool_id,
                draw.pity.pool_id,
            }

        if dailies is not None:
            used_ids |= {
                reward.cards.pool
                for reward in dailies.rewards
                if reward.cards is not None
            }

        if not used_ids:
            return self

        defined_ids = {defn.id for defn in self.pools.definitions}

        missing_ids = used_ids - defined_ids
        if missing_ids:
            raise ValueError(
                f"Pool id(s) {sorted(missing_ids)} referenced but not defined in "
                f"pools.yml. Available pool ids: {sorted(defined_ids)}"
            )

        return self

    @model_validator(mode="after")
    def validate_wishlist_fits_one_select(self) -> ICollectConfig:
        """
        Check that the wishlist cap is a list this client can edit.

        The cap is a game rule and the ceiling is a Discord select's
        option limit: the same number by coincidence rather than by
        construction, which is why it is a cross-section check here
        rather than a bound on the field. An unconfigured wishlist
        leaves nothing to check and passes.

        Returns
        -------
        `ICollectConfig`
            This instance, unchanged, once validated.

        Raises
        ------
        `ValueError`
            If `api.wishlist.max_entries` is above what one select
            holds.
        """
        wishlist = self.api.wishlist
        if wishlist is None:
            return self

        if wishlist.max_entries > MAX_SELECT_OPTIONS:
            raise ValueError(
                f"api.wishlist.max_entries ({wishlist.max_entries}) is above "
                f"the {MAX_SELECT_OPTIONS} options one Discord select holds, "
                f"so the page could not edit the tail of the list. Paginate "
                f"the page before raising it.",
            )

        return self

    @model_validator(mode="after")
    def validate_grading_fits_one_select(self) -> ICollectConfig:
        """
        Check that the grading slot count is a board this client can
        act on.

        The same kind of check as the wishlist's above, and here for
        the same reason: the slot count is a game rule — the
        throughput of graded cards into the game — and the ceiling is
        a Discord select's option limit, because the board acts on
        slot *n* through option *n*. An unconfigured grading section
        leaves nothing to check and passes.

        Returns
        -------
        `ICollectConfig`
            This instance, unchanged, once validated.

        Raises
        ------
        `ValueError`
            If `api.grading.slots` is above what one select holds.
        """
        grading = self.api.grading
        if grading is None:
            return self

        if grading.slots > MAX_SELECT_OPTIONS:
            raise ValueError(
                f"api.grading.slots ({grading.slots}) is above the "
                f"{MAX_SELECT_OPTIONS} options one Discord select holds, so "
                f"the board could offer no action on the slots past it. "
                f"Paginate the board before raising it.",
            )

        return self
