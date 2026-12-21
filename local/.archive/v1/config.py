from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from .cache.config import CacheConfig
from .errors import ConfigError

__all__ = (
    "ScrydexConfig",
)

# config.md "Precedence", level 2. Secrets come from here or the constructor,
# never from a file.
ENVIRONMENT = {
    "api_key": "SCRYDEX_API_KEY",
    "team_id": "SCRYDEX_TEAM_ID",
    "plan": "SCRYDEX_PLAN",
    "cache": "SCRYDEX_CACHE_ENABLED",
    # The table's one nested target. resolve() merges it over the file's
    # cache block, because every other entry is a flat field name.
    "cache.path": "SCRYDEX_CACHE_PATH",
}

# The two a configuration file may never carry, so one stays safe to commit.
SECRETS = ("api_key", "team_id")

# Pydantic tags each member of a union field in the error location, and a
# tag is not a field name. ``cache`` is the only union, so this is its two.
_UNION_TAGS = frozenset({"bool", "CacheConfig"})

_TRUE = {"1", "true", "yes", "on"}
_FALSE = {"0", "false", "no", "off"}


class ScrydexConfig(BaseModel):
    """The ten options of config.md, resolved once and validated together.

    Build one with :meth:`resolve`, which applies the precedence chain.
    Constructing it directly skips the environment and any file, which is
    what the tests and an explicit caller want.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    api_key: str
    team_id: str
    plan: str | None = None
    max_credits: int | None = None
    allow_overage: bool = False
    # validate_default, so the default True is normalised too.
    cache: bool | CacheConfig = Field(default=True, validate_default=True)
    timeout: float = 10.0
    max_retries: int = 3
    language: str | None = None
    base_url: str = "https://api.scrydex.com"

    @field_validator("api_key", "team_id", "language")
    @classmethod
    def _non_empty(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not value.strip():
            raise ValueError("must not be empty")
        return value.strip()

    @field_validator("cache")
    @classmethod
    def _cache_model(cls, value: bool | CacheConfig) -> bool | CacheConfig:
        # Every consumer then sees False or a config, and nobody handles
        # three cases.
        return CacheConfig() if value is True else value

    @field_validator("max_credits")
    @classmethod
    def _positive_credits(cls, value: int | None) -> int | None:
        if value is not None and value <= 0:
            raise ValueError("must be positive")
        return value

    @field_validator("timeout")
    @classmethod
    def _positive_timeout(cls, value: float) -> float:
        if value <= 0:
            raise ValueError("must be positive")
        return value

    @field_validator("max_retries")
    @classmethod
    def _not_negative(cls, value: int) -> int:
        if value < 0:
            raise ValueError("must not be negative")
        return value

    @classmethod
    def resolve(
        cls,
        *,
        file: str | Path | dict[str, Any] | None = None,
        **arguments: Any,
    ) -> ScrydexConfig:
        """Constructor argument, then environment, then file, then default.

        Resolved once. Nothing here is re-read later, so a running client
        cannot change behaviour underneath its caller.
        """
        values: dict[str, Any] = {}
        if file is not None:
            values.update(cls._read_file(file))

        # config.md: the SDK reads .env when python-dotenv is present, and
        # does not require it. So it stays undeclared in pyproject.toml.
        try:
            from dotenv import find_dotenv, load_dotenv
        except ImportError:
            pass
        else:
            # usecwd, because the bare call searches the *calling file's*
            # ancestors — for an installed package, the wrong tree entirely.
            load_dotenv(find_dotenv(usecwd=True))

        environment = cls._read_environment()
        # cache.path is a nested target: it sets one key of the cache block
        # and leaves the rest of the file's alone. The merge lives here
        # because resolve() is the only place the file's block is visible.
        path = environment.pop("cache.path", None)
        values.update(environment)
        if path is not None and environment.get("cache") is not False:
            block = values.get("cache")
            values["cache"] = {
                **(block if isinstance(block, dict) else {}),
                "path": path,
            }
        values.update({k: v for k, v in arguments.items() if v is not None})

        try:
            return cls(**values)
        except ValidationError as exc:
            # A union field reports one error per member; the most specific
            # one is the one that names the key the caller got wrong.
            error = max(exc.errors(), key=lambda item: len(item["loc"]))
            parts = [str(part) for part in error["loc"]]
            # The union tag sits at index 1 and nowhere else. Stripping by
            # value would also eat a user's own dict key further along --
            # cache.tier_overrides carries user data in the location.
            if len(parts) > 1 and parts[1] in _UNION_TAGS:
                del parts[1]
            field = ".".join(parts) or "configuration"
            raise ConfigError(f"{field}: {error['msg']}", field=field) from exc

    @classmethod
    def from_file(
        cls,
        source: str | Path | dict[str, Any],
        **arguments: Any,
    ) -> ScrydexConfig:
        """Load a JSON file, or a dict, through the same precedence chain."""
        return cls.resolve(file=source, **arguments)

    @classmethod
    def _read_file(cls, source: str | Path | dict[str, Any]) -> dict[str, Any]:
        if isinstance(source, dict):
            data: Any = source
        else:
            path = Path(source)
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except OSError as exc:
                raise ConfigError(f"cannot read {path}: {exc.strerror}") from exc
            except json.JSONDecodeError as exc:
                raise ConfigError(f"{path} is not valid JSON: {exc}") from exc

        if not isinstance(data, dict):
            raise ConfigError("a configuration file must hold an object")

        for key in data:
            if key in SECRETS:
                raise ConfigError(
                    f"{key} must not appear in a configuration file; "
                    "it comes from the environment or the constructor",
                    field=key,
                )
            if key not in cls.model_fields:
                raise ConfigError(f"unknown configuration key: {key}", field=key)

        return dict(data)

    @classmethod
    def _read_environment(cls) -> dict[str, Any]:
        values: dict[str, Any] = {}
        for field, variable in ENVIRONMENT.items():
            if field not in cls.model_fields:  # cache.path, handled below
                continue
            raw = os.environ.get(variable)
            if raw is None or not raw.strip():
                continue
            values[field] = cls._coerce(field, raw.strip(), variable)

        # Off is off: SCRYDEX_CACHE_ENABLED=false disables the cache
        # whatever SCRYDEX_CACHE_PATH says, which resolve() honours when it
        # merges this.
        path = (os.environ.get(ENVIRONMENT["cache.path"]) or "").strip()
        if path:
            values["cache.path"] = Path(path)
        return values

    @classmethod
    def _coerce(cls, field: str, raw: str, variable: str) -> Any:
        # bool | CacheConfig is not bool, and left unwidened this check
        # would hand "perhaps" to Pydantic's lax coercion instead of raising.
        if cls.model_fields[field].annotation not in (bool, bool | CacheConfig):
            return raw
        if raw.lower() in _TRUE:
            return True
        if raw.lower() in _FALSE:
            return False
        raise ConfigError(
            f"{variable} must be one of {sorted(_TRUE | _FALSE)}, not {raw!r}",
            field=field,
        )
