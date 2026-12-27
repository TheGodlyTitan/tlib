"""Holds what a declaration needs at call time.

A declaration -- a component, an operation -- carries no transport and no
credentials. It is mounted onto a client, and the client hands it a
`Runtime`: the one object every call reads to find out where to send a
request and how to decode the answer.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
from dataclasses import dataclass, field

from endpoint.messages import (
    is_complete,
    same_origin,
)
from endpoint.codecs import DEFAULT_CODECS

from .renewal import Renewal

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from typing import Any
    from endpoint.errors import (
        HTTPStatusError,
        ErrorRule,
    )
    from endpoint.adapters import ResponseAdapter
    from endpoint.auth import Auth
    from endpoint.cache import (
        AsyncCache,
        Cache,
    )
    from endpoint.codecs import Codec
    from endpoint.retry import RetryPolicy
    from .observers import (
        ResponseObserver,
        AttemptObserver,
        RequestObserver,
        BeforeSend,
    )


__all__ = (
    "Runtime",
)


@dataclass(frozen=True, slots=True)
class Runtime:
    """Everything a mounted declaration needs to execute one call.

    Built by a client and passed down the mount tree unchanged, so a
    nested resource shares its client's transport, credentials and
    adapter without knowing which client it belongs to.

    Attributes
    ----------
    transport : `Any`
        The transport to send through. Typed loosely because one runtime
        serves both execution modes; the client has already verified it
        matches.
    base_url : `str`
        The scheme and host, with no trailing slash. Path templates are
        appended to it.
    query_params : `tuple[tuple[str, str | bytes], ...]`
        Client-level query parameters added to every request, such as
        Congress.gov's ``format=json``.
    cache : `Cache` | `AsyncCache` | `None`
        Where GET responses carrying an ``ETag`` are kept for
        revalidation. `None` keeps nothing.
    on_response : `Callable[[Response], None]` | `None`
        Called with every response the transport returns, before the
        status is judged, so a rejected one is seen too. `None` observes
        nothing.
    errors : `Mapping[int, ErrorRule]`
        The client's own status overrides, in force for every component
        beneath it. A component's or an operation's own map wins over
        this one.
    error_base : `type[HTTPStatusError]` | `None`
        A class every status failure also belongs to. `None` adds none.
    on_request : `RequestObserver` | `None`
        Called with every request before it is signed and sent. Raising
        refuses it.
    on_attempt : `AttemptObserver` | `None`
        Called with how each request ended, failures included.
    before_send : `BeforeSend` | `None`
        Called, and awaited where it needs it, before each request is
        signed. Raising refuses it.
    retry : `RetryPolicy` | `None`
        When to repeat a failed attempt. `None` never does.
    deadline : `float` | `None`
        Seconds a whole call may take, retries included.
    max_redirects : `int`
        Redirects one attempt follows. Zero returns the 3xx itself.
    idempotency_header : `str` | `None`
        The header carrying an idempotency key. `None` where the API
        reads none.
    codecs : `Mapping[str, Codec | None]`
        The codec per media type, for a body that is not JSON. `None` leaves
        that type to the adapter.
    error_message : `Callable[[Any], str | None]` | `None`
        Finds the API's explanation in a decoded error body. `None`
        looks for none.
    renewal : `Renewal`
        What renews `auth` when the API refuses it.
    plans : `dict[Any, Any]`
        Plans already resolved for this client, filled as operations are
        first called. Kept here so two clients never share one. The
        engine stores them and never reads one.
    called : `set[Any]`
        The key of every operation a request was built for, kept so
        `endpoint.testing` can name the ones nothing called.

    Notes
    -----
    `base_url`, `headers` and `query_params` are left out of the `repr`,
    since each may hold a credential.
    """

    transport:    Any
    base_url:     str                          = field(repr=False)
    adapter:      ResponseAdapter
    auth:         Auth | None                  = None
    headers:      Mapping[str, str]            = field(
        default_factory = dict,
        repr            = False,
    )
    query_params: tuple[tuple[str, str | bytes], ...] = field(
        default = (),
        repr    = False,
    )
    timeout:      float | None                 = None
    cache:        Cache | AsyncCache | None    = None
    on_response:  ResponseObserver | None      = None
    errors:       Mapping[int, ErrorRule]      = field(default_factory=dict)
    error_base:   type[HTTPStatusError] | None = None
    on_request:   RequestObserver | None       = None
    retry:        RetryPolicy | None           = None
    deadline:     float | None                 = None
    max_redirects:      int                    = 0
    idempotency_header: str | None             = None
    codecs:       Mapping[str, Codec | None]   = field(
        default_factory = lambda: DEFAULT_CODECS,
    )
    error_message: Callable[[Any], str | None] | None = None
    renewal:      Renewal                      = field(
        default_factory = Renewal,
        repr            = False,
        compare         = False,
    )
    plans:        dict[Any, Any]               = field(
        default_factory = dict,
        repr            = False,
        compare         = False,
    )
    called:       set[Any]                     = field(
        default_factory = set,
        repr            = False,
        compare         = False,
    )

    on_attempt:   AttemptObserver | None       = None
    before_send:  BeforeSend | None            = None

    def url_for(self, path: str) -> str:
        """Return the absolute URL for one already-rendered path.

        A path that is already absolute is returned unchanged, so a URL
        an API supplied in a response body -- a pagination link, a
        redirect target -- can be sent without being concatenated onto
        the host a second time.
        """
        if is_complete(path):
            return path
        return f"{self.base_url}{path}"

    def is_own_origin(self, url: str) -> bool:
        """Return whether `url` shares an origin with this client's host.

        Credentials go only to the host the client was configured for. A
        URL read out of a response body is data, not configuration, so it
        is checked before anything is attached to it.
        """
        return same_origin(url, self.base_url)
