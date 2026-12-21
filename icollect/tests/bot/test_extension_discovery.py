"""
What `ExtensionLoader` agrees to load, and what it leaves on the shelf.

Every section on `DiscordConfig` is optional, so an extension with no
section is skipped here rather than in its own `setup(bot)`. These pin
the three answers that rule has to keep straight: a configured section
loads, a declared section left as None does not, and an extension with
no field at all still does.
"""
from __future__ import annotations
from typing import TYPE_CHECKING

from bot.config.extensions import ExtensionLoaderConfig
from bot.extensions import ExtensionLoader
from config import DiscordConfig

if TYPE_CHECKING:
    from config import ICollectConfig


PACKAGE = "bot.cogs"

# Stands in for a parsed config section. Only its presence is read.
SECTION = object()


# ── Doubles ───────────────────────────────────────────────────────────────────
#
# A bot is a Discord gateway client, so there is nothing real to build. The
# loader reads `app_config` off it and calls `load_extension`, which is the
# whole surface these need to carry.

class FakeAppConfig:
    """Stands in for `ICollectConfig`, carrying only its namespace."""

    def __init__(self, discord: DiscordConfig) -> None:
        self.discord = discord


class FakeBot:
    """Records what it was asked to load."""

    def __init__(self, app_config: ICollectConfig | None) -> None:
        self.app_config = app_config
        self.loaded: list[str] = []

    async def load_extension(self, path: str) -> None:
        self.loaded.append(path)


# ── Helpers ───────────────────────────────────────────────────────────────────

def discovered(bot: FakeBot) -> set[str]:
    """Extension names the loader would load, given this bot's config."""
    config = ExtensionLoaderConfig.model_validate({"packages": [PACKAGE]})
    modules = ExtensionLoader(bot, config)._discover(PACKAGE, set())
    return {module.rsplit(".", 1)[-1] for module in modules}


def bot_with(*present: str) -> FakeBot:
    """
    A bot whose named sections are present and whose rest are absent.

    Built with `model_construct` rather than `model_validate`: the
    loader tests presence and nothing else, and a real section would
    mean restating every required field of ten extension configs to
    make an assertion about whether the attribute is None.
    """
    discord = DiscordConfig.model_construct(
        **{
            name: SECTION
            for name in present
            if name in DiscordConfig.model_fields
        },
    )
    return FakeBot(  # type: ignore[arg-type]
        FakeAppConfig(discord),
    )


# ── Configured Sections ───────────────────────────────────────────────────────

def test_an_extension_with_a_config_section_is_discovered() -> None:
    bot = bot_with("draw", "leveling")

    assert "draw" in discovered(bot)


def test_an_extension_whose_section_is_absent_is_skipped() -> None:
    bot = bot_with("draw")

    found = discovered(bot)

    assert "draw" in found
    assert "wishlist" not in found


def test_every_declared_extension_is_skipped_when_none_is_configured() -> None:
    bot = bot_with()

    assert discovered(bot).isdisjoint(DiscordConfig.model_fields)


# ── Undeclared Extensions ─────────────────────────────────────────────────────

def test_an_extension_with_no_declared_section_is_not_skipped() -> None:
    """
    An extension may read its section from somewhere else entirely.

    `economy` was the shipped case until its flush became a
    maintenance job, and nothing ships in that position today — so the
    rule is read off the loader rather than off whichever extension
    happens to be in it. A skip rule keyed on "has no section" rather
    than on "declares a field that is None" would take such an
    extension down on every startup.
    """
    config = ExtensionLoaderConfig.model_validate({"packages": [PACKAGE]})
    loader = ExtensionLoader(bot_with(), config)

    assert "freestanding" not in DiscordConfig.model_fields
    assert loader._is_unconfigured("freestanding") is False


def test_discovery_loads_everything_when_no_config_is_present_at_all() -> None:
    """
    A bot built without an `app_config` loads every extension.

    `BotClient.app_config` is optional, and a loader that read a skip
    rule off None would discover nothing at all rather than discovering
    everything, which is the failure that is hardest to read from a log.
    """
    bot = FakeBot(None)

    assert "draw" in discovered(bot)
