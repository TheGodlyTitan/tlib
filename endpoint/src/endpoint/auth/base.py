from __future__ import annotations
from typing import TYPE_CHECKING, runtime_checkable, Protocol

from endpoint.errors import ConfigurationError

if TYPE_CHECKING:
    from endpoint.messages import Request


__all__ = (
    "check_credential",
    "Auth",
)


def check_credential(owner: str, name: str, value: object) -> None:
    """Raise if a credential would be sent as something other than itself.

    `None`, bytes and a masked secret such as pydantic's `SecretStr` each
    format as text that is not the credential. Anything else is formatted
    with `str`.

    Raises
    ------
    `ConfigurationError`
        If `value` is one of them. The message names its type, never it.
    """
    unsendable = (bytes, bytearray, memoryview)
    if (
        value is None
        or isinstance(value, unsendable)
        or hasattr(value, "get_secret_value")
    ):
        raise ConfigurationError(
            f"{owner} needs its {name} as str, got {type(value).__name__}",
        )


@runtime_checkable
class Auth(Protocol):
    """Applies credentials to a request.

    An SDK may supply any object satisfying this, so a scheme the
    framework does not ship needs no inheritance.
    """

    def apply(self, request: Request) -> Request:
        """Return `request` carrying this scheme's credentials."""
        ...
