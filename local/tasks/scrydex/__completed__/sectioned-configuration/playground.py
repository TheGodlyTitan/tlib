"""
Configuration for scrydex.py, split into sections.

[Dependencies]:
- model-generics - Requires ScrydexModel as a base model.

[Upgrades]
- Separation of configuration groupings
- Improved annotated types
- Use of Pydantic built-in types
"""
import json
from datetime import timedelta
from pathlib import Path
from typing import Annotated, Any, Self

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    HttpUrl,
    NonNegativeInt,
    SecretStr,
    field_validator,
    model_validator,
)

from scrydex.errors import ConfigError
from scrydex.lib import Plan

# Existing Config Utils
from scrydex.config import ( 
    get_env_fallback,
    default_cache_dir,
    DEFAULT_DB_NAME,
)


__all__ = (
    "ScrydexConfig",
    "HTTPConfig",
    "StorageConfig",
    "WebhookConfig",
)


# ———— Generic Model ———————————————————————————————————————————————————————————
# Developed as part of `model-generics` upgrade

class ScrydexModel(BaseModel):
    pass

# ———— Annotated Types —————————————————————————————————————————————————————————

type Seconds = Annotated[
    float,
    Field(gt=0, allow_inf_nan=False, description="A duration in seconds; finite and greater than zero."),
]
"""A duration in seconds.

Must be a finite number greater than zero. ``inf`` and ``nan`` are rejected.
"""

type TTL = Annotated[
    timedelta,
    Field(gt=timedelta(0), description="A positive duration: seconds, or an ISO 8601 duration such as 'PT1H'."),
]
"""A positive time-to-live.

Accepts a ``timedelta``, a number of seconds, or an ISO 8601 duration string.
Fields that can live forever use ``TTL | None``, with ``None`` as forever.
"""

type Port = Annotated[
    int,
    Field(ge=1, le=65535, description="A TCP port number from 1 to 65535."),
]
"""A TCP port number from 1 to 65535.

``0`` is rejected: it asks the OS for a random free port, which an
externally registered address (such as a webhook URL) could never target.
Ports below 1024 are allowed but usually need elevated privileges to bind.
"""


def _normalise_path(value: Any) -> Any:
    # Compared against the request target, which always starts with one.
    # Normalising here rather than at every comparison is what stops
    # `path="scrydex"` silently matching nothing.
    if not isinstance(value, str):
        return value
    value = value.strip()
    if not value.startswith("/"):
        value = f"/{value}"
    return value.rstrip("/") or "/"


type URLPath = Annotated[
    str,
    BeforeValidator(_normalise_path),
    Field(
        pattern=r"^/[^\s?#]*$",
        description="A URL path such as '/scrydex'; no whitespace, query string or fragment.",
    ),
]
"""A URL path, e.g. ``"/scrydex"`` or ``"/hooks/scrydex"``.

Normalised before it is checked: a missing leading ``/`` is added and a
trailing ``/`` is removed, so ``"scrydex"``, ``"/scrydex"`` and
``"/scrydex/"`` are all stored as ``"/scrydex"``. Whitespace inside the
path, a query string (``?``) and a fragment (``#``) are rejected.
"""


# ———— Bases ———————————————————————————————————————————————————————————————————

class ConfigSection(ScrydexModel):
    """Base for every config model: immutable, and unknown keys are errors."""

    model_config = ConfigDict(frozen=True, extra="forbid")


# ———— Config Sections —————————————————————————————————————————————————————————

class HTTPConfig(ConfigSection):
    """
    Settings for requests sent to the Scrydex API.

    Options
    -------
    **timeout** (optional, default 10.0)
        Seconds to wait for one request. Every endpoint serves at most
        one page, so ten seconds is generous for all of them -- raise it
        on a slow link rather than lower it to fail faster, because a
        request that times out is a request whose answer nobody knows.
    **max_retries** (optional, default 3)
        How many further attempts a request gets after the first one
        fails. The budget is spent only on failures that retrying can
        clear: a dropped connection, a read timeout, and a ``429``. A
        ``4xx`` and a ``5xx`` alike raise on the first attempt -- see
        ``docs/_reference/http.md``'s retry table for why each row is
        where it is.

        ``0`` is one attempt and no retry. The backoff schedule itself
        is not configurable.
    **base_url** (optional, default ``https://api.scrydex.com``)
        The API to send to. Point it at a recording proxy or a local
        fake to run against something that is not Scrydex; there is no
        reason to set it otherwise.
    """

    timeout:     Seconds        = 10.0
    # 0 is one attempt and no retry. A budget below zero is not fewer
    # attempts than one, it is a `get_` that never sends.
    max_retries: NonNegativeInt = 3
    base_url:    HttpUrl        = HttpUrl("https://api.scrydex.com")


class StorageConfig(ConfigSection):
    """
    The local database that stores API data.

    Options
    -------
    **db_path** (optional)
        Path to the local database. Three states, and the difference
        between the last two is whether the key is given at all:

        - left out entirely -- ``scrydex.db`` in the per-user cache
          directory for your operating system;
        - a path -- that file;
        - ``None`` -- no database. Nothing is written to disk, and
          every ``get_`` reaches the API unless this same client
          already bought it.
    **endpoint_ttl** (optional, default forever)
        How long a stored endpoint response stays valid before it is
        requested again. ``None`` -- the default -- means forever: a
        stored response is never re-requested, and so never costs a
        second credit. ``0`` is accepted and means the same.
    **entity_ttl** (optional, default forever)
        How long a stored card, expansion, listing or product stays
        valid before a ``get_`` passes over it and pays to fetch it
        again. ``None`` (or ``0``) means forever, which is what keeps a
        filled database free. Prices move, so an account that follows
        them wants a TTL here or a ``sync_`` call at the call site.

        Both TTLs take seconds (``3600``), an ISO 8601 duration
        (``"PT1H"``) or a ``timedelta``.
    **max_response_bytes** (optional, default ``None``)
        A size cap on the stored response bodies, in bytes. ``None`` --
        the default -- is no cap, and the file grows as far as what is
        swept into it.

        Set it and the first connection a client opens prunes the
        oldest *replayable* bodies until the rest fit: a page whose
        every card is already a row beside it, and never a body holding
        anything the database does not hold twice. So the file can stay
        over the cap, and nothing paid for is lost -- what a prune costs
        is a later sweep of that scope paying for the page again. Off by
        default deliberately: an SDK whose point is not paying twice
        should not delete rows a caller did not ask it to.

        The whole management surface is ``client.storage`` --
        ``prune(dry_run=True)`` first on a database that matters.
    """

    db_path:            Path | None           = None
    endpoint_ttl:       TTL | None            = None
    entity_ttl:         TTL | None            = None
    # A cap below zero is not a smaller cap, it is a prune of
    # everything prunable with nothing in the config saying so.
    max_response_bytes: NonNegativeInt | None = None

    @model_validator(mode="before")
    @classmethod
    def _default_db_path(cls, data: Any) -> Any:
        # `not in`, not `is None`: an explicit `db_path=None` asks for
        # no database at all, and only the raw mapping tells that apart
        # from a key that was never given.
        if isinstance(data, dict) and "db_path" not in data:
            cache_dir = default_cache_dir()
            cache_dir.mkdir(parents=True, exist_ok=True)
            data = {**data, "db_path": cache_dir / DEFAULT_DB_NAME}
        return data

    @field_validator("endpoint_ttl", "entity_ttl", mode="before")
    @classmethod
    def _zero_ttl_is_forever(cls, value: Any) -> Any:
        # `0` meant forever before TTLs became optional durations, so it
        # still does. Without this it would fail the `gt=0` check rather
        # than silently meaning "expire immediately".
        if value == 0 or value == timedelta(0):
            return None
        return value

    @field_validator("db_path", mode="after")
    @classmethod
    def _validate_db_path(cls, value: Path | None) -> Path | None:
        # `None` is the caller asking for no database, not a path to check.
        if value is None:
            return None
        value = value.expanduser()
        if not value.parent.is_dir():
            raise ValueError(
                f"db_path parent directory does not exist: {value.parent}"
            )
        return value


class WebhookConfig(ConfigSection):
    """
    Local HTTP listener for Scrydex webhook deliveries.

    Leave ``ScrydexConfig.webhook`` unset to disable webhooks entirely;
    ``"webhook": {}`` enables them with every default below.

    Options
    -------
    **secret** (optional)
        The signing secret for webhook deliveries, from your Scrydex
        dashboard, starting ``whsec_``. If not given, read from the
        ``SCRYDEX_WEBHOOK_SECRET`` environment variable.

        Every delivery is verified against this, and starting a receiver
        without one raises ``ConfigError`` rather than accepting unsigned
        POSTs from anyone who finds the port.
    **host**, **port**, **path** (optional)
        Where ``client.run()`` listens for deliveries --
        ``127.0.0.1:8080/scrydex`` by default. The host and port are the
        socket this process binds; the path is the one route that
        answers, and anything else gets ``404``.

        Scrydex has to be able to reach it, so the public URL you
        register points at this port through whatever forwards to it --
        and the default assumes that forwarder runs on this host, which
        a reverse proxy or a development tunnel does. Set the host
        explicitly to be reachable from anywhere else: ``"0.0.0.0"`` in
        a container, where the port is published rather than private.
        The default is the loopback address because the port is a trust
        boundary, and the safe side of one is the side you opt out of.
    """

    secret: SecretStr | None = None
    host:   str              = "127.0.0.1"
    port:   Port             = 8080
    path:   URLPath          = "/scrydex"


# ———— Core Configuration ——————————————————————————————————————————————————————

_ENV_NAMES = {
    "api_key": "SCRYDEX_API_KEY",
    "team_id": "SCRYDEX_TEAM_ID",
}
"""Required fields, and the variable each falls back to. Missing one raises."""

_WEBHOOK_SECRET_ENV = "SCRYDEX_WEBHOOK_SECRET"
"""
Fallback for ``webhook.secret``, which is allowed to stay unset.

Only consulted when the ``webhook`` section is present: an account that
never receives webhooks has no secret to give. The receiver is what
refuses to start without one -- not the config.
"""


def _deep_merge(base: dict[str, Any], overrides: dict[str, Any]) -> dict[str, Any]:
    """Merge ``overrides`` into ``base``, recursing into nested mappings.

    So ``from_json(path, http={"timeout": 30})`` changes one value in the
    file's ``http`` section rather than replacing the whole section.
    """
    merged = dict(base)
    for key, value in overrides.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


class ScrydexConfig(ConfigSection):
    """
    Configuration values accepted by the Scrydex SDK.

    Options
    -------
    **api_key** (required)
        API key for the Scrydex API. If not given, read from the
        ``SCRYDEX_API_KEY`` environment variable.
    **team_id** (required)
        Team ID for the Scrydex API. If not given, read from the
        ``SCRYDEX_TEAM_ID`` environment variable.

        Neither is optional: a ``ConfigError`` naming the environment
        variable is raised when neither the call nor the environment
        supplies one.
    **plan** (optional)
        The account's Scrydex plan. Left unset, it is derived from the
        account's monthly credit allowance when the client starts --
        which costs no credit, and is also what proves the API key and
        Team ID. Set it to skip that read, to correct a derivation the
        SDK got wrong, or to name a plan whose allowance the SDK does
        not recognise -- without one, a client refuses to start.
    **http** (optional)
        Request settings; see ``HTTPConfig``.
    **storage** (optional)
        The local database; see ``StorageConfig``.
    **webhook** (optional)
        The webhook receiver; see ``WebhookConfig``. Unset means the
        client receives no webhook events.
    """

    # The empty defaults are never the value a caller sees:
    # `_fill_defaults` either finds one or raises. They are here so that
    # `ScrydexConfig()` -- the environment-only form -- is as legal to a
    # type-checker as it is at runtime.
    api_key: SecretStr            = SecretStr("")
    team_id: SecretStr            = SecretStr("")
    plan:    Plan | None          = None

    http:    HTTPConfig           = Field(default_factory=HTTPConfig)
    storage: StorageConfig        = Field(default_factory=StorageConfig)
    webhook: WebhookConfig | None = None

    @classmethod
    def from_dict(cls, config: dict[str, Any], **overrides: Any) -> Self:
        """
        Load configuration from a mapping.

        Precedence (highest first): keyword overrides, mapping values,
        then SCRYDEX_* environment variables. Overrides merge into nested
        sections rather than replacing them.
        """
        if not isinstance(config, dict):
            raise ConfigError(
                f"config data must be a dict, not {type(config).__name__}"
            )
        return cls.model_validate(_deep_merge(config, overrides))

    @classmethod
    def from_json(cls, path: str | Path, **overrides: Any) -> Self:
        """
        Load configuration from a JSON file.

        Precedence (highest first): keyword overrides, JSON file values,
        then SCRYDEX_* environment variables.
        """
        path = Path(path)
        with path.open("r", encoding="utf-8") as file:
            data = json.load(file)

        if not isinstance(data, dict):
            raise ConfigError(f"{path} must contain a JSON object")

        return cls.from_dict(data, **overrides)

    @model_validator(mode="before")
    @classmethod
    def _fill_defaults(cls, data: Any) -> Any:
        """Fill missing credentials and the webhook secret from the environment."""
        if not isinstance(data, dict):
            return data

        data = dict(data)

        for field, env_name in _ENV_NAMES.items():
            if data.get(field) in (None, ""):
                value = get_env_fallback(env_name)
                if value is None:
                    raise ConfigError(
                        f"{field} is required: pass it to ScrydexConfig "
                        f"or set {env_name} in the environment or a "
                        f"local .env file"
                    )
                data[field] = value

        webhook = data.get("webhook")
        if isinstance(webhook, dict) and webhook.get("secret") is None:
            secret = get_env_fallback(_WEBHOOK_SECRET_ENV)
            if secret is not None:
                data["webhook"] = {**webhook, "secret": secret}

        return data