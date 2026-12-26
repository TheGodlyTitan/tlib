from __future__ import annotations
from typing import TYPE_CHECKING, cast
from contextvars import ContextVar
from functools import partial
from inspect import iscoroutine
import threading

from endpoint.errors import ConfigurationError

if TYPE_CHECKING:
    from typing import Any
    from endpoint.auth import RenewableAuth
    from endpoint.messages import Response
    from .steps import Steps


__all__ = (
    "Renewal",
)


RENEWING: ContextVar[tuple[Renewal, ...]] = ContextVar("RENEWING", default=())
"""What the current call is already renewing."""


class Renewal:
    """Renews one client's credentials, one call at a time.

    Attributes
    ----------
    count : `int`
        How often they were renewed. A call that was refused with older
        ones finds it raised, and does not renew them again.
    """

    def __init__(self, lock: Any = None) -> None:
        self.lock  = threading.Lock() if lock is None else lock
        self.count = 0

    def renew(
        self,
        auth:     RenewableAuth,
        response: Response | None,
        seen:     int,
    ) -> Steps[bool]:
        """Return whether there are other credentials to send again with.

        A refused call that `refresh` makes itself does not renew, since it
        would wait for itself.

        Parameters
        ----------
        response
            The 401. `None` where they are renewed ahead of one.
        seen
            `count` when the refused request was signed, or when the
            credentials were found to need it.

        Raises
        ------
        `ConfigurationError`
            If a blocking client is given a `refresh` that must be awaited.
        """
        renewing = RENEWING.get()
        if self in renewing:
            return False

        yield self.lock.acquire
        token = RENEWING.set((*renewing, self))
        try:
            if self.count != seen:
                return True
            # Only an `ExpiringAuth` is given `None`, which it accepts.
            renewed = yield partial(cast("Any", auth).refresh, response)
            if iscoroutine(renewed):
                renewed.close()
                raise ConfigurationError(
                    f"{type(auth).__name__}.refresh() is a coroutine "
                    f"function, which a blocking client cannot await",
                )
            if renewed:
                self.count += 1
            return bool(renewed)
        finally:
            RENEWING.reset(token)
            self.lock.release()
