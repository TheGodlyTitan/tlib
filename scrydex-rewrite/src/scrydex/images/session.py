"""The session with the image host, which carries no credentials."""
from __future__ import annotations
from typing import TYPE_CHECKING, ClassVar
from urllib.parse import urlsplit
import asyncio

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

from .transport import ImageTransport
from .url import check_origin, IMAGE_SCHEME, IMAGE_HOST

if TYPE_CHECKING:
    from typing import Any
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
        Seconds one image may take, redirects and body included.
    transport : `AsyncTransport` | `None`
        What sends the requests, and is left open for the caller to close.
        `None` uses Endpoint's own.
    """

    HOST:          ClassVar[str]            = f"{IMAGE_SCHEME}://{IMAGE_HOST}"
    HEADERS:       ClassVar[dict[str, str]] = {
        "Accept":          "image/*",
        # HTTPX inflates a whole network chunk before its size can be read.
        "Accept-Encoding": "identity",
    }
    MAX_REDIRECTS: ClassVar[int]            = MAX_REDIRECTS

    def __init__(
        self,
        timeout:   float,
        *,
        transport: AsyncTransport | None = None,
    ) -> None:
        # Set first: `check_transport` runs inside the call below.
        self._timeout = timeout
        self._owned   = transport is None
        super().__init__(
            timeout    = timeout,
            transport  = transport,
            on_request = self.check_hop,
        )

    def check_transport(self, transport: Any) -> ImageTransport:
        """Return `transport` wrapped, so no failed body is read.

        Raises
        ------
        `ConfigurationError`
            If its `send` is not a coroutine function.
        """
        # GAP-14: Endpoint reads a rejected stream to its end, however long.
        return ImageTransport(super().check_transport(transport), self._owned)

    def check_hop(self, request: Request) -> None:
        """Refuse a request leaving the image host, before it is sent.

        Runs for the first request and for every redirect.

        Raises
        ------
        `ImageError`
            If `check_origin` refuses the URL.
        `LibraryError`
            If the session was closed since the last hop.
        """
        self.require_runtime()
        try:
            check_origin(request.url)
        except ImageError as exc:
            raise ImageError(
                f"refused a redirect: {exc}", url=request.url,
            ) from None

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
            an image, is empty, compressed or over `MAX_IMAGE_BYTES`, or
            redirects elsewhere.
        `ConnectionFailedError`
            If the connection is lost, or the timeout passes, before the
            whole image arrives.
        `LibraryError`
            If the session is closed, before or during the download.
        """
        try:
            async with asyncio.timeout(self._timeout):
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
            # Closing the session cuts the connection.
            self.require_runtime()
            raise ConnectionFailedError(urlsplit(url).path, str(exc)) from exc
        except TimeoutError as exc:
            raise ConnectionFailedError(
                urlsplit(url).path,
                f"the image did not arrive within {self._timeout} seconds",
            ) from exc
        except EndpointError as exc:
            raise ImageError(f"could not fetch {url}: {exc}", url=url) from exc


async def read_image(stream: AsyncStream, url: str) -> bytes:
    """Return a stream's body, giving up once it passes `MAX_IMAGE_BYTES`.

    Raises
    ------
    `ImageError`
        If the answer is not a 200 carrying an uncompressed image that has
        any bytes and is within the cap.
    """
    status  = stream.response.status_code
    kind    = stream.response.media_type or ""
    packing = stream.response.headers.get("content-encoding", "").strip().lower()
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

    # Reading any of it would inflate it.
    if packing not in ("", "identity"):
        raise ImageError(
            f"image host answered with a {packing} body, which was not "
            f"asked for: {url}",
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
    if not body:
        raise ImageError(
            f"image host answered {status} with an empty body for {url}",
            url=url,
            status_code=status,
        )
    return bytes(body)
