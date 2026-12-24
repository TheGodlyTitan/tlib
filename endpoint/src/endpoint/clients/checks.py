"""Refuses a client setting that no request could be sent with."""
from __future__ import annotations
from typing import TYPE_CHECKING
from urllib.parse import urlsplit
from inspect import getattr_static, iscoroutinefunction

from endpoint.errors import ConfigurationError
from endpoint.messages import (
    hide_credentials,
    is_complete,
)

if TYPE_CHECKING:
    from collections.abc import Mapping
    from typing import Any


__all__ = (
    "check_observer",
    "check_methods",
    "check_adapter",
    "check_seconds",
    "check_errors",
    "check_auth",
    "check_host",
)


def check_host(host: str) -> str:
    """Return a client's host without its trailing slash.

    Raises
    ------
    `ConfigurationError`
        If it is not an ``http`` or ``https`` URL, or has a query or a
        fragment.
    """
    shown = hide_credentials(host)
    try:
        split = urlsplit(host)
    except ValueError:
        split = None
    if split is None or not is_complete(host) or not split.hostname:
        raise ConfigurationError(
            f"host {shown!r} is not a URL such as https://api.example.com",
        )
    if "?" in host or "#" in host:
        raise ConfigurationError(
            f"host {shown!r} has a query or a fragment; set QUERY_PARAMS or "
            f"params= instead",
        )
    return host.rstrip("/")


def check_errors(rules: Mapping[Any, Any]) -> None:
    """Raise if an error map could never match, or names no exception.

    Raises
    ------
    `ConfigurationError`
        If a key is not an integer, or a value cannot be called.
    """
    for status, rule in rules.items():
        if not isinstance(status, int):
            raise ConfigurationError(
                f"ERRORS names the status {status!r}; write it as an integer",
            )
        if not callable(rule):
            raise ConfigurationError(
                f"ERRORS maps {status} to {rule!r}, which is neither an "
                f"exception class nor a function",
            )


def check_methods(setting: str, value: object, *names: str) -> None:
    """Raise if a setting cannot be called the way it will be.

    A class is accepted only where each method is static or a class method.

    Raises
    ------
    `ConfigurationError`
        If a method is missing, or needs an instance and `value` is a class.
    """
    for name in names:
        if not callable(getattr(value, name, None)):
            raise ConfigurationError(
                f"{setting} was given {type(value).__name__}, which has no "
                f"{name}()",
            )
        if isinstance(value, type) and not isinstance(
            getattr_static(value, name), (staticmethod, classmethod),
        ):
            raise ConfigurationError(
                f"{setting} was given the class {value.__name__}; pass an "
                f"instance",
            )


def check_auth(auth: object) -> None:
    """Raise if credentials are neither `None` nor an object to apply.

    Raises
    ------
    `ConfigurationError`
        If they have no `apply`, are a class instead of an instance, or
        `apply` is a coroutine function.
    """
    if auth is None:
        return
    if isinstance(auth, type) or not callable(getattr(auth, "apply", None)):
        # Not its value, which may be the token itself.
        kind = auth.__name__ if isinstance(auth, type) else type(auth).__name__
        raise ConfigurationError(
            f"auth= needs an object with an apply() method, such as "
            f"BearerAuth(token); got {kind}",
        )
    if iscoroutinefunction(getattr(auth, "apply", None)):
        raise ConfigurationError(
            f"{type(auth).__name__}.apply() is a coroutine function; it is "
            f"never awaited, so write it with def",
        )


def check_observer(name: str, observer: object) -> None:
    """Raise if an observer is neither `None` nor a plain function.

    Raises
    ------
    `ConfigurationError`
        If it cannot be called, or must be awaited, which nothing does.
    """
    if observer is None:
        return
    # The second test is for an object with `async def __call__`.
    awaited = iscoroutinefunction(observer) or iscoroutinefunction(
        type(observer).__call__ if callable(observer) else None,
    )
    if awaited or not callable(observer):
        raise ConfigurationError(
            f"{name}= needs a function written with def; it is called, "
            f"never awaited",
        )


def check_adapter(adapter: object) -> None:
    """Raise if an adapter is not an object that decodes and encodes.

    Raises
    ------
    `ConfigurationError`
        If it is a class, or has no `decode` or `encode`.
    """
    if isinstance(adapter, type):
        raise ConfigurationError(
            f"adapter= was given the class {adapter.__name__}; pass an "
            f"instance, or set ADAPTER to the class",
        )
    for name in ("decode", "encode"):
        if not callable(getattr(adapter, name, None)):
            raise ConfigurationError(
                f"{type(adapter).__name__} has no {name}(), so it is not an "
                f"adapter",
            )


def check_seconds(name: str, value: object) -> None:
    """Raise if a time limit is neither `None` nor a positive number.

    Raises
    ------
    `ConfigurationError`
        If it is zero, negative, NaN or not a number.
    """
    if value is None:
        return
    if not isinstance(value, (int, float)) or not value > 0:
        raise ConfigurationError(
            f"{name}= must be a positive number of seconds, got {value!r}",
        )
