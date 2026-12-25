from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass, field
from urllib.parse import urlencode

from endpoint import EndpointError

from .failures import translate_failure

if TYPE_CHECKING:
    from typing import Any
    from collections.abc import Awaitable, Callable, Mapping
    from endpoint import AsyncResource, Response


__all__ = (
    "ApiRequest",
    "path_of",
    "request_key",
)


@dataclass(frozen=True, slots=True)
class ApiRequest:
    """One GET that has not been sent, and the key its answer is stored by.

    Attributes
    ----------
    path : `str`
        The API path, without the host.
    params : `str`
        The query, encoded in key order.
    call : `Callable[[], Awaitable[Response]]`
        Sends the request through Endpoint.
    """

    path:   str
    params: str
    call:   Callable[[], Awaitable[Response]] = field(repr=False, compare=False)

    @classmethod
    def build(
        cls,
        path:   str,
        params: Mapping[str, Any],
        call:   Callable[[], Awaitable[Response]],
    ) -> ApiRequest:
        """Return the request that `call` sends.

        Parameters
        ----------
        params
            The query by the names the API reads. A `None` is left out.
        """
        used = {
            name: value
            for name, value in params.items()
            if value is not None
        }
        return cls(path, urlencode(sorted(used.items())), call)

    @property
    def key(self) -> str:
        """The key the answer is stored under."""
        return request_key(self.path, self.params)


def request_key(path: str, params: str) -> str:
    """Return the path, and the query after a ``?`` if there is one."""
    return f"{path}?{params}" if params else path


# GAP-12: a declared operation cannot say which URL it would send, so the
# path is named a second time here.
def path_of(
    component: AsyncResource[Any],
    path:      str,
    **values:  object,
) -> str:
    """Return the API path of `path` beneath a mounted component.

    Raises
    ------
    `LibraryError`
        If a value cannot be written in a path, such as an empty ID.
    """
    try:
        base = component.require_runtime().base_url
        return component.url_for(path, values).removeprefix(base)
    except EndpointError as exc:
        raise translate_failure(path, exc) from exc
