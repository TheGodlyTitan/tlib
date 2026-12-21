from __future__ import annotations
from typing import TYPE_CHECKING
import json
import yaml

from utils.pydantic import require_env
from errors import ConfigError

if TYPE_CHECKING:
    from typing import Any, Callable
    from pathlib import Path


__all__ = (
    "compose_yaml",
    "compose_json",
)


type Parser = Callable[[str], Any]
"""Turns one config file's text into the mapping it describes."""

type Format = tuple[str, Parser, type[Exception]]
"""A file format: its name for an error message, its parser, its fault."""


_YAML: Format = ("YAML", yaml.safe_load,  yaml.YAMLError)
_JSON: Format = ("JSON", json.loads,      json.JSONDecodeError)

# Which section's field each credential fills. Both embed a secret, so
# neither is ever written to a file on disk.
_FROM_ENV = (
    ("bot",      "token", "ICOLLECT_DISCORD_TOKEN"),
    ("database", "url",   "ICOLLECT_DATABASE_URL"),
)


# ── Composition ───────────────────────────────────────────────────────────────

def compose_yaml(path: Path) -> dict[str, Any]:
    """
    Read a YAML index and return the mapping it composes.

    Parameters
    ----------
    path : `Path`
        The index file. Every path it names is resolved relative to this
        file's own parent directory.

    Returns
    -------
    `dict[str, Any]`
        One mapping of section name to that section's parsed contents,
        ready for `ICollectConfig.from_dict`. Nothing is validated.

    Raises
    ------
    `ConfigError`
        If the index or any file it names is missing or malformed, or if
        either required environment variable is unset.
    """
    return _compose(path, _YAML)


def compose_json(path: Path) -> dict[str, Any]:
    """
    Read a JSON index and return the mapping it composes.

    The same index shape as `compose_yaml`, for free: the index names
    sections and file paths, and nothing about that is YAML's.

    Parameters
    ----------
    path : `Path`
        The index file. Every path it names is resolved relative to this
        file's own parent directory.

    Returns
    -------
    `dict[str, Any]`
        One mapping of section name to that section's parsed contents,
        ready for `ICollectConfig.from_dict`. Nothing is validated.

    Raises
    ------
    `ConfigError`
        If the index or any file it names is missing or malformed, or if
        either required environment variable is unset.
    """
    return _compose(path, _JSON)


def _compose(path: Path, fmt: Format) -> dict[str, Any]:
    """
    Walk an index of section name to file path into one mapping.

    An entry is either one file path or a nested mapping of name to
    file path, and which it is comes from its shape rather than from
    its key. `game` and `discord` both nest, and a third nested
    domain needs nothing added here. An entry with no value at all is
    that domain with no sections.
    """
    index = _read(path, fmt, f"Config index file not found: {path}")

    if not isinstance(index, dict):
        raise ConfigError(
            f"{path} must be a mapping of domain to file path",
        )

    root = path.parent
    raw: dict[str, Any] = {}

    for key, entry in index.items():
        match entry:
            case str():
                raw[key] = _section(root / entry, key, fmt)
            case dict() | None:
                raw[key] = {
                    name: _section(root / rel, name, fmt)
                    for name, rel in (entry or {}).items()
                }
            case _:
                raise ConfigError(
                    f"{path}'s {key!r} entry must be a file path or a "
                    f"mapping of name to file path",
                )

    for section, field, variable in _FROM_ENV:
        raw.setdefault(section, {})[field] = require_env(variable)

    return raw


def _section(path: Path, key: str, fmt: Format) -> dict[str, Any]:
    """
    Read one section's file, treating an empty one as no settings.
    """
    missing = f"Config file not found for {key!r}: {path}"
    return _read(path, fmt, missing) or {}


def _read(path: Path, fmt: Format, missing: str) -> Any:
    """
    Parse one config file, or raise `ConfigError` saying why not.
    """
    name, parse, fault = fmt

    if not path.exists():
        raise ConfigError(missing)

    try:
        return parse(path.read_text(encoding="utf-8"))
    except fault as e:
        raise ConfigError(f"Malformed {name} in {path}: {e}") from e
