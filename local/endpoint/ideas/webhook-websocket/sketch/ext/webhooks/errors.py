from __future__ import annotations

from endpoint.errors import EndpointError


__all__ = (
    "SignatureError",
)


class SignatureError(EndpointError):
    """A delivery could not be proved to come from the API.

    Answer it with a 401. The message never holds the secret, the body or
    the expected signature.
    """
