"""The one transport. docs/reference/http.md is its specification.

Every policy that applies to every request lives here: credentials,
timeouts, bounded retries, rate-limit backoff, and the translation of a
response into either a payload or a :class:`~scrydex.errors.ScrydexError`.

What does *not* live here is the decision whether to send at all — the cache
and the usage manager answer that before the transport is reached.
"""

from __future__ import annotations

import asyncio
import datetime
import email.utils
import logging
import random
import time
from typing import Any, Protocol

import httpx

from .. import errors
from ..config import ScrydexConfig

__all__ = ("HTTPClient", "USAGE_PATH")

log = logging.getLogger("scrydex.http")

# The account endpoint. It costs no credit, and measured 2026-11-11 the
# account credit cap does not block it — which is why the latch below lets
# it through: enforcement has to be able to read the account while every
# other request is being refused. See usage.md.
USAGE_PATH = "/account/v1/usage"

# http.md's retry table gives no numbers, so these are chosen here and
# recorded there. One expression, so changing them is one line.
BACKOFF_BASE = 0.5
BACKOFF_CEILING = 8.0

# Exactly http.md's retry table, read literally: any other 5xx raises on the
# first attempt. Every status measured to bill is a 4xx, and no 4xx but 429
# is here.
RETRY_STATUSES = frozenset({429, 500, 502, 503, 504})

# A module-level reference so a test can replace it. The suite must not sleep.
sleep = asyncio.sleep

class AttemptReporter(Protocol):
    """What the transport reports an attempt to. The usage stratum's
    ``Reservation`` is the implementation.

    Stated as a protocol rather than imported: ``usage/`` is above ``http/``
    in the strata, so the transport may not import it. The instrumentation
    row of http.md is this one method, and the transport never asks whether
    a request should happen — it reports the ones it made.
    """

    def record_attempt(
        self, path: str, status_code: int | None, seconds: float
    ) -> None: ...


_STATUS: dict[int, type[errors.APIError]] = {
    401: errors.AuthenticationError,
    403: errors.AuthorizationError,
    404: errors.NotFoundError,
    429: errors.RateLimitError,
}


class HTTPClient:
    """One ``httpx.AsyncClient``, built in ``__init__`` without I/O.

    Takes a resolved :class:`~scrydex.config.ScrydexConfig` rather than
    discrete arguments: ``config.py`` already declares every default the
    transport needs, and a second set of them could not be kept in
    agreement. It does not re-check the credentials either — the config's
    own validator rejects an empty one with a ``ConfigError``.

    ``transport`` is for tests, so a scripted transport can be injected
    without patching ``httpx``.
    """

    def __init__(
        self,
        config: ScrydexConfig,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._config = config
        self._closed = False
        self._capped: errors.CreditCapError | None = None
        self._client = httpx.AsyncClient(
            base_url=config.base_url,
            timeout=config.timeout,
            headers={
                "X-Api-Key": config.api_key,
                "X-Team-ID": config.team_id,
                "Accept": "application/json",
            },
            transport=transport,
        )

    async def get(
        self,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        reservation: AttemptReporter | None = None,
    ) -> Any:
        """The decoded body, whole, or the exception the answer maps to.

        ``_cache_metadata`` is left in place: it is a field the account paid
        for, and the layer that validates is the one that strips it.

        ``reservation`` is the usage manager's, held open by the caller that
        reserved the credits; every attempt is reported to it exactly once.
        The transport does not create it, does not consult it, and does not
        decide whether the request should happen.
        """
        if self._closed:
            raise errors.HTTPError(f"GET {path}: the transport is closed")
        if self._capped is not None and path.strip("/") != USAGE_PATH.strip("/"):
            raise self._capped

        last: errors.ScrydexError | None = None
        # range, never while: one get() costs at most 1 + max_retries
        # credits arithmetically rather than by convention.
        for attempt in range(1 + self._config.max_retries):
            delay = BACKOFF_BASE
            try:
                response = await self._attempt(path, params, reservation)
            except errors.HTTPError as exc:  # TimeoutError included
                last = exc
                delay = _backoff(attempt)
            else:
                if response.is_success:
                    return self._decode(path, response)
                try:
                    self._raise_for_status(path, response)
                except errors.CreditCapError as exc:
                    # usage.md: the cap is reached, not exceeded momentarily.
                    # Latch, so no later call on this instance sends either.
                    self._capped = exc
                    raise
                except errors.APIError as exc:
                    if response.status_code not in RETRY_STATUSES:
                        raise
                    # Retry-After governs the 429 row and only that row;
                    # http.md gives the 5xx rows plain backoff.
                    after = (
                        _retry_after(response.headers.get("Retry-After"))
                        if response.status_code == 429
                        else None
                    )
                    if after is not None and after > BACKOFF_CEILING:
                        # Do not block a caller for an hour on a header.
                        raise
                    last = exc
                    delay = after if after is not None else _backoff(attempt)

            if attempt == self._config.max_retries:
                break
            log.warning(
                "GET %s failed on attempt %d (%s); retrying in %.2fs — "
                "a retry may cost a credit",
                path,
                attempt + 1,
                type(last).__name__,
                delay,
            )
            await sleep(delay)

        assert last is not None  # the loop runs at least once
        raise last

    async def _attempt(
        self,
        path: str,
        params: dict[str, Any] | None,
        reservation: AttemptReporter | None = None,
    ) -> httpx.Response:
        """One request, resolved in one place.

        The reservation is reported to here, because this is the only
        coroutine every attempt passes through exactly once, success or
        failure, and the attempt count is the billing-relevant number. A
        transport failure is reported with no status: the request left the
        process, and whether it arrived is exactly what nobody knows.
        """
        log.debug("GET %s", path)
        started = time.perf_counter()
        try:
            response = await self._client.get(path, params=params)
        except httpx.TimeoutException as exc:
            self._report(reservation, path, None, started)
            raise errors.TimeoutError(
                f"GET {path}: no answer within {self._config.timeout}s",
                cause=exc,
            ) from exc
        except httpx.TransportError as exc:
            self._report(reservation, path, None, started)
            raise errors.HTTPError(f"GET {path}: {exc}", cause=exc) from exc
        self._report(reservation, path, response.status_code, started)
        return response

    @staticmethod
    def _report(
        reservation: AttemptReporter | None,
        path: str,
        status_code: int | None,
        started: float,
    ) -> None:
        if reservation is not None:
            reservation.record_attempt(path, status_code, time.perf_counter() - started)

    def _decode(self, path: str, response: httpx.Response) -> Any:
        try:
            return response.json()
        except ValueError as exc:
            # The request completed, so this is the API answering badly.
            raise errors.APIError(
                f"GET {path}: {response.status_code} with a body that is not JSON",
                status_code=response.status_code,
            ) from exc

    def _raise_for_status(self, path: str, response: httpx.Response) -> None:
        """http.md's table. The cap is checked ahead of the plain 403."""
        status = response.status_code
        cause: ValueError | None = None
        try:
            message, code = _error_detail(response.json())
        except ValueError as exc:
            message, code = None, None
            cause = exc

        # The path is safe to print: this API authenticates by header, and
        # no recorded probe response carries a credential in its URL.
        detail = f"GET {path}: {status}"
        if message:
            detail = f"{detail} {message}"

        if status == 403 and code == "CREDIT_CAP_HIT":
            raise errors.CreditCapError(
                f"{detail} — the credit cap is a Scrydex account setting "
                "rather than an SDK limit; clear it and build a new client",
                status_code=status,
            ) from cause

        exception = _STATUS.get(status) or (
            errors.ServerError if status >= 500 else errors.APIError
        )
        raise exception(detail, status_code=status) from cause

    async def close(self) -> None:
        """Idempotent. A request afterwards raises rather than reopening."""
        if self._closed:
            return
        self._closed = True
        await self._client.aclose()

    async def __aenter__(self) -> HTTPClient:
        return self

    async def __aexit__(self, *_: object) -> None:
        await self.close()


def _error_detail(body: object) -> tuple[str | None, str | None]:
    """``(message, code)`` for either shape http.md records, or neither.

    The one function here that must not raise: an exception thrown while
    reporting an exception is the worst available outcome. So it takes
    ``object``, branches on ``isinstance``, and needs no key to be present.
    """
    if isinstance(body, dict):
        error = body.get("error")
        if isinstance(error, str):
            return error, None
        if isinstance(error, dict):
            message = error.get("message")
            code = error.get("code")
            return (
                message if isinstance(message, str) else None,
                code if isinstance(code, str) else None,
            )
    return None, None


def _backoff(attempt: int) -> float:
    """Exponential, capped, with full jitter."""
    return random.uniform(0.0, min(BACKOFF_BASE * 2**attempt, BACKOFF_CEILING))


def _retry_after(raw: str | None) -> float | None:
    """Seconds or an HTTP-date. An unparseable header counts as absent.

    Neither a 429 nor a ``Retry-After`` has ever been observed from this
    API, so both legal forms are parsed from the specification alone.
    """
    if raw is None:
        return None
    try:
        return max(0.0, float(raw))
    except ValueError:
        pass
    try:
        when = email.utils.parsedate_to_datetime(raw)
    except (TypeError, ValueError):
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=datetime.timezone.utc)
    now = datetime.datetime.now(datetime.timezone.utc)
    return max(0.0, (when - now).total_seconds())
