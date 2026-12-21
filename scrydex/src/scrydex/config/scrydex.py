"""The whole configuration, and where each of its values comes from.

One model for every client. Nothing in it is required, and the client it
is handed to is what decides which half of it has to be filled.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from pathlib import Path
import json

from pydantic import (
    model_validator,
    ConfigDict,
    SecretStr,
    Field,
)

from scrydex.errors import ConfigError
from scrydex.account import Plan

from .utils import (
    get_env_fallback,
    deep_merge,
)
from .model import ConfigModel
from .storage import StorageConfig
from .webhook import WebhookConfig
from .images import ImagesConfig
from .http import HTTPConfig

if TYPE_CHECKING:
    from typing import (
        Self,
        Any,
    )
    import os


__all__ = (
    "ScrydexConfig",
)


ENV_NAMES = {
    "api_key": "SCRYDEX_API_KEY",
    "team_id": "SCRYDEX_TEAM_ID",
}
"""Each credential field, and the environment variable it falls back to."""

SCHEMA_KEY = "$schema"
"""The key an editor reads to find the schema a JSON file follows.

Declared on the model so `model_json_schema` lists it, because
`ConfigModel` forbids extra keys and a template carrying this one would
otherwise fail the very schema it points at. `_fill_credentials` is
what drops it on the way in; nothing in the configuration holds it.
"""

SCHEMA_SUFFIX = ".schema.json"
"""What `generate_json` names the schema file beside its template."""


def write_json(path: Path, data: dict[str, Any]) -> None:
    """
    Write a mapping as indented UTF-8 JSON with a trailing newline.

    Parameters
    ----------
    path : `Path`
        The file to write, replaced if it is there.
    data : `dict[str, Any]`
        What to serialise.

    Notes
    -----
    Newlines are written as ``\\n`` on every platform, so a generated
    file checked into a repository is the same bytes wherever it was
    generated.
    """
    path.write_text(
        json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n",
    )


def declare_schema_key(schema: dict[str, Any]) -> None:
    """
    Add the ``$schema`` key to a generated JSON Schema's properties.

    Parameters
    ----------
    schema : `dict[str, Any]`
        The schema pydantic generated, modified in place.
    """
    schema["properties"][SCHEMA_KEY] = {
        "type": "string",
        "description": (
            "Path to the JSON Schema this file follows. Read by editors "
            "and ignored by the SDK."
        ),  # style: ignore[trailing-comma] -- parens group a string
    }


class ScrydexConfig(ConfigModel):
    """
    Configuration values accepted by the Scrydex SDK.

    One configuration for every client. Nothing here is required, and
    the client it is handed to is what decides which half of it has to
    be filled: a client that reaches the API calls `credentials` and
    refuses to start without both of them, while a local client never
    asks and runs on a configuration carrying them just the same. That
    is what lets the same configuration be passed to either.

    The credentials are filled from the ``SCRYDEX_*`` environment
    variables when they are not passed. Each section is built with its
    own defaults when it is left out, except `webhook`, whose absence
    turns webhooks off.

    Attributes
    ----------
    api_key : `SecretStr` | `None`
        API key for the Scrydex API. Falls back to ``SCRYDEX_API_KEY``
        and then to `None`, which only a client that reaches the API
        objects to. An empty string counts as missing.
    team_id : `SecretStr` | `None`
        Team ID for the Scrydex API, on the same terms as `api_key`.
    plan : `Plan` | `None`
        The account's Scrydex plan. `None`, the default, derives it from
        the account's monthly credit allowance when the client starts,
        which costs no credit and is also what proves the API key and
        team ID. Set it to skip that read, to correct a derivation the
        SDK got wrong, or to name a plan whose allowance the SDK does
        not recognise, without which a client refuses to start.
    http : `HTTPConfig`
        Settings for the requests the SDK sends.
    storage : `StorageConfig`
        The local database that stores API data. ``enabled=False``
        turns it off.
    images : `ImagesConfig`
        Downloading and caching the images the API serves URLs for.
    webhook : `WebhookConfig` | `None`
        The webhook receiver. `None`, the default, means the client
        receives no events; ``{}`` enables them with every default.

    Examples
    --------
    .. code-block:: python

        config = ScrydexConfig(
            api_key = "...",
            team_id = "...",
            storage = {"entity_ttl": "PT6H"},
            webhook = {},
        )
    """

    model_config = ConfigDict(json_schema_extra=declare_schema_key)

    api_key: SecretStr | None     = Field(
        default     = None,
        description = (
            "API key for the Scrydex API. Null falls back to "
            "SCRYDEX_API_KEY."
        ),
    )
    team_id: SecretStr | None     = Field(
        default     = None,
        description = (
            "Team ID for the Scrydex API. Null falls back to "
            "SCRYDEX_TEAM_ID."
        ),
    )
    plan:    Plan | None          = Field(
        default     = None,
        description = (
            "The account's Scrydex plan. Null derives it from the "
            "account's credit allowance when the client starts."
        ),
    )

    http:    HTTPConfig           = Field(
        default_factory = HTTPConfig,
        description     = "Settings for the requests the SDK sends.",
    )
    storage: StorageConfig        = Field(
        default_factory = StorageConfig,
        description     = "The local database that stores API data.",
    )
    images:  ImagesConfig         = Field(
        default_factory = ImagesConfig,
        description     = "Downloading and caching the images the API serves.",
    )
    webhook: WebhookConfig | None = Field(
        default     = None,
        description = (
            "The webhook receiver. Null means the client receives no "
            "events."
        ),
    )

    @classmethod
    def from_dict(cls, config: dict[str, Any], **overrides: Any) -> Self:
        """Load configuration from a mapping.

        Parameters
        ----------
        config : `dict[str, Any]`
            The values to load.
        **overrides : `Any`
            Values that win over the mapping. A mapping naming a section
            is merged into that section rather than replacing it, so
            ``http={"timeout": 30}`` keeps the rest of the mapping's
            ``http``.

        Returns
        -------
        `Self`
            The configuration, with anything still missing filled from
            the environment and then the defaults.

        Raises
        ------
        `ConfigError`
            If `config` is not a mapping.
        """
        if not isinstance(config, dict):
            raise ConfigError(
                f"config data must be a dict, not {type(config).__name__}",
            )
        return cls.model_validate(deep_merge(config, overrides))

    @classmethod
    def from_json(cls, path: str | Path, **overrides: Any) -> Self:
        """Load configuration from a JSON file.

        Parameters
        ----------
        path : `str` | `Path`
            The file to read.
        **overrides : `Any`
            Values that win over the file, merged as `from_dict` merges
            them.

        Returns
        -------
        `Self`
            The configuration, with anything still missing filled from
            the environment and then the defaults.

        Raises
        ------
        `ConfigError`
            If the file does not hold a JSON object.
        """
        path = Path(path)
        with path.open("r", encoding="utf-8") as file:
            data = json.load(file)

        if not isinstance(data, dict):
            raise ConfigError(f"{path} must contain a JSON object")

        return cls.from_dict(data, **overrides)

    def generate_json(
        self,
        path:      str | os.PathLike[str],
        *,
        overwrite: bool = False,
        schema:    bool = True,
    ) -> None:
        """Write this configuration to a JSON file `from_json` can read.

        A template to start from, or a running setup saved to disk. The
        three secrets are written as `null` whatever they hold, which is
        also what `from_json` reads as "not set here, keep looking", so
        a key kept in the environment survives the round trip.

        Parameters
        ----------
        path : `str` | `os.PathLike[str]`
            The file to write. Its parent directory must already exist.
        overwrite : `bool`
            Whether an existing file is replaced. `False`, the default,
            raises instead, because the file may hold values edited by
            hand.
        schema : `bool`
            Whether the JSON Schema is written beside the template as
            ``<stem>.schema.json``. `True`, the default, is what gives
            an editor the key names, the types and the descriptions.
            The template points at it either way.

        Raises
        ------
        `FileExistsError`
            If either file is already there and `overwrite` is `False`.
            Nothing is written: both are checked before the first one
            is opened.

        See Also
        --------
        ScrydexConfig.from_json : Reads what this writes.

        Examples
        --------
        .. code-block:: python

            ScrydexConfig().generate_json("scrydex.json")
        """
        path        = Path(path)
        schema_path = path.with_name(f"{path.stem}{SCHEMA_SUFFIX}")

        targets = [path] + ([schema_path] if schema else [])
        if not overwrite:
            for target in targets:
                if target.exists():
                    raise FileExistsError(
                        f"{target} already exists: pass overwrite=True to "
                        f"replace it",
                    )

        values = self.model_dump(mode="json")
        # A secret is never written, and `null` is what `from_json`
        # reads as "look in .env and the environment".
        values["api_key"] = None
        values["team_id"] = None
        if values["webhook"] is not None:
            values["webhook"]["secret"] = None

        write_json(path, {SCHEMA_KEY: f"./{schema_path.name}", **values})
        if schema:
            write_json(schema_path, type(self).model_json_schema())

    def credentials(self) -> tuple[str, str]:
        """Return the API key and team ID, which the API requires.

        The one place a credential is demanded rather than merely held,
        so a client that never calls it never needs one.

        Returns
        -------
        `tuple[str, str]`
            The API key and the team ID, in that order.

        Raises
        ------
        `ConfigError`
            If either was supplied by neither the call nor the
            environment, naming the ones that were not.
        """
        api_key, team_id = self.api_key, self.team_id
        if api_key is None or team_id is None:
            missing = [f for f in ENV_NAMES if getattr(self, f) is None]
            raise ConfigError(
                f"missing {" and ".join(missing)}: a client that reaches "
                f"the Scrydex API needs both api_key and team_id, passed "
                f"to ScrydexConfig or set as "
                f"{" and ".join(ENV_NAMES[f] for f in missing)} in the "
                f"environment or a local .env file",
            )
        return api_key.get_secret_value(), team_id.get_secret_value()

    @model_validator(mode="before")
    @classmethod
    def _fill_credentials(cls, data: Any) -> Any:
        """Drop the ``$schema`` key, and fill the credentials from the
        environment.

        Finding neither is not an error here: `credentials` is what
        refuses, and only to a client that asks.

        Parameters
        ----------
        data : `Any`
            The raw input. Anything that is not a mapping is returned
            untouched, for pydantic to reject.

        Returns
        -------
        `Any`
            The input with `api_key` and `team_id` filled in, each left
            `None` where neither the input nor the environment has one.
        """
        if not isinstance(data, dict):
            return data

        data = dict(data)
        # Written by `generate_json` for the editor's benefit, and no
        # part of the configuration. `ConfigModel` forbids extra keys,
        # so a template would not load without this.
        data.pop(SCHEMA_KEY, None)

        for field, env_name in ENV_NAMES.items():
            given = data.get(field)
            if isinstance(given, SecretStr):
                given = given.get_secret_value()
            # A blank credential is a missing one, and the environment
            # is the next place to look for it.
            data[field] = given or get_env_fallback(env_name)

        return data
