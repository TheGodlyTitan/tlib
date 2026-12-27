"""Turns what HTTPX raises into the framework's own errors."""
from __future__ import annotations
from typing import TYPE_CHECKING
from contextlib import contextmanager
from traceback import walk_tb

from endpoint.errors import (
    RequestValidationError,
    ResponseDecodingError,
    EndpointTimeoutError,
    TransportError,
)

if TYPE_CHECKING:
    from collections.abc import Iterator
    from endpoint.errors import EndpointError
    from endpoint.messages import Request


__all__ = (
    "translate_errors",
    "is_answer_fault",
    "is_status_fault",
    "refused_error",
    "wrong_length",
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
    `ResponseDecodingError`
        If the body is not compressed as its ``Content-Encoding`` says.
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

    try:
        yield
    except httpx2.TimeoutException as exc:
        raise EndpointTimeoutError(f"{request} timed out") from exc
    except httpx2.LocalProtocolError as exc:
        raise refused_error(request, exc) from None
    except UnicodeEncodeError:
        raise RequestValidationError(
            f"{request} is not sendable: a header may hold ASCII only, and a "
            f"query text that UTF-8 can write",
        ) from None
    except ValueError as exc:
        if is_status_fault(exc):
            raise TransportError(
                f"{request} failed: the answer is not valid HTTP/2",
            ) from None
        # HTTPX prepares the request a redirect asks for even when told not
        # to follow it, and raises this where the address has no host.
        if "to have an origin" not in str(exc):
            raise
        raise TransportError(
            f"{request} failed: it was redirected to an address that is not "
            f"valid",
        ) from None
    except httpx2.DecodingError as exc:
        # All of it arrived, so another attempt would only ask again.
        raise ResponseDecodingError(
            f"{request} was answered with a body that does not match its "
            f"Content-Encoding: {exc}",
        ) from exc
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
        raise wrong_length(request) from None


def refused_error(request: Request, exc: Exception) -> EndpointError:
    """Return the error for a request HTTPX calls a protocol violation.

    HTTP/2 also calls a connection that ended one, which may pass, so that
    is a `TransportError`. So is an answer h2 could not read.

    Parameters
    ----------
    exc
        An ``httpx2.LocalProtocolError``. Its text is never repeated, as it
        may quote a header's value.
    """
    text = str(exc).lower()
    if is_answer_fault(exc):
        return TransportError(
            f"{request} failed: the answer is not valid HTTP/2",
        )
    # h2 closes a connection at a bad answer, others still queued on it.
    if text.startswith("invalid input connectioninputs."):
        return TransportError(
            f"{request} failed: its connection had ended",
        )
    # A refused header's value is quoted, and may hold the same words.
    if "content-length" in text and "illegal" not in text:
        return wrong_length(request)
    # h11 names neither word below, and no attempt could send it.
    if text.startswith("only transfer-encoding"):
        return RequestValidationError(
            f"{request} is not sendable: its Transfer-Encoding header "
            f"may only be chunked",
        )
    if "header" in text:
        return RequestValidationError(
            f"{request} is not sendable: a header is not valid HTTP; "
            f"check for a line break in its value",
        )
    return TransportError(f"{request} failed: it is not valid HTTP")


def wrong_length(request: Request) -> RequestValidationError:
    """Return the error for a body its ``Content-Length`` does not match."""
    return RequestValidationError(
        f"{request} is not sendable: its body does not match its "
        f"Content-Length header",
    )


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


def is_status_fault(exc: ValueError) -> bool:
    """Return whether HTTPCore could not read an HTTP/2 status as a number."""
    *_, (frame, _) = walk_tb(exc.__traceback__)
    return (
        frame.f_code.co_name == "_receive_response"
        and frame.f_globals.get("__name__", "").startswith("httpcore2.")
    )
