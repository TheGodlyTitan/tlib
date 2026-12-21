"""HTTP transport for the Scrydex API.

Notes
-----
``docs/http.md`` specifies the transport policies.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
import logging

import httpx

from scrydex.errors import (
    AuthenticationError,
    AuthorizationError,
    RateLimitError,
    CreditCapError,
    NotFoundError,
    ServerError,
    APIError,
)
from scrydex.utils import utcnow

from .response import ScrydexResponse
from .utils import (
    canonical_params,
    BACKOFF_CEILING,
    RETRY_STATUSES,
    BACKOFF_BASE,
    error_detail,
    retry_after,
    path_parts,
    USAGE_PATH,
    backoff,
    sleep,
)

if TYPE_CHECKING:
    from typing import Any
    from scrydex.config import ScrydexConfig


__all__ = (
    "ScrydexHTTP",
)


LOG = logging.getLogger(__name__)


class ScrydexHTTP:
    """An authenticated HTTP session with bounded retries.

    Parameters
    ----------
    transport : `httpx.AsyncBaseTransport` | `None`
        `None` uses the default HTTP transport.

    Raises
    ------
    `ConfigError`
        If the configuration carries no API key or no team ID.
    """

    def __init__(
        self,
        config: ScrydexConfig,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._config = config
        self._capped: CreditCapError | None = None
        api_key, team_id = config.credentials()
        raw_url  = config.http.base_url
        base_url = str(raw_url)
        timeout  = config.http.timeout
        self._client = httpx.AsyncClient(
            base_url  = base_url,
            headers   = {
                "X-Api-Key": api_key,
                "X-Team-ID": team_id,
                "Accept":    "application/json",
            },
            timeout   = timeout,
            transport = transport,
        )

    async def get(
        self,
        path:   str,
        params: dict[str, Any] | None = None,
    ) -> ScrydexResponse:
        """Send one request, up to ``1 + max_retries`` times.

        Parameters
        ----------
        path : `str`
            The full API path, such as ``/pokemon/v1/cards/me1-1``.
        params : `dict[str, Any]` | `None`
            Query parameters to send. `None` sends none.

        Returns
        -------
        `ScrydexResponse`
            The first non-error response, carrying the body, the
            canonical query and the moment it arrived.

        Raises
        ------
        `CreditCapError`
            If the account reaches its credit cap. Further calls re-raise
            the stored exception before sending, except for `USAGE_PATH`.
        `RateLimitError`
            If a 429 persists through the retry budget or requests a
            wait longer than `BACKOFF_CEILING`.
        `APIError`
            For other API error statuses, raised as soon as received.
        `httpx.TransportError`
            If a transport failure exhausts the retry budget. The error
            does not establish whether the server received the request.

        Notes
        -----
        ``docs/errors.md`` lists the status mapping.
        """
        if (
            self._capped is not None
            and path.strip("/") != USAGE_PATH.strip("/")
        ):
            raise self._capped

        last: Exception | None = None
        delay = BACKOFF_BASE
        for attempt in range(1 + self._config.http.max_retries):
            if attempt:
                # Wait only when another attempt remains.
                LOG.warning(
                    "GET %s failed on attempt %d (%s); retrying in %.2fs",
                    path,
                    attempt,
                    type(last).__name__,
                    delay,
                )
                await sleep(delay)
            try:
                LOG.debug("GET %s", path)
                response = await self._client.get(path, params=params)
            except httpx.TransportError as exc:
                last  = exc
                delay = backoff(attempt)
            else:
                LOG.debug("GET %s -> %s", path, response.status_code)
                if not response.is_error:
                    return ScrydexResponse(
                        path       = path,
                        params     = canonical_params(params),
                        body       = response.text,
                        fetched_at = utcnow(),
                    )
                try:
                    self._raise_for_status(path, response)
                except CreditCapError as exc:
                    self._capped = exc
                    raise
                except APIError as exc:
                    if response.status_code not in RETRY_STATUSES:
                        raise
                    wait = retry_after(response.headers.get("Retry-After"))
                    if wait is not None and wait > BACKOFF_CEILING:
                        raise
                    last  = exc
                    delay = wait if wait is not None else backoff(attempt)

        assert last is not None  # the loop runs at least once
        raise last

    def _raise_for_status(self, path: str, response: httpx.Response) -> None:
        """Raise the exception this response's status maps to.

        Raises
        ------
        `AuthenticationError`
            On 401.
        `NotFoundError`
            On 404.
        `CreditCapError`
            On a 403 whose reason code is ``CREDIT_CAP_HIT``.
        `AuthorizationError`
            On any other 403.
        `RateLimitError`
            On 429.
        `ServerError`
            On any 5xx.
        `APIError`
            On any other error status, carrying the status itself.
        """
        status = response.status_code
        message, code = error_detail(response)

        if status == 401:
            raise AuthenticationError(path, message)
        if status == 404:
            raise NotFoundError(*path_parts(path))
        if status == 403:
            error = (
                CreditCapError
                if code == "CREDIT_CAP_HIT"
                else AuthorizationError
            )
            raise error(path, message, code)
        if status == 429:
            raise RateLimitError(
                path,
                message,
                retry_after(response.headers.get("Retry-After")),
            )
        if status >= 500:
            raise ServerError(path, status, message)
        raise APIError(f"GET {path} -> {status}: {message}", status)

    async def aclose(self) -> None:
        """Close the underlying httpx session."""
        await self._client.aclose()
