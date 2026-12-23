from __future__ import annotations
from typing import TYPE_CHECKING

from endpoint.errors import ResponseDecodingError
from endpoint.messages import (
    bare_media,
    Response,
)
from endpoint.engine import (
    status_failure,
    decode_body,
)

if TYPE_CHECKING:
    from typing import Any
    from endpoint.engine import (
        Runtime,
        Reply,
    )
    from .plan import RequestPlan


__all__ = (
    "UNLABELLED_MEDIA",
    "check_media_type",
    "process_response",
)


UNLABELLED_MEDIA = "application/octet-stream"
"""The media type servers send when they do not know a better one."""


def process_response(
    plan:    RequestPlan,
    runtime: Runtime,
    reply:   Reply,
) -> Any:
    """Return the operation's result, or raise for a rejected status.

    Raises
    ------
    `HTTPStatusError`
        If the status is not the one the operation accepts. The subclass
        comes from the operation's own error map first, then each
        component's from the innermost out, then the client's, then the
        framework defaults.
    `ResponseDecodingError`
        If the operation declares a media type and the body has another.
        A stream is left open, for the caller to close in its own mode.
    """
    if not isinstance(reply, Response):
        check_media_type(plan.media_type, reply.response)
        return reply
    if not plan.accepts(reply.status_code):
        raise status_failure(runtime, reply, plan.errors, plan.status)

    if not reply.is_empty:
        check_media_type(plan.media_type, reply)
    return decode_body(runtime, reply, plan.response)


def check_media_type(declared: str | None, response: Response) -> None:
    """Raise if a body is labelled as something an operation did not ask for.

    Parameters such as a version or charset are not compared. An
    unlabelled body passes.
    """
    actual = response.media_type
    if declared is None or actual in (
        None, UNLABELLED_MEDIA, bare_media(declared),
    ):
        return
    raise ResponseDecodingError(
        f"{response.request} was declared to return {declared}, but the "
        f"response is {actual}",
    )
