from __future__ import annotations
from typing import TYPE_CHECKING
from pathlib import Path
import importlib.util
import logging

import pytest
import yaml

from errors import ConfigError
from utils.logging import (
    configure_logging,
    LoggingConfig,
)

if TYPE_CHECKING:
    from typing import (
        Generator,
        Any,
    )


ROOT = Path(__file__).resolve().parents[3]

# Every `modules` key that is not a project module. The four libraries
# own their root loggers, and `startup` is the name the startup report
# is emitted on, which belongs to no module at all.
_NOT_A_MODULE = frozenset({
    "discord",
    "asyncio",
    "sqlalchemy",
    "aiosqlite",
    "startup",
})

_RAW: dict[str, Any] = {
    "level": "INFO",
    "handlers": {
        "console": {
            "enabled": False,
            "level":   "INFO",
        },
        "file": {
            "enabled":      False,
            "level":        "DEBUG",
            "path":         "iCollect.log",
            "max_bytes":    1_000,
            "backup_count": 1,
        },
    },
    "modules": {},
}


@pytest.fixture(autouse=True)
def _restore_logging() -> Generator[None, None, None]:
    # `configure_logging` mutates the one logging tree the whole process
    # shares, so a test that calls it would otherwise leave its handlers
    # and its root level behind for every suite collected after this one.
    root     = logging.getLogger()
    level    = root.level
    handlers = root.handlers[:]
    yield
    root.setLevel(level)
    root.handlers[:] = handlers


@pytest.fixture
def shipped() -> LoggingConfig:
    return LoggingConfig.load(ROOT)


def _config(**overrides: Any) -> LoggingConfig:
    """
    Build a config from the shipped shape, overriding what a test names.
    """
    return LoggingConfig.model_validate(_RAW | overrides)


def _write(root: Path, **overrides: Any) -> Path:
    """
    Write a config file where `load` looks for one, and return the root.
    """
    path = root / "config" / "logging.yml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(_RAW | overrides), encoding="utf-8")
    return root


# ── The Module Keys ───────────────────────────────────────────────────────────

def test_every_project_module_key_names_an_importable_module(
    shipped: LoggingConfig,
) -> None:
    # The reason this file exists. A key naming a module that does not
    # exist creates a logger nothing logs to, so the override is a
    # silent no-op: that is how 32 of the file's 37 keys stopped working
    # across a rename and a move into `api/`. A rename now fails here
    # instead.
    unresolved = [
        name for name in shipped.modules
        if name not in _NOT_A_MODULE
        and importlib.util.find_spec(name) is None
    ]

    assert unresolved == []


def test_no_module_key_carries_the_package_prefix(
    shipped: LoggingConfig,
) -> None:
    # `icollect/__init__.py` puts the package directory on `sys.path`,
    # so `__name__` is `bot.client` and never `icollect.bot.client`. A
    # prefixed key would resolve under `find_spec` and still address
    # nothing, so the check above cannot see it.
    prefixed = [
        name for name in shipped.modules
        if name.startswith("icollect.")
    ]

    assert prefixed == []


# ── Level Resolution ──────────────────────────────────────────────────────────

def test_a_level_name_resolves_to_its_logging_constant() -> None:
    assert _config(level="warning").level == logging.WARNING


def test_a_module_override_resolves_the_same_way() -> None:
    config = _config(modules={"cache.builder": "debug", "bot": None})

    assert config.modules == {"cache.builder": logging.DEBUG, "bot": None}


def test_an_unknown_level_name_fails_validation() -> None:
    with pytest.raises(ValueError, match="Unknown log level"):
        _config(level="VERBOSE")


def test_a_numeric_level_is_not_a_level_name() -> None:
    # `config/content.yml` spells INFO as the integer 20, which is the
    # same setting in a second language. Only names validate.
    with pytest.raises(ValueError, match="Unknown log level"):
        _config(level=20)


def test_loading_an_unknown_level_name_raises_config_error(
    tmp_path: Path,
) -> None:
    # The level used to default to INFO in the two handler cases and
    # warn in the third, so the same typo behaved three ways and never
    # stopped a boot.
    root = _write(tmp_path, level="VERBOSE")

    with pytest.raises(ConfigError, match="Unknown log level"):
        LoggingConfig.load(root)


# ── Application ───────────────────────────────────────────────────────────────

def test_configure_logging_leaves_the_root_logger_at_the_configured_level(
) -> None:
    # `level` used to be read only as the fallback for a `null` module
    # key, while the root logger was pinned to DEBUG, so no value in the
    # file could quiet the project.
    configure_logging(_config(level="WARNING"))

    assert logging.getLogger().level == logging.WARNING


def test_a_null_module_override_inherits_the_root_level() -> None:
    configure_logging(_config(level="WARNING", modules={"cache": None}))

    assert logging.getLogger("cache").level == logging.WARNING
