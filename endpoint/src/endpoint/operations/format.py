from __future__ import annotations
from dataclasses import dataclass


__all__ = (
    "Format",
)


@dataclass(frozen=True, slots=True)
class Format[T]:
    """One more representation an operation answers in, and its model.

    Listed in an operation's `formats=` and chosen with ``.using(...)``.

    Attributes
    ----------
    accept : `str`
        The media type to ask for, sent as ``Accept``.
    model : `type[T]`
        What the body is decoded into.
    label : `str` | `None`
        The media type the body must carry. `None` is the one asked for.
        Name it for an API that labels its answer as something else.

    Examples
    --------
    .. code-block:: python

        FEED = Format("application/atom+xml", AlertFeed)

        class Alerts(Namespace[AlertCollection]):
            @operation.get("/", formats=(FEED,))
            def active(self, area: str) -> AlertCollection: ...

        api.alerts.active("LA")                 # AlertCollection
        api.alerts.active.using(FEED)("LA")     # AlertFeed
    """

    accept: str
    model:  type[T]
    label:  str | None = None
