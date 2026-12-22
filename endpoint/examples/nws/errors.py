"""Holds the exceptions for what the service refuses or does not cover."""
from __future__ import annotations

from endpoint import BadRequestError, NotFoundError


__all__ = (
    "WeatherNotFound",
    "InvalidParameter",
)


class WeatherNotFound(NotFoundError):
    """HTTP 404. Usually a point outside the service's area."""


class InvalidParameter(BadRequestError):
    """HTTP 400. A parameter was refused.

    `detail` names each one and the values it takes.
    """

    @property
    def parameters(self) -> tuple[str, ...]:
        """Return each parameter at fault once, such as ``query.area[0]``."""
        body = self.body
        if not isinstance(body, dict):
            return ()
        faults = body.get("parameterErrors", ())
        return tuple(dict.fromkeys(fault["parameter"] for fault in faults))
