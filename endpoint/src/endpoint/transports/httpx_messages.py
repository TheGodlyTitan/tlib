"""Converts requests, responses and errors to and from HTTPX's own."""
from __future__ import annotations
from typing import TYPE_CHECKING
from urllib.parse import urlencode, quote
from contextlib import contextmanager
from traceback import walk_tb
from base64 import b64encode

from endpoint.errors import (
    ConfigurationError,
    RequestValidationError,
    EndpointTimeoutError,
    TransportError,
)
from endpoint.messages import CREDENTIAL_HEADERS, Headers, Response

from .uploads import (
    read_upload_async,
    upload_length,
    read_upload,
)

if TYPE_CHECKING:
    from collections.abc import Iterator
    from typing import Any
    import httpx2
    from endpoint.messages import Request


__all__ = (
    "LONGEST_TIMEOUT",
    "translate_errors",
    "build_response",
    "adds_credential",
    "complete_url",
    "read_elapsed",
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
        headers     = {k.lower(): v for k, v in raw.headers.items()},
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
        headers     = {k.lower(): v for k, v in raw.headers.items()},
        request     = request,
        raw         = raw,
    )


@contextmanager
def translate_errors(request: Request) -> Iterator[None]:
    """Raise the framework's own error for any HTTPX raises inside.

    Raises
    ------
    `EndpointTimeoutError`
        If a network operation timed out.
    `TransportError`
        If the request failed in any other way.
    `RequestValidationError`
        If the URL or a header cannot be sent at all, or, over HTTP/1.1, the
        body does not match a ``Content-Length`` header.

    Notes
    -----
    HTTPX quotes a header it refuses, value included, so neither its text
    nor its exception is passed on for those. Nor for a URL it refuses
    that may hold a password, since it quotes the part it cannot read, nor
    for a malformed response, since it quotes the line, which may hold a
    cookie or a token.
    """
    import httpx2

    wrong_length = (
        f"{request} is not sendable: its body does not match its "
        f"Content-Length header"
    )
    try:
        yield
    except httpx2.TimeoutException as exc:
        raise EndpointTimeoutError(f"{request} timed out") from exc
    except httpx2.LocalProtocolError as exc:
        # HTTP/2 also raises this for a connection that ended, which may pass.
        text = str(exc).lower()
        if is_answer_fault(exc):
            raise TransportError(
                f"{request} failed: the answer is not valid HTTP/2",
            ) from None
        # h2 closes a connection at a bad answer, others still queued on it.
        if text.startswith("invalid input connectioninputs."):
            raise TransportError(
                f"{request} failed: its connection had ended",
            ) from None
        # A refused header's value is quoted, and may hold the same words.
        if "content-length" in text and "illegal" not in text:
            raise RequestValidationError(wrong_length) from None
        # h11 names neither word below, and no attempt could send it.
        if text.startswith("only transfer-encoding"):
            raise RequestValidationError(
                f"{request} is not sendable: its Transfer-Encoding header "
                f"may only be chunked",
            ) from None
        if "header" in text:
            raise RequestValidationError(
                f"{request} is not sendable: a header is not valid HTTP; "
                f"check for a line break in its value",
            ) from None
        raise TransportError(f"{request} failed: it is not valid HTTP") from None
    except UnicodeEncodeError:
        raise RequestValidationError(
            f"{request} is not sendable: a header may hold ASCII only, and a "
            f"query text that UTF-8 can write",
        ) from None
    except ValueError as exc:
        # HTTPX prepares the request a redirect asks for even when told not
        # to follow it, and raises this where the address has no host.
        if "to have an origin" not in str(exc):
            raise
        raise TransportError(
            f"{request} failed: it was redirected to an address that is not "
            f"valid",
        ) from None
    except (httpx2.HTTPError, httpx2.StreamError) as exc:
        # A URL with no scheme has its username quoted as one.
        if isinstance(exc, httpx2.UnsupportedProtocol) and "@" in request.url:
            raise TransportError(
                f"{request} failed: its protocol is not supported",
            ) from None
        # What the server sent is quoted after the colon.
        kind = str(exc).partition(":")[0]
        if kind.lower().startswith(("illegal ", "invalid url in location")):
            raise TransportError(
                f"{request} failed: the server sent an "
                f"{kind[0].lower()}{kind[1:]}",
            ) from None
        raise TransportError(f"{request} failed: {exc}") from exc
    except httpx2.InvalidURL as exc:
        # What it cannot read as a port or a host may be part of a password.
        if "@" in request.url:
            raise RequestValidationError(
                f"{request} is not sendable: its URL is not valid",
            ) from None
        raise RequestValidationError(f"{request} is not sendable: {exc}") from exc
    except Exception as exc:
        # HTTPX lets h11's own through while it writes a body, and h2's while
        # it reads one. Known by module, since neither is always installed.
        library = type(exc).__module__.partition(".")[0]
        if library == "h2":
            raise TransportError(
                f"{request} failed: the answer is not valid HTTP/2",
            ) from None
        if library != "h11":
            raise
        raise RequestValidationError(wrong_length) from None


def is_answer_fault(exc: Exception) -> bool:
    """Return whether h2 refused what the server sent, not the request."""
    # HTTPX raises from HTTPCore's error, which holds h2's. Its context may
    # be an older error, which the caller was handling.
    cause  = exc.__cause__
    source = cause.args[0] if cause and cause.args else None
    if source is None or type(source).__module__.partition(".")[0] != "h2":
        return False
    # h2 has one class for both faults and may quote a header in its text,
    # but reads all a server sends in its `receive_data`.
    return any(
        frame.f_code.co_name == "receive_data"
        for frame, _ in walk_tb(source.__traceback__)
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
        the client's params, cookies and `CREDENTIAL_HEADERS`, keeping only
        those it names.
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
        named = httpx2.URL(complete_url(request)).params
        extra = [
            pair for pair in client.params.multi_items()
            if not is_away and pair[0] not in named
        ]
        whole = httpx2.URL(complete_url(request.with_params(extra)))
        # An empty query and none at all are different URLs.
        query     = whole.query if b"?" in whole.raw_path else None
        built.url = built.url.copy_with(query=query)
    if is_away:
        given = Headers(request.headers)
        for name in CREDENTIAL_HEADERS:
            if name not in given:
                built.headers.pop(name, None)
    return built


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
