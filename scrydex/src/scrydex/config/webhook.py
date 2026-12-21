"""The webhook section: the listener Scrydex delivers events to."""
from __future__ import annotations
from typing import TYPE_CHECKING

from pydantic import (
    model_validator,
    SecretStr,
    Field,
)

from .utils import get_env_fallback
from .model import ConfigModel
from .types import (
    URLPath,
    Port,
)

if TYPE_CHECKING:
    from typing import Any


__all__ = (
    "WebhookConfig",
)


WEBHOOK_SECRET_ENV = "SCRYDEX_WEBHOOK_SECRET"
"""The variable `WebhookConfig.secret` falls back to.

Read only when a `WebhookConfig` is built, because an account that
receives no webhooks has no secret to give, and `WebhookReceiver` is
what refuses to start without one.
"""

LOOPBACK_ADDRESS = "127.0.0.1"
"""The address a receiver binds unless one is configured.

Reachable from this host alone, so a receiver is private until the
caller says otherwise.
"""

DEFAULT_PORT = 8080
"""The port a receiver binds unless one is configured."""


class WebhookConfig(ConfigModel):
    """
    The local listener for Scrydex webhook deliveries.

    A section of its own because webhooks are opt in: leave
    `ScrydexConfig.webhook` unset and the client receives no events,
    while ``webhook={}`` enables them with every default below.

    Attributes
    ----------
    secret : `SecretStr` | `None`
        The signing secret for webhook deliveries, starting ``whsec_``.
        Falls back to ``SCRYDEX_WEBHOOK_SECRET``, and the fallback is
        read only when this section is built at all. Every delivery is
        verified against it, and starting a receiver without one raises
        `ConfigError` rather than accepting unsigned requests.
    host : `str`
        The address ``client.run()`` binds. Defaults to ``"127.0.0.1"``,
        the loopback address, so the port is reachable from this host
        alone; ``"0.0.0.0"`` is what a container publishing the port
        wants.
    port : `Port`
        The port ``client.run()`` binds. Defaults to 8080. `0` is
        refused: it binds an arbitrary free port that no registered URL
        could point at.
    path : `URLPath`
        The one route that answers deliveries. Anything else gets a 404.
        Defaults to ``"/scrydex"``.
    """

    secret: SecretStr | None = Field(
        default     = None,
        description = (
            "Signing secret for webhook deliveries. Null falls back to "
            "SCRYDEX_WEBHOOK_SECRET."
        ),
    )
    host:   str              = Field(
        default     = LOOPBACK_ADDRESS,
        description = "The address the receiver binds.",
    )
    port:   Port             = Field(
        default     = DEFAULT_PORT,
        description = "The port the receiver binds.",
    )
    path:   URLPath          = Field(
        default     = "/scrydex",
        description = "The one route that answers deliveries.",
    )

    @model_validator(mode="before")
    @classmethod
    def _secret_from_env(cls, data: Any) -> Any:
        """Fill a missing signing secret from the environment or dotenv."""
        if isinstance(data, dict) and data.get("secret") is None:
            secret = get_env_fallback(WEBHOOK_SECRET_ENV)
            if secret is not None:
                data = {**data, "secret": secret}
        return data