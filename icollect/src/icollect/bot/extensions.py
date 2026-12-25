from __future__ import annotations
from typing import TYPE_CHECKING
from pathlib import Path
import importlib
import inspect
import logging
import pkgutil

from errors import ConfigError

if TYPE_CHECKING:
    from types import ModuleType
    from .client import BotClient
    from .config import ExtensionLoaderConfig


LOG = logging.getLogger(__name__)


class ExtensionLoader:
    """
    Discovers and loads every extension configured for the bot.

    An extension is any immediate subpackage of a configured package
    that exposes a valid `async def setup(bot)` function. Handles
    exclusion and load-order configuration.

    Unconfigured extensions are skipped
    -----------------------------------
    `DiscordConfig` declares every extension's section optional, so a
    section left out of `config/icollect.yml` is None. Such an
    extension is skipped here rather than in its own
    `setup(bot)`: every load in the project arrives through this class,
    so one check covers all of them and a new extension cannot forget
    to write it. The admin panel's reload refuses a path that is not
    already loaded, so nothing can bring a skipped extension up
    afterwards with a None section.

    An extension `DiscordConfig` declares no section for is loaded.
    Nothing shipped is in that position today — `economy` was, until
    its flush became a maintenance job and the extension went with it
    — but the rule stands: the absence of a field is not the absence
    of config.
    """

    def __init__(
        self, 
        bot:    BotClient,
        config: ExtensionLoaderConfig
    ) -> None:
        self._bot    = bot
        self._config = config

    async def load_all(self) -> None:
        """
        Discover and load every extension across all configured
        packages, honoring excluded names and load_first ordering.

        Parameters
        ----------
        None

        Returns
        -------
        None
        """
        modules: list[str] = []
        for package in self._config.packages:
            modules.extend(self._discover(package, self._config.excluded))

        load_order = self._order(modules, self._config.load_first)

        LOG.debug("Discovered %d extension(s) to load...", len(load_order))
        for module_path in load_order:
            try:
                await self._bot.load_extension(module_path)
                LOG.debug("Loaded extension: %s", module_path)
            except Exception:
                LOG.exception("Failed to load extension: %s", module_path)

    def _is_valid(
        self, 
        module: ModuleType, 
        name: str, 
        package: str
    ) -> bool:
        """
        Check whether a module is a valid extension — has a setup
        attribute, and that attribute is an async function.

        Logs a warning and returns False for anything that looks like
        it was meant to be an extension but isn't quite right, rather
        than silently skipping it.

        Parameters
        ----------
        module : ModuleType
            The already-imported candidate module.
        name : str
            The extension's subpackage name, for logging.
        package : str
            The parent package it was found under, for logging.

        Returns
        -------
        bool
            True if the module exposes a valid async setup(bot).
        """
        setup = getattr(module, "setup", None)

        if setup is None:
            LOG.warning(
                "Package %r under %r has no setup(bot) — skipping.",
                name, package,
            )
            return False

        if not inspect.iscoroutinefunction(setup):
            LOG.warning(
                "Package %r under %r has a setup attribute, but it "
                "isn't an async function — skipping.",
                name, package,
            )
            return False

        return True

    def _is_unconfigured(self, name: str, /) -> bool:
        """
        Whether `DiscordConfig` declares this extension but has no
        section for it.

        False for an extension it does not declare at all: an
        extension may read a section from somewhere else entirely, so
        the absence of a field is not the absence of config. False too
        for a bot carrying no `app_config`, which loads everything.

        Parameters
        ----------
        name : `str`
            The extension's subpackage name.

        Returns
        -------
        `bool`
            True if its declared section resolved to None, which is
            what the caller skips on.
        """
        app_config = self._bot.app_config
        if app_config is None:
            return False

        discord = app_config.discord
        return (
            name in type(discord).model_fields
            and getattr(discord, name) is None
        )

    def _discover(
        self,
        package: str,
        excluded: set[str]
    ) -> list[str]:
        """
        Discover every loadable extension under a single package.

        Skips the excluded names, then anything `_is_unconfigured`
        reports on. Exclusion is logged at INFO because an operator asked
        for it; a missing config section is logged at WARNING because
        nobody necessarily did.

        Parameters
        ----------
        package : str
            The dotted package path to scan (e.g. "extensions").
        excluded : set[str]
            Extension names to skip even if discovered.

        Returns
        -------
        list[str]
            Full module paths ready to pass to `bot.load_extension(...)`.

        Raises
        ------
        ConfigError
            If `package` has no `__file__` (a namespace package or
            shadowed by another module of the same name).
        """
        root_module = importlib.import_module(package)
        if root_module.__file__ is None:
            raise ConfigError(
                f"Package {package!r} has no __file__ — it may be a namespace "
                f"package (missing __init__.py) or shadowed by another module "
                f"of the same name."
            )
        root_path = Path(root_module.__file__).parent

        modules: list[str] = []
        for _, name, is_pkg in pkgutil.iter_modules([str(root_path)]):
            if not is_pkg:
                continue

            if name in excluded:
                LOG.info("Skipping excluded extension: %s", name)
                continue

            if self._is_unconfigured(name):
                LOG.warning(
                    "Skipping unconfigured extension: %s has no %r section "
                    "under discord in config/icollect.yml.",
                    name, name,
                )
                continue

            module_path = f"{package}.{name}"
            module = importlib.import_module(module_path)

            if not self._is_valid(module, name, package):
                continue

            modules.append(module_path)

        return modules

    def _order(
        self, 
        modules:    list[str], 
        load_first: list[str]
    ) -> list[str]:
        """
        Reorder discovered modules so load_first entries load ahead of
        everything else, in the given order.

        Parameters
        ----------
        modules : list[str]
            Every discovered module path.
        load_first : list[str]
            Extension names (not full paths) that must load first, in
            this order.

        Returns
        -------
        list[str]
            modules, reordered so load_first entries lead.
        """
        ordered = [
            module for name in load_first
            for module in modules if module.rsplit(".", 1)[-1] == name
        ]
        remaining = [module for module in modules if module not in ordered]
        return ordered + remaining