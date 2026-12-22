"""Atomic reservations. The one module that exists because of concurrency.

Two credits remaining, two concurrent requests, both checking the balance
independently: both see two and both proceed. That is the failure this
module prevents, and the whole of the prevention is that the check and the
reservation happen inside one critical section.

The limiter holds no policy. What the limit is, and whether the plan
includes the endpoint, are the manager's questions — this module is handed
a number and a cost and answers whether they fit.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field

from ..errors import UsageLimitError
from .tracker import UsageTracker

__all__ = ("Reservation", "CreditLimiter", "UNKNOWN_COST")

# usage.md "Credit costs": an unknown cost defaults to the highest known
# cost, not to one. Over-reserving delays a request; under-reserving bills
# for it.
UNKNOWN_COST = 5


@dataclass
class Reservation:
    """Credits held against one call, until the attempts are counted.

    ``attempts`` is the budget — ``1 + max_retries`` — and the reservation
    is ``cost × attempts``, because a retry is a real request and a failed
    request bills. What was actually spent is counted on the way back, one
    attempt at a time, by the transport that made them.
    """

    endpoint: str
    cost: int
    attempts: int
    made: int = 0
    spent: int = 0
    settled: bool = False
    _tracker: UsageTracker | None = field(default=None, repr=False)

    @property
    def held(self) -> int:
        return self.cost * self.attempts

    def record_attempt(
        self, path: str, status_code: int | None, seconds: float
    ) -> None:
        """One attempt left the process. Called by the transport, once each.

        Every attempt is treated as billed. 4xx is measured to bill; whether
        5xx and timeouts do is open, and the default until it is answered is
        the expensive one, because failing closed is cheaper than failing
        cheap. A capped rejection is in fact free and is counted anyway —
        the transport latches after the first one, so the overcount is one
        credit on a client that is already finished.
        """
        self.made += 1
        self.spent = min(self.spent + self.cost, self.held)
        if self._tracker is not None:
            self._tracker.record_request(self.endpoint, status_code, seconds)


class CreditLimiter:
    """One lock over one tracker. Reservations are atomic within it.

    Within *this* runtime, which is the documented reach of the protection:
    another process using the same credentials spends credits no lock here
    can see.
    """

    def __init__(self, tracker: UsageTracker) -> None:
        self._tracker = tracker
        self._lock = asyncio.Lock()

    async def reserve(
        self,
        *,
        endpoint: str,
        cost: int | None,
        attempts: int,
        limit: int,
        allow_overage: bool = False,
    ) -> Reservation:
        """Hold ``cost × attempts`` credits, or raise ``UsageLimitError``.

        The raise carries the enforcement decision rather than a message: a
        caller who cannot see why they were blocked will disable the
        protection.
        """
        unit = UNKNOWN_COST if cost is None else cost
        reservation = Reservation(
            endpoint=endpoint, cost=unit, attempts=attempts, _tracker=self._tracker
        )
        async with self._lock:
            available = limit - self._tracker.consumed - self._tracker.reserved
            if reservation.held > available and not allow_overage:
                raise UsageLimitError(
                    f"{endpoint} needs {reservation.held} credits "
                    f"({unit} × {attempts} attempts) and {available} are available; "
                    "nothing was sent",
                    limit=limit,
                    consumed=self._tracker.consumed,
                    available=available,
                    cost=reservation.held,
                )
            self._tracker.reserved += reservation.held
        return reservation

    async def reconcile(self, reservation: Reservation) -> None:
        """Release the hold and consume what the attempts actually cost.

        A reservation whose request was never sent costs nothing. One that
        succeeded on the first of four attempts returns the other three. One
        that failed four times costs four times, because a failed request is
        not refunded.

        Reconciling twice would release the hold twice, so the second call
        does nothing rather than hand back credits that were never held.
        """
        async with self._lock:
            if reservation.settled:
                return
            reservation.settled = True
            self._tracker.reserved -= reservation.held
            self._tracker.consumed += reservation.spent
