from __future__ import annotations
from typing import (
    TYPE_CHECKING,
    cast,
)
from contextlib import suppress

from endpoint.errors import ConfigurationError

from .sent_cookies import fixed_jar

if TYPE_CHECKING:
    from collections.abc import Mapping
    from typing import Any


__all__ = (
    "read_client_options",
)


def read_client_options(
    client:  object,
    kind:    type,
    timeout: float | None,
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
        Seconds a new client waits. `None` is 30.

    Raises
    ------
    `ConfigurationError`
        If `client` is not a `kind`, or comes with a timeout or options.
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

    # A socket refuses a `Fraction` or a `Decimal`, which convert.
    if not isinstance(timeout, (int, float)) and hasattr(
        type(timeout), "__float__",
    ):
        with suppress(TypeError, ValueError, OverflowError):
            timeout = float(cast("Any", timeout))
    return {
        **options,
        "timeout": 30.0 if timeout is None else timeout,
        "cookies": fixed_jar(options.get("cookies")),
    }
