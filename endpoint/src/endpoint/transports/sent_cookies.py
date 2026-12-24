"""Keeps a client from sending cookies its caller did not choose."""
from __future__ import annotations
from typing import TYPE_CHECKING
from http.cookiejar import CookieJar, DefaultCookiePolicy

if TYPE_CHECKING:
    from http.cookiejar import Cookie
    from urllib.request import Request
    from typing import Any


__all__ = (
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
