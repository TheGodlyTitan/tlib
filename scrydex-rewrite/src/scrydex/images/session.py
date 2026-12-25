"""The session with the image host, which carries no credentials."""
from __future__ import annotations
from typing import TYPE_CHECKING, ClassVar
from urllib.parse import urlsplit

from endpoint import (
    HTTPStatusError,
    TransportError,
    EndpointError,
    AsyncStream,
    AsyncClient,
)

from scrydex.errors import (
    ConnectionFailedError,
    LibraryError,
    ImageError,
)

from .url import IMAGE_SCHEME, IMAGE_HOST

if TYPE_CHECKING:
    from endpoint import AsyncTransport, Request, Runtime


__all__ = (
    "MAX_IMAGE_BYTES",
    "MAX_REDIRECTS",
    "ImageSession",
)


MAX_IMAGE_BYTES = 32 * 1024 * 1024
"""The largest image accepted, which bounds what a download holds."""

MAX_REDIRECTS = 20
"""Redirects followed within the image host."""


class ImageSession(AsyncClient):
    """Fetches images, never leaving the image host.

    Parameters
    ----------
    timeout : `float`
        Seconds to wait for one image.
    transport : `AsyncTransport` | `None`
        What sends the requests. `None` uses Endpoint's own.
    """

    HOST:          ClassVar[str]            = f"{IMAGE_SCHEME}://{IMAGE_HOST}"
    HEADERS:       ClassVar[dict[str, str]] = {"Accept": "image/*"}
    MAX_REDIRECTS: ClassVar[int]            = MAX_REDIRECTS

    def __init__(
        self,
        timeout:   float,
        *,
        transport: AsyncTransport | None = None,
    ) -> None:
        super().__init__(
            timeout    = timeout,
            transport  = transport,
            on_request = check_hop,
        )

    def require_runtime(self) -> Runtime:
        """Return the runtime.

        Raises
        ------
        `LibraryError`
            If the session is closed.
        """
        if self.closed:
            raise LibraryError("the image client is closed; build a new one")
        return super().require_runtime()

    async def fetch(self, url: str) -> bytes:
        """Return the body of one image.

        Raises
        ------
        `ImageError`
            If the host answers with a failure, with something that is not
            an image or is over `MAX_IMAGE_BYTES`, or redirects elsewhere.
        `ConnectionFailedError`
            If the connection is lost before the whole image arrives.
        `LibraryError`
            If the session is closed.
        """
        try:
            async with await self.follow(url, AsyncStream) as stream:
                return await read_image(stream, url)
        except ImageError as exc:
            # A refused hop names its target, and callers know their own URL.
            raise ImageError(str(exc), url=url, status_code=exc.status_code) from None
        except HTTPStatusError as exc:
            raise ImageError(
                f"image host answered {exc.status_code} for {url}",
                url=url,
                status_code=exc.status_code,
            ) from exc
        except TransportError as exc:
            raise ConnectionFailedError(urlsplit(url).path, str(exc)) from exc
        except EndpointError as exc:
            raise ImageError(f"could not fetch {url}: {exc}", url=url) from exc


def check_hop(request: Request) -> None:
    """Refuse a request leaving the image host, before it is sent.

    Runs for the first request and for every redirect.

    Raises
    ------
    `ImageError`
        If the scheme or the host is another.
    """
    parts = urlsplit(request.url)
    if parts.scheme != IMAGE_SCHEME or parts.hostname != IMAGE_HOST:
        raise ImageError(
            f"refused a redirect to {parts.scheme}://{parts.hostname}",
            url=request.url,
        )


async def read_image(stream: AsyncStream, url: str) -> bytes:
    """Return a stream's body, giving up once it passes `MAX_IMAGE_BYTES`.

    Raises
    ------
    `ImageError`
        If the answer is not a 200 carrying an image within the cap.
    """
    status = stream.response.status_code
    kind   = stream.response.media_type or ""
    if status != 200:
        raise ImageError(
            f"image host answered {status} for {url}",
            url=url,
            status_code=status,
        )
    if not kind.startswith("image/"):
        raise ImageError(
            f"image host answered {kind or "(no content type)"} for {url}, "
            f"which is not an image",
            url=url,
            status_code=status,
        )

    body = bytearray()
    async for chunk in stream:
        if len(body) + len(chunk) > MAX_IMAGE_BYTES:
            raise ImageError(
                f"image is over {MAX_IMAGE_BYTES} bytes: {url}",
                url=url,
                status_code=status,
            )
        body += chunk
    return bytes(body)
