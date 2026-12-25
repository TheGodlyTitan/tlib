"""The transport section: what the SDK sends a request with."""
from __future__ import annotations

from pydantic import (
    field_validator,
    NonNegativeInt,
    HttpUrl,
    Field,
)

from .model import ConfigModel
from .types import Seconds


__all__ = (
    "HTTPConfig",
)


BASE_API_URL = "https://api.scrydex.com"


class HTTPConfig(ConfigModel):
    """
    Settings for requests sent to the Scrydex API.

    Attributes
    ----------
    timeout : `Seconds`
        Seconds to wait for one request. Defaults to 10.0.
    max_retries : `NonNegativeInt`
        How many further attempts a request gets after the first one
        fails. The budget is spent only on failures that retrying can
        clear: a dropped connection, a read timeout and a 429. `0` is
        one attempt and no retry. Defaults to 3. The backoff schedule
        itself is not configurable.
    base_url : `HttpUrl`
        The API to send to, stored with a trailing slash. Defaults to
        ``https://api.scrydex.com``. It cannot carry a query or a fragment.
    """

    timeout:     Seconds        = Field(
        default     = 10.0,
        description = "Seconds to wait for one API request.",
    )
    # 0 is one attempt and no retry. A budget below zero is not fewer
    # attempts than one, it is a retrieval that never sends.
    max_retries: NonNegativeInt = Field(
        default     = 3,
        description = (
            "Further attempts a failed request gets after the first. "
            "0 is one attempt and no retry."
        ),
    )
    base_url:    HttpUrl        = Field(
        default     = HttpUrl(BASE_API_URL),
        description = "The API the SDK sends its requests to.",
    )

    @field_validator("base_url", mode="after")
    @classmethod
    def _validate_base_url(cls, value: HttpUrl) -> HttpUrl:
        if value.query is not None or value.fragment is not None:
            raise ValueError("base_url cannot carry a query or a fragment")
        return value
