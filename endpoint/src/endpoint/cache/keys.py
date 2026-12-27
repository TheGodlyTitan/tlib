from __future__ import annotations
from typing import TYPE_CHECKING
from hashlib import sha256
import json

if TYPE_CHECKING:
    from endpoint.messages import Request


__all__ = (
    "request_key",
)


def request_key(request: Request) -> str:
    """Return the cache key for one request.

    Built from the method, URL, query parameters, headers and body of a
    signed request, so two callers with different credentials never share an
    entry. Neither the order of differently named parameters nor the
    casing of a header name matters. The key is a digest, and holds no
    credential in readable form.

    Notes
    -----
    A header or signature that changes on every call gives every call a
    key of its own, so nothing it stores is reused.
    """
    params  = sorted(request.params, key=lambda pair: pair[0])
    headers = sorted((k.lower(), v) for k, v in request.headers.items())
    # Only a query value of bytes is not text, and JSON has none.
    raw     = json.dumps(
        [request.method, request.url, params, headers],
        default = lambda value: {"bytes": value.hex()},
    )
    digest  = sha256(raw.encode("utf-8"))
    if isinstance(request.content, bytes):
        digest.update(request.content)
    return digest.hexdigest()
