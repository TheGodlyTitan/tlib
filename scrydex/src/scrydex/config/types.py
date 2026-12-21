"""The validated types a configuration field is declared with."""
from __future__ import annotations
from typing import Annotated
from datetime import timedelta

from pydantic import (
    BeforeValidator,
    Field,
)

from .utils import normalise_path


__all__ = (
    "Seconds",
    "TTL",
    "Port",
    "URLPath",
)


type Seconds = Annotated[
    float,
    Field(gt=0, allow_inf_nan=False),
]
"""A duration in seconds, finite and above zero."""

type TTL = Annotated[
    timedelta,
    Field(gt=timedelta(0)),
]
"""A positive lifetime, given as seconds, an ISO 8601 duration such as
``"PT1H"``, or a `timedelta`."""

type Port = Annotated[
    int,
    Field(ge=1, le=65535),
]
"""A TCP port number from 1 to 65535."""

type URLPath = Annotated[
    str,
    BeforeValidator(normalise_path),
    Field(pattern=r"^/[^\s?#]*$"),
]
"""A URL path such as ``"/scrydex"``, with a leading slash and no
trailing one, carrying no whitespace, query string or fragment."""