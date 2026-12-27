from __future__ import annotations
from typing import TYPE_CHECKING

from endpoint.errors import ConfigurationError
from endpoint.messages import read_seconds, show_seconds

from .httpx_messages import LONGEST_TIMEOUT
from .sent_cookies import fixed_jar

if TYPE_CHECKING:
    from collections.abc import Mapping
    from typing import Any
    import httpx2


__all__ = (
    "read_client_options",
    "ClientTimeout",
)


type ClientTimeout = (
    float
    | httpx2.Timeout
    | tuple[float | None, float | None, float | None, float | None]
    | None
)
"""Seconds, or HTTPX's own four: connecting, reading, writing, the pool."""


def read_client_options(
    client:  object,
    kind:    type,
    timeout: ClientTimeout,
    options: Mapping[str, Any],
) -> dict[str, Any]:
    """Return the keyword arguments a transport makes its HTTPX client with.

    Parameters
    ----------
    client
        The client the transport was lent. `None` where it makes its own,
        and nothing is returned for any other.
    kind
        The HTTPX class `client` must be an instance of.
    timeout
        Seconds a new client waits. `None` is 30, and infinity no limit.

    Raises
    ------
    `ConfigurationError`
        If `client` is not a `kind`, or comes with a timeout or options, or
        `timeout` is a number that is zero, negative or NaN.
    """
    if client is not None:
        given = type(client)
        if not isinstance(client, kind):
            raise ConfigurationError(
                f"{given.__module__}.{given.__qualname__} is not an "
                f"httpx2.{kind.__name__}; its errors and log would bypass "
                f"Endpoint",
            )
        named = {*options, *(() if timeout is None else ("timeout",))}
        if named:
            listed = ", ".join(sorted(named))
            raise ConfigurationError(
                f"a client was given with {listed}, which "
                f"only a new client takes; set them on the client itself",
            )
        return {}

    waits: Any = 30.0 if timeout is None else timeout
    # HTTPX reads its own `Timeout` and a tuple, which are not numbers.
    if hasattr(type(waits), "__float__") or hasattr(type(waits), "__index__"):
        seconds = read_seconds(waits)
        if not seconds > 0:
            raise ConfigurationError(
                f"timeout= must be a positive number of seconds, got "
                f"{show_seconds(waits, seconds)}",
            )
        # HTTPX writes no limit as `None`, and a socket refuses infinity.
        waits = None if seconds > LONGEST_TIMEOUT else seconds
    return {
        **options,
        "timeout": waits,
        "cookies": fixed_jar(options.get("cookies")),
    }
