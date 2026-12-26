from __future__ import annotations
from typing import TYPE_CHECKING, TypedDict

if TYPE_CHECKING:
    from collections.abc import Mapping
    from typing import Any
    from endpoint.adapters import ResponseAdapter
    from endpoint.cache import (
        AsyncCache,
        Cache,
    )
    from endpoint.retry import RetryPolicy
    from endpoint.engine import (
        ResponseObserver,
        AttemptObserver,
        RequestObserver,
        BeforeSend,
    )


__all__ = (
    "ClientOptions",
)


class ClientOptions(TypedDict, total=False):
    """The settings a client subclass's constructor passes on.

    `auth` and `bound` are left out, since a constructor that sets either
    could not accept it as well. One that sets neither may name them as
    parameters.

    Examples
    --------
    .. code-block:: python

        def __init__(self, key: str, **options: Unpack[ClientOptions]) -> None:
            super().__init__(auth=BearerAuth(key), **options)
    """

    host:        str | None
    adapter:     ResponseAdapter | None
    transport:   Any
    headers:     Mapping[str, str] | None
    params:      Mapping[str, str] | None
    timeout:     float | None
    cache:       Cache | AsyncCache | None
    on_response: ResponseObserver | None
    on_request:  RequestObserver | None
    on_attempt:  AttemptObserver | None
    before_send: BeforeSend | None
    retry:       RetryPolicy | None
    deadline:    float | None
