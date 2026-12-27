"""Converts requests and responses to and from HTTPX's own."""
from __future__ import annotations
from typing import TYPE_CHECKING
from urllib.parse import urlencode, quote
from base64 import b64encode

from endpoint.errors import ConfigurationError
from endpoint.messages import CREDENTIAL_HEADERS, Headers, Response

from .uploads import (
    read_upload_async,
    upload_length,
    read_upload,
)

if TYPE_CHECKING:
    from collections.abc import Sequence
    from typing import Any
    import httpx2
    from endpoint.messages import Request


__all__ = (
    "LONGEST_TIMEOUT",
    "build_response",
    "adds_credential",
    "complete_url",
    "read_elapsed",
    "merge_query",
    "send_kwargs",
    "choose_auth",
    "build_call",
    "build_head",
    "check_open",
)


LONGEST_TIMEOUT = 2_147_483
"""Seconds, almost 25 days. A Windows socket holds 2**31 milliseconds."""


def check_open(client: httpx2.Client | httpx2.AsyncClient) -> None:
    """Raise if a client can no longer send.

    Raises
    ------
    `ConfigurationError`
        If it was closed, as an application may close one it lent.
    """
    if client.is_closed:
        raise ConfigurationError("the transport's HTTPX client is closed")


def build_response(raw: httpx2.Response, request: Request) -> Response:
    """Return one framework response built from an HTTPX response."""
    return Response(
        status_code = raw.status_code,
        headers     = raw.headers,
        content     = raw.content,
        request     = request,
        raw         = raw,
        elapsed     = read_elapsed(raw),
        cacheable   = not adds_credential(raw, request),
    )


def adds_credential(raw: httpx2.Response, request: Request) -> bool:
    """Return whether HTTPX sent a credential `request` does not name.

    Only `CREDENTIAL_HEADERS` count. Read from what was sent, so it covers a
    cookie the client kept, its ``auth``, a header set on it, and one an
    event hook added.
    """
    import httpx2

    # HTTPX joins two spellings of one name, so both sides are read alike.
    own  = httpx2.Headers(dict(request.headers))
    sent = raw.request.headers
    added = {
        name for name in CREDENTIAL_HEADERS
        if name in sent and sent[name] != own.get(name)
    }
    url = raw.request.url
    if "authorization" in added and url.userinfo:
        # HTTPX signs with a login in the URL, which `request` names.
        pair  = f"{url.username}:{url.password}".encode()
        login = b64encode(pair).decode("ascii")
        if sent["authorization"] == f"Basic {login}":
            added.remove("authorization")
    return bool(added)


def read_elapsed(raw: httpx2.Response) -> float | None:
    """Return the seconds a response took, or `None` if HTTPX has no time.

    HTTPX raises for one still open, and for one built already read, as
    its own ``MockTransport`` may answer with.
    """
    try:
        return raw.elapsed.total_seconds()
    except RuntimeError:
        return None


def build_head(raw: httpx2.Response, request: Request) -> Response:
    """Return the framework response of a stream, its body unread."""
    return Response(
        status_code = raw.status_code,
        headers     = raw.headers,
        request     = request,
        raw         = raw,
    )


def complete_url(request: Request) -> str:
    """Return the request's URL with its parameters encoded into it.

    Encoded here because HTTPX releases disagree on a value that already
    holds a percent sign, and some send it as a different value.
    """
    if not request.params:
        return request.url
    url    = request.url.partition("#")[0]
    joiner = "&" if "?" in url else "?"
    query  = urlencode(request.params, quote_via=quote)
    return f"{url}{joiner}{query}"


def send_kwargs(request: Request) -> dict[str, Any]:
    """Return the keyword arguments one request becomes for HTTPX."""
    kwargs: dict[str, Any] = {
        "method":  request.method,
        "url":     complete_url(request),
        "headers": dict(request.headers),
    }

    if request.content is not None:
        kwargs["content"] = request.content
    if request.files is not None:
        kwargs["files"] = list(request.files)
    if request.timeout is not None:
        # HTTPX writes no limit as `None`, and a socket refuses infinity.
        is_endless        = request.timeout > LONGEST_TIMEOUT
        kwargs["timeout"] = None if is_endless else request.timeout

    return kwargs


def build_call(
    client:  httpx2.Client | httpx2.AsyncClient,
    request: Request,
    owned:   bool = False,
) -> httpx2.Request:
    """Return the HTTPX request for `request`, the client's params added.

    HTTPX replaces a URL's own query where the client has params, and the
    call's parameters are in the URL. A client parameter the call also
    names gives way to it.

    Parameters
    ----------
    owned
        Whether Endpoint made `client`. A foreign request then goes without
        the client's params, cookies, ``Host`` and `CREDENTIAL_HEADERS`,
        keeping only those it names.
    """
    import httpx2

    kwargs = send_kwargs(request)
    if not isinstance(request.content, (bytes, type(None))):
        is_async = isinstance(client, httpx2.AsyncClient)
        read     = read_upload_async if is_async else read_upload

        kwargs["content"] = read(request)
        # HTTPX cannot measure what it is given, and sends it in chunks then.
        size  = upload_length(request.content)
        given = Headers(request.headers)
        if (size is not None and "content-length" not in given
                and "transfer-encoding" not in given):
            kwargs["headers"]["Content-Length"] = str(size)

    built   = client.build_request(**kwargs)
    is_away = owned and request.is_foreign
    if client.params:
        added     = () if is_away else client.params.multi_items()
        built.url = built.url.copy_with(query=merge_query(request, added))
    if is_away:
        given = Headers(request.headers)
        for name in CREDENTIAL_HEADERS:
            if name not in given:
                built.headers.pop(name, None)
        # Named by the client for its own server. HTTPX needs one here.
        if "host" in client.headers and "host" not in given:
            built.headers["Host"] = built.url.netloc.decode("ascii")
    return built


def merge_query(
    request: Request,
    added:   Sequence[tuple[str, str]],
) -> bytes | None:
    """Return the query of `request` with a client's parameters after its own.

    One the request also names is left out. `None` is no query at all, which
    is another URL than one with an empty query.
    """
    import httpx2

    named = httpx2.URL(complete_url(request)).params
    extra = [pair for pair in added if pair[0] not in named]
    whole = httpx2.URL(complete_url(request.with_params(extra)))
    return whole.query if b"?" in whole.raw_path else None


def choose_auth(request: Request, owned: bool) -> Any:
    """Return the ``auth=`` HTTPX sends with: the client's own, or none.

    With none, HTTPX still signs with a login in the URL.

    Parameters
    ----------
    owned
        Whether Endpoint made the client. A foreign request then goes
        without the client's ``auth``.
    """
    import httpx2

    return None if owned and request.is_foreign else httpx2.USE_CLIENT_DEFAULT
