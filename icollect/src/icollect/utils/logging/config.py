from __future__ import annotations
from typing import Annotated
from pathlib import Path
import logging

from pydantic import (
    ValidationError,
    BeforeValidator,
    BaseModel,
)
import yaml

from errors import ConfigError


PATH = "config/logging.yml"


def _resolve_level(value: object) -> int:
    """
    Resolve a level name to its `logging` constant.

    Parameters
    ----------
    value : `object`
        The raw value from the config file. A standard level name, in
        any case. A number is not a level name and is rejected.

    Returns
    -------
    `int`
        The matching `logging` level constant.

    Raises
    ------
    `ValueError`
        If the value is not a standard level name. Pydantic wraps it
        with the offending key, and the loader turns that into a
        `ConfigError`.
    """
    levels = logging.getLevelNamesMapping()
    level  = levels.get(str(value).upper())

    if level is None:
        names = ", ".join(sorted(levels))
        raise ValueError(
            f"Unknown log level {value!r}. Expected one of {names}.",
        )

    return level


type LogLevel = Annotated[int, BeforeValidator(_resolve_level)]
"""A level name from the config file, resolved at load to its `int`."""


class ConsoleHandlerConfig(BaseModel):
    enabled: bool
    level:   LogLevel


class FileHandlerConfig(BaseModel):
    enabled:      bool
    level:        LogLevel
    path:         str
    max_bytes:    int
    backup_count: int


class HandlersConfig(BaseModel):
    console: ConsoleHandlerConfig
    file:    FileHandlerConfig


class LoggingConfig(BaseModel):
    """
    Logging configuration: handler setup and per-module level
    overrides.

    `modules` maps a logger name to a level string, or `null` to
    inherit the root `level`. Loaded from config/logging.yml, resolved
    relative to the project root, same as every other config file.

    Attributes
    ----------
    level : `LogLevel`
        The root logger's level, and the ceiling on every handler.
    modules : `dict[str, LogLevel | None]`
        One override per logger name, keyed by the bare dotted module
        path `__name__` produces. `None` inherits `level`.
    """

    level:    LogLevel
    handlers: HandlersConfig
    modules:  dict[str, LogLevel | None] = {}

    @classmethod
    def load(cls, root: Path) -> LoggingConfig:
        """
        Load and validate logging config from config/logging.yml.

        Parameters
        ----------
        root : `Path`
            The project root. The config file is resolved at
            `root / PATH`.

        Returns
        -------
        `LoggingConfig`
            The validated logging config.

        Raises
        ------
        `ConfigError`
            If the config file is missing, malformed, or fails
            validation, including an unknown level name.
        """
        path = root / PATH

        if not path.exists():
            raise ConfigError(f"Logging config file not found: {path}")

        try:
            raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        except yaml.YAMLError as e:
            raise ConfigError(f"Malformed YAML in {path}: {e}") from e

        try:
            return cls.model_validate(raw)
        except ValidationError as e:
            raise ConfigError(f"Invalid logging config: {e}") from e
