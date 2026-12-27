"""Refuses a client setting that no request could be sent with."""
from __future__ import annotations
from typing import TYPE_CHECKING
from inspect import getattr_static, iscoroutinefunction

from endpoint.errors import ConfigurationError
from endpoint.messages import (
    read_seconds,
    show_seconds,
)

if TYPE_CHECKING:
    from collections.abc import Mapping


__all__ = (
    "check_observer",
    "check_methods",
    "check_adapter",
    "check_seconds",
    "check_codecs",
    "check_retry",
    "check_auth",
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


def check_retry(retry: object) -> None:
    """Raise if a retry policy cannot be asked what the engine asks one.

    Raises
    ------
    `ConfigurationError`
        If it lacks a method or its `budget`, or is a class.
    """
    if retry is None:
        return
    check_methods("retry=", retry, "next_delay", "should_retry_error")
    # Read after every accepted response.
    if not hasattr(retry, "budget"):
        raise ConfigurationError(
            f"retry= was given {type(retry).__name__}, which has no "
            f"budget; subclass RetryPolicy, or set budget = None",
        )


def check_codecs(codecs: Mapping[str, object]) -> None:
    """Raise if a codec can neither read a body nor write one.

    One direction is enough, since a response may never be sent back. `None`
    switches a built-in codec off.

    Raises
    ------
    `ConfigurationError`
        If one has neither method, or is a class.
    """
    for media, codec in codecs.items():
        if codec is None:
            continue
        # Text and bytes have one of the two, and are no codec.
        ways = ("decode", "encode")
        used = [
            way for way in ways
            if callable(getattr(codec, way, None))
            and not isinstance(codec, (str, bytes, bytearray))
        ]
        check_methods(f"CODECS[{media!r}]", codec, *(used or ways))


def check_auth(auth: object) -> None:
    """Raise if credentials are neither `None` nor an object to apply.

    Raises
    ------
    `ConfigurationError`
        If they have no `apply`, are a class instead of an instance, or
        `apply` or `needs_refresh` is a coroutine function.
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
    for name in ("apply", "needs_refresh"):
        if iscoroutinefunction(getattr(auth, name, None)):
            raise ConfigurationError(
                f"{type(auth).__name__}.{name}() is a coroutine function; it "
                f"is never awaited, so write it with def",
            )


def check_observer(
    name:      str,
    observer:  object,
    may_await: bool = False,
) -> None:
    """Raise if a hook is neither `None` nor a function that can be called.

    Parameters
    ----------
    may_await
        Whether the client awaits this hook.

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
    if awaited and not may_await or not callable(observer):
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


def check_seconds(name: str, value: object) -> float | None:
    """Return a time limit as an `int` or `float`, or `None` for none.

    Raises
    ------
    `ConfigurationError`
        If it is zero, negative, NaN or not a number.
    """
    if value is None:
        return None
    seconds = read_seconds(value)
    if not seconds > 0:
        raise ConfigurationError(
            f"{name}= must be a positive number of seconds, got "
            f"{show_seconds(value, seconds)}",
        )
    return seconds
