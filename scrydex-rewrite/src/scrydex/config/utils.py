"""Per-user paths and environment fallbacks."""
from __future__ import annotations
from typing import TYPE_CHECKING
from pathlib import Path
import logging
import sys
import os

from pydantic import SecretStr

from scrydex.errors import ConfigError

if TYPE_CHECKING:
    from typing import Any


__all__ = (
    "default_cache_dir",
    "default_image_dir",
    "default_cache_db",
    "get_env_fallback",
    "fill_secret",
    "normalise_path",
    "deep_merge",
    "DEFAULT_IMAGE_DIR",
    "DEFAULT_DB_NAME",
)


LOG = logging.getLogger(__name__)

DEFAULT_DB_NAME: str = "scrydex.db"
"""The filename the default database is written under."""

DEFAULT_IMAGE_DIR: str = "images"
"""The folder name the image cache takes inside the per-user cache dir."""

APP_NAME: str = "scrydex-rewrite"
"""The Scrydex application name."""


def default_cache_dir(app: str = APP_NAME) -> Path:
    """
    Return the per-user cache directory for the operating system.

    Windows gives ``%LOCALAPPDATA%\\Cache\\<app>``, macOS
    ``~/Library/Caches/<app>``, and anything else
    ``$XDG_CACHE_HOME/<app>`` or ``~/.cache/<app>``.

    Parameters
    ----------
    app : `str`
        The directory name to put under the cache root. Defaults to
        ``"scrydex-rewrite"``.

    Returns
    -------
    `Path`
        The directory, which is not created here.

    Notes
    -----
    The Windows layout is the SDK's own rather than platformdirs'
    ``%LOCALAPPDATA%\\<app>\\Cache``.
    """
    home = Path.home()
    if sys.platform == "win32":
        local = os.environ.get("LOCALAPPDATA") or str(home / "AppData" / "Local")
        root  = Path(local) / "Cache"

    elif sys.platform == "darwin":
        root = home / "Library" / "Caches"

    else:
        xdg  = os.environ.get("XDG_CACHE_HOME")
        root = Path(xdg) if xdg and Path(xdg).is_absolute() else home / ".cache"
    return root / app


def default_cache_db() -> Path:
    """
    Return the database path a configuration defaults to, creating its
    directory.

    Returns
    -------
    `Path`
        ``scrydex.db`` in the per-user cache directory, whose parent is
        made if it is not there. The file itself is not created, so a
        local client still sees a missing database as missing.
    """
    cache_dir = default_cache_dir()
    cache_dir.mkdir(parents=True, exist_ok=True)
    return cache_dir / DEFAULT_DB_NAME


def default_image_dir() -> Path:
    """
    Return the folder the image cache defaults into.

    Returns
    -------
    `Path`
        ``images`` inside the per-user cache directory, beside
        ``scrydex.db``. Not created here; the client makes it on the
        first write.
    """
    return default_cache_dir() / DEFAULT_IMAGE_DIR


def normalise_path(value: Any) -> Any:
    """Trim path delimiters and ensure a leading slash."""
    # Compared against the request target, which always starts with one.
    # Normalising here rather than at every comparison is what stops
    # `path="scrydex"` matching nothing.
    if not isinstance(value, str):
        return value
    value = value.strip()
    if not value.startswith("/"):
        value = f"/{value}"
    return value.rstrip("/") or "/"


def get_env_fallback(key: str, filepath: str | Path = ".env") -> str | None:
    """
    Return a value from the OS environment, then from a ``.env`` file.

    The file is parsed without a dependency, and nothing is written back
    to `os.environ`.

    Parameters
    ----------
    key : `str`
        The variable to read.
    filepath : `str` | `Path`
        The file to fall back to, resolved against the current working
        directory, so a bare ``.env`` is found only when the process was
        started from the directory holding it. A service, a scheduled
        job or a run from anywhere else sees no file at all. Defaults to
        ``".env"``.

    Returns
    -------
    `str` | `None`
        The value, with surrounding quotes stripped, or `None` if
        neither the environment nor the file supplies one. A blank value
        counts as none.

    Raises
    ------
    `ConfigError`
        If the file is not UTF-8.
    """
    if os.environ.get(key, "").strip():
        return os.environ[key]

    env_path = Path(filepath)
    if not env_path.exists():
        LOG.debug(
            "%s is not set, and no %s exists in %s", key, env_path, Path.cwd(),
        )
        return None

    try:
        # Windows editors may write a byte order mark.
        lines = env_path.read_text(encoding="utf-8-sig").splitlines()
    except UnicodeDecodeError:
        # The error holds the file's text, so it is not chained.
        raise ConfigError(f"{env_path.resolve()} is not UTF-8") from None

    for line in lines:
        name, _, value = line.partition("=")
        value = value.strip().strip("'\"")
        if name.strip() == key and value.strip():
            return value

    LOG.debug("%s is set neither in the environment nor in %s", key, env_path)
    return None


def fill_secret(given: Any, env_name: str) -> Any:
    """Return a secret as given, or from the environment if it is blank."""
    text = given.get_secret_value() if isinstance(given, SecretStr) else given
    if text is None or (isinstance(text, str) and not text.strip()):
        return get_env_fallback(env_name)
    return given


def deep_merge(
    base:      dict[str, Any],
    overrides: dict[str, Any],
) -> dict[str, Any]:
    """
    Return `base` with `overrides` merged into it.

    Parameters
    ----------
    base : `dict[str, Any]`
        The values to merge into. Not modified.
    overrides : `dict[str, Any]`
        The values that win. A mapping whose key names a mapping in
        `base` is merged key by key; anything else replaces the value
        outright.

    Returns
    -------
    `dict[str, Any]`
        A new mapping.
    """
    merged = dict(base)
    for key, value in overrides.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged