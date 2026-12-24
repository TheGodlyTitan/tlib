"""Keeps a client from sending cookies its caller did not choose."""
from __future__ import annotations
from typing import TYPE_CHECKING
from http.cookiejar import CookieJar, DefaultCookiePolicy

from endpoint.messages import Headers

if TYPE_CHECKING:
    from http.cookiejar import Cookie
    from urllib.request import Request
    from typing import Any
    import httpx2
    from endpoint.messages import Request as EndpointRequest


__all__ = (
    "drop_unbound_cookies",
    "SentCookies",
    "fixed_jar",
)


class SentCookies(DefaultCookiePolicy):
    """Sends the cookies a jar already holds and accepts no others."""

    def set_ok(self, cookie: Cookie, request: Request) -> bool:
        """Return False, so nothing a server sets is kept."""
        return False


def fixed_jar(cookies: Any) -> CookieJar:
    """Return a new jar holding `cookies`, which no response adds to.

    Parameters
    ----------
    cookies
        Anything HTTPX accepts as ``cookies=``. It is copied, not changed.
    """
    import httpx2

    jar = CookieJar(SentCookies())
    for cookie in httpx2.Cookies(cookies).jar:
        jar.set_cookie(cookie)
    return jar


def drop_unbound_cookies(
    client:  httpx2.Client | httpx2.AsyncClient,
    request: EndpointRequest,
    built:   httpx2.Request,
) -> None:
    """Take from `built` the client's cookies that have no domain.

    Nothing limits where one goes, so it must not follow a call to another
    origin. A cookie with a domain goes wherever that allows, and a
    ``Cookie`` header the client or `request` names is left as it is.
    """
    import httpx2

    if "cookie" in client.headers or "cookie" in Headers(request.headers):
        return
    built.headers.pop("cookie", None)
    bound = CookieJar(SentCookies())
    for cookie in client.cookies.jar:
        if cookie.domain:
            bound.set_cookie(cookie)
    httpx2.Cookies(bound).set_cookie_header(built)
