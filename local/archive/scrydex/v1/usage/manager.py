"""The policy layer. docs/reference/usage.md "Enforcement" is its contract.

What it decides, in the order it decides them:

1. Is the account readable at all? If not, nothing is sent.
2. Which plan is this? Derived from the allowance (D-11), unless the caller
   declared one.
3. Does that plan include the endpoint? If not, nothing is sent.
4. Does the cost fit the budget, retries included? If not, nothing is sent.

Steps 3 and 4 are the two refusals a caller catches as ``UsageError``, and
both happen before transmission rather than after. The step the manager
does *not* own is the reservation's arithmetic, which is the limiter's, or
whether a response was worth caching, which is not its business at all.
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from ..cache.config import CacheConfig
from ..config import ScrydexConfig
from ..errors import FeatureUnavailableError, ScrydexError, UsageError
from ..http.client import USAGE_PATH, HTTPClient
from .limiter import CreditLimiter, Reservation
from .models import UsageInfo
from .plans import Feature, Plan
from .tracker import UsageTracker, now

__all__ = ("UsageManager", "SYNC_INTERVAL")

log = logging.getLogger("scrydex.usage")

# How stale a synchronisation may be before the next request refreshes it.
# Chosen, not measured, the way the transport's backoff numbers were: the
# endpoint is documented as lagging thirty minutes, local tracking is the
# authority inside that window, and the read is free. "More often as the
# limit approaches" is in usage.md and is not implemented — see the stage's
# Log.
SYNC_INTERVAL = 300.0


class UsageManager:
    """One per client. Holds the transport, the tracker and the limiter.

    ``__init__`` performs no I/O — synchronisation happens on entering the
    client context or on the first request — so building a client cannot
    raise a network error.
    """

    def __init__(self, config: ScrydexConfig, transport: HTTPClient) -> None:
        self._config = config
        self._transport = transport
        # A bad SCRYDEX_PLAN raises here, where the client is built, rather
        # than on the first request.
        self._declared = Plan.parse(config.plan) if config.plan else None
        self._plan = self._declared
        self._derived: Plan | None = None
        self._info: UsageInfo | None = None
        self._tracker = UsageTracker(_ledger_path(config))
        self._limiter = CreditLimiter(self._tracker)
        # One lock over the synchronisation, so N concurrent first requests
        # read the account once rather than N times.
        self._lock = asyncio.Lock()

    @property
    def plan(self) -> Plan | None:
        """The declared plan, or the derived one, or ``None`` for neither."""
        return self._plan

    @property
    def tracker(self) -> UsageTracker:
        return self._tracker

    @property
    def limit(self) -> int | None:
        """The effective limit: the lower of the allowance and ``max_credits``.

        ``None`` means there is no limit to enforce against — an unknown
        plan with no ``max_credits`` — which is a refusal rather than a
        licence. A custom limit can never raise the plan allowance, which is
        what ``min`` says and a ``max_credits`` validator could not.
        """
        allowance = self._plan.monthly_credits if self._plan is not None else None
        known = [
            value
            for value in (allowance, self._config.max_credits)
            if value is not None
        ]
        return min(known) if known else None

    async def sync(self, *, force: bool = False) -> UsageInfo:
        """Read ``GET /account/v1/usage`` and fold it into the local count.

        The read is free and the cap does not block it, so this works on a
        client every other request is being refused on.
        """
        async with self._lock:
            if not force and self._fresh():
                assert self._info is not None
                return self._info
            try:
                payload = await self._transport.get(USAGE_PATH)
            except ScrydexError as exc:
                if self._info is None:
                    # Fail closed. Blocking a request is recoverable;
                    # unverified spending is not.
                    raise UsageError(
                        "usage could not be verified, so nothing was sent: "
                        f"{exc}"
                    ) from exc
                # A refresh that fails leaves the local ledger in charge,
                # which is what it is for inside the lag window.
                log.warning(
                    "usage synchronisation failed; using the local ledger: %s",
                    exc,
                )
                return self._info
            info = UsageInfo.from_payload(payload)
            await self._absorb(info)
            return info

    async def reserve(
        self,
        *,
        endpoint: str,
        cost: int | None = None,
        feature: Feature | None = None,
    ) -> Reservation:
        """Steps 2 to 4 of usage.md's enforcement list, in that order.

        ``endpoint`` is the resource's own key, ``domain/resource``, which
        is what the report groups by. ``cost`` and ``feature`` are the
        resource's declarations; an unknown cost reserves the highest known
        one.
        """
        await self.sync()
        if (
            feature is not None
            and self._plan is not None
            and not self._plan.has(feature)
        ):
            raise FeatureUnavailableError(
                f"{endpoint} needs {feature.value}, which {self._plan.value} "
                f"does not include; the lowest plan that does is "
                f"{feature.required_plan.value}. Nothing was sent",
                feature=feature,
                plan=self._plan,
                required_plan=feature.required_plan,
            )

        limit = self.limit
        if limit is None:
            raise UsageError(
                "the plan could not be identified from the usage endpoint "
                f"(allowance {self._info.allowance if self._info else 'unknown'} "
                "matches no plan this SDK knows), so there is no budget to "
                "enforce; pass max_credits. Nothing was sent"
            )
        return await self._limiter.reserve(
            endpoint=endpoint,
            cost=cost,
            attempts=1 + self._config.max_retries,
            limit=limit,
            allow_overage=self._config.allow_overage,
        )

    async def reconcile(self, reservation: Reservation) -> None:
        """Settle a reservation against what its attempts actually cost."""
        await self._limiter.reconcile(reservation)
        await self._tracker.save()

    async def usage(self) -> UsageInfo:
        """The account's live figures. Free, and never served from a cache."""
        return await self.sync(force=True)

    def usage_report(self) -> str:
        """The local tracking report. Synchronous: it reads no I/O."""
        return self._tracker.report(self.limit)

    def record_cache_hit(self) -> None:
        self._tracker.record_cache_hit()

    def record_cache_miss(self) -> None:
        self._tracker.record_cache_miss()

    async def close(self) -> None:
        """Idempotent, and does not close the transport it was given."""
        await self._tracker.close()

    async def __aenter__(self) -> UsageManager:
        await self.sync()
        return self

    async def __aexit__(self, *_: object) -> None:
        await self.close()

    def _fresh(self) -> bool:
        last = self._tracker.last_sync
        return (
            self._info is not None
            and last is not None
            and now() - last < SYNC_INTERVAL
        )

    async def _absorb(self, info: UsageInfo) -> None:
        """Identify the plan, adopt the period, and raise the known count."""
        self._info = info
        self._tracker.last_sync = now()
        self._derived = Plan.from_allowance(info.allowance)

        if self._declared is None:
            self._plan = self._derived
            if self._derived is None:
                log.warning(
                    "an allowance of %d matches no plan this SDK knows, so the "
                    "plan is unknown: features are not gated and max_credits is "
                    "required",
                    info.allowance,
                )
        elif self._derived is not None and self._derived is not self._declared:
            # Reported, not resolved. The declared plan stays primary: the
            # identity has never been tested on an account in overage.
            log.warning(
                "the plan argument says %s and the usage endpoint implies %s "
                "(allowance %d); the argument stands",
                self._declared.value,
                self._derived.value,
                info.allowance,
            )

        await self._tracker.begin_period(info.period_key)

        # Drift: the server figure exceeding the local count by more than
        # the outstanding reservations means something outside this runtime
        # is spending credits, which is worth saying rather than absorbing.
        drift = info.total_credits_consumed - (
            self._tracker.consumed + self._tracker.reserved
        )
        if drift > 0:
            self._tracker.drift = drift
            log.warning(
                "the account reports %d credits consumed and this client knows "
                "of %d, %d of them reserved: %d credits were spent outside this "
                "runtime",
                info.total_credits_consumed,
                self._tracker.consumed,
                self._tracker.reserved,
                drift,
            )

        # Monotonic. A server figure below the local count is a stale server
        # figure, not evidence that credits came back.
        self._tracker.consumed = max(
            self._tracker.consumed, info.total_credits_consumed
        )
        await self._tracker.save()


def _ledger_path(config: ScrydexConfig) -> Path | None:
    """The cache database, or ``None`` when the caller disabled the cache.

    ``cache=False`` means no database, and the ledger does not create one
    behind the caller's back. The cost is a documented limitation: with the
    cache off, a restart resumes from the server figure, which may be half
    an hour stale.
    """
    cache = config.cache
    return cache.database_path() if isinstance(cache, CacheConfig) else None
