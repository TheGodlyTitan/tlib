"""Records and bodies written straight into a database."""
from __future__ import annotations
from typing import TYPE_CHECKING, Any
from datetime import datetime, timedelta
import json

from scrydex.api import StoredResponse

from support.payloads import FETCHED_AT

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable
    from scrydex.storage import ScrydexStorage


__all__ = (
    "at",
    "body",
    "keep",
    "write",
)


def at(days: float = 0) -> datetime:
    """Return a time counted in days from `FETCHED_AT`."""
    return datetime.fromisoformat(FETCHED_AT) + timedelta(days=days)


def body(
    path: str,
    data: Any,
    *,
    params: str = "",
    days:   float = 0,
) -> StoredResponse:
    """Return a stored answer holding `data`, one record or a page."""
    envelope = {"data": data}
    if isinstance(data, list):
        envelope["total_count"] = len(data)
    return StoredResponse(
        request_key = f"{path}?{params}" if params else path,
        path        = path,
        params      = params,
        api_version = "v1",
        body        = json.dumps(envelope, ensure_ascii=False),
        fetched_at  = at(days),
    )


async def keep(storage: ScrydexStorage, *responses: StoredResponse) -> None:
    """Store responses, without their rows."""
    async with storage.transaction():
        for response in responses:
            await storage.responses.upsert(response)


async def write(
    storage: ScrydexStorage,
    upsert:  Callable[..., Awaitable[bool]],
    *records: dict[str, Any],
    replayed: bool = False,
) -> None:
    """Write rows in one transaction."""
    async with storage.transaction():
        for record in records:
            await upsert(record, replayed=replayed)
