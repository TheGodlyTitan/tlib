"""Offline clients with recorded responses and plan checks."""
from __future__ import annotations
from typing import TYPE_CHECKING
from urllib.parse import urlencode
from datetime import (
    timedelta,
    datetime,
    UTC,
)
from types import (
    SimpleNamespace,
    MethodType,
)
import json
import math

from scrydex.api import (
    ScrydexResponse,
    path_parts,
)
from scrydex.errors import NotFoundError
from scrydex.core import BaseClient
from scrydex.account import Plan

if TYPE_CHECKING:
    from typing import Any
    from scrydex.storage import ScrydexStorage
    from scrydex.core import Namespace


__all__ = (
    "FakeHTTP",
    "fake_client",
    "fake_namespace",
)


class FakeHTTP:
    """An HTTP transport that records requests and serves supplied data.

    Attributes
    ----------
    overrides : `dict[str, Any]`
        Replacement records by path, taking precedence over single records
        and collections.
    """

    def __init__(
        self,
        bodies:      dict[str, Any] | None = None,
        collections: dict[str, list[Any]] | None = None,
    ) -> None:
        self.paths: list[str] = []
        self.params: list[dict[str, Any]] = []
        self.bodies      = dict(bodies or {})
        self.collections = dict(collections or {})
        self.overrides: dict[str, Any] = {}
        self.closed = False

    async def get(
        self,
        path:   str,
        params: dict[str, Any] | None = None,
    ) -> ScrydexResponse:
        """Record the request and return a single record or collection page.

        Parameters
        ----------
        params : `dict[str, Any]` | `None`
            Collections require a one-based ``page`` and a ``page_size``
            in records.

        Raises
        ------
        NotFoundError
            If no record or collection matches the path.
        """
        self.paths.append(path)
        self.params.append(dict(params or {}))
        return ScrydexResponse(
            path       = path,
            params     = urlencode(sorted((params or {}).items())),
            body       = json.dumps(self._body(path, params)),
            fetched_at = datetime.now(UTC),
        )

    async def aclose(self) -> None:
        """Mark the transport as closed."""
        self.closed = True

    def _body(self, path: str, params: dict[str, Any] | None) -> dict:
        """Wrap a single record or a page in its response envelope."""
        if path in self.overrides:
            return {"data": self.overrides[path]}
        if path in self.bodies:
            return {"data": self.bodies[path]}
        if path not in self.collections:
            raise NotFoundError(*path_parts(path))

        records    = self.collections[path]
        page, size = params["page"], params["page_size"]
        window     = records[(page - 1) * size:page * size]
        return {
            "page":        page,
            "page_size":   size,
            "count":       len(window),
            "total_count": len(records),
            "data":        window,
        }


def fake_namespace(
    namespace_cls: type[Namespace],
    storage:       ScrydexStorage,
    http:          FakeHTTP,
    plan:          Plan = Plan.GROWTH,
    entity_ttl:    float = math.inf,
) -> Namespace:
    """Build a namespace with a known plan and unbounded response lifetime.

    Parameters
    ----------
    plan : `Plan`
        Plan for feature checks without a usage request.
    entity_ttl : `float`
        Stored row lifetime in seconds. `math.inf` disables expiry.
    """
    return namespace_cls(
        fake_client(storage, http, plan=plan, entity_ttl=entity_ttl),
    )


def as_ttl(seconds: float) -> timedelta | None:
    """Convert a lifetime in seconds to a duration, or `None` for infinity."""
    return None if seconds == math.inf else timedelta(seconds=seconds)


def fake_client(
    storage:    ScrydexStorage,
    http:       FakeHTTP,
    ttl:        float = math.inf,
    plan:       Plan = Plan.GROWTH,
    entity_ttl: float = math.inf,
) -> SimpleNamespace:
    """Build a client with storage enabled and the standard feature checks.

    Parameters
    ----------
    plan : `Plan`
        Plan for feature checks without a usage request.
    ttl : `float`
        Stored response lifetime in seconds. `math.inf` disables expiry.
    entity_ttl : `float`
        Stored row lifetime in seconds. `math.inf` disables expiry.
    """
    client = SimpleNamespace(
        _storage = storage,
        _http    = http,
        config   = SimpleNamespace(
            storage = SimpleNamespace(
                endpoint_ttl = as_ttl(ttl),
                entity_ttl   = as_ttl(entity_ttl),
                enabled      = True,
                db_path      = storage._db_path,
            ),
        ),
        plan     = plan,
    )
    for name in ("require", "_read_plan"):
        setattr(client, name, MethodType(getattr(BaseClient, name), client))
    return client
