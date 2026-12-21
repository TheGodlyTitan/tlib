"""Holds the Minecraft reference client, declared against Endpoint.

The API is fictional and this package sends no real requests. Its value
is as a worked example: every capability the framework claims is
exercised here against the fixtures in ``mock_data/``, so a change that
breaks one shows up as a failing test rather than as prose.

What this file demonstrates, in order of appearance: resource nesting
three levels deep, path parameters inherited from a parent mount,
explicit `Annotated` markers, request and response models, generic
paginated envelopes, per-operation error maps, a declared success status,
void and binary responses, multipart upload, and public operations mixed
with authenticated ones on one component.
"""
from __future__ import annotations
# Any is read at runtime: it appears inside @async_operation's response=
# argument, which is a call rather than an annotation.
from typing import TYPE_CHECKING, Annotated, Any

from endpoint import (
    AsyncNamespace,
    AsyncStream,
    AsyncResource,
    async_operation,
    namespace,
    operation,
    Namespace,
    Resource,
    OpMethod,
    PydanticAdapter,
    paginate_async,
    Response,
    Stream,
    resource,
    Query,
    Body,
    Path,
)
from endpoint import AsyncClient, Client

from .errors import (
    InventorySlotOccupiedError,
    ServerConflictError,
    ServerNotFoundError,
    WorldNotFoundError,
)
from .models import (
    ServerStatistics,
    InventorySlot,
    ServerSettings,
    CreateServer,
    UpdateServer,
    ServerStatus,
    CatalogItem,
    CreateWorld,
    ServerJob,
    Account,
    Player,
    Server,
    World,
    Page,
)


if TYPE_CHECKING:
    from collections.abc import AsyncIterator


__all__ = (
    "AsyncMinecraft",
    "Minecraft",
    "BASE_URL",
)


BASE_URL = "https://api.minecraft.com/v1"
"""The fictional host every operation here resolves against."""


# ── Async Declarations ───────────────────────────────────────────────────────

class Worlds(AsyncResource[World]):
    """The worlds belonging to one server.

    `PATH` carries ``{server_id}``, which the parent namespace supplies
    either from a call argument or from `bind`.
    """

    PATH   = "/{server_id}/worlds"
    ERRORS = {404: WorldNotFoundError}

    @async_operation(OpMethod.GET, "/")
    def list(
        self,
        server_id: Annotated[str, Path()],
        limit:     Annotated[int, Query()]        = 20,
        cursor:    Annotated[str | None, Query()] = None,
    ) -> Page[World]: ...

    @async_operation(OpMethod.POST, "/", status=201)
    def create(
        self,
        server_id: Annotated[str, Path()],
        body:      Annotated[CreateWorld, Body()],
    ) -> World: ...

    @async_operation(OpMethod.GET, "/{world_id}")
    def retrieve(self, server_id: str, world_id: str) -> World: ...

    @async_operation(OpMethod.DELETE, "/{world_id}", status=204)
    def delete(self, server_id: str, world_id: str) -> None: ...

    @async_operation(
        OpMethod.GET,
        "/{world_id}/download",
        response   = bytes,
        media_type = "application/zip",
    )
    def download(self, server_id: str, world_id: str) -> bytes:
        """Return the world archive as raw bytes."""
        ...

    @async_operation(
        OpMethod.GET,
        "/{world_id}/download",
        media_type = "application/zip",
    )
    def export(self, server_id: str, world_id: str) -> AsyncStream:
        """Return the world archive unread, for one too large to hold."""
        ...


class ServerPlayers(AsyncResource[Player]):
    """The players currently inside one server."""

    PATH = "/{server_id}/players"

    @async_operation(OpMethod.GET, "/")
    def list(
        self,
        server_id: str,
        limit:     Annotated[int, Query()] = 20,
    ) -> Page[Player]: ...

    @async_operation(OpMethod.GET, "/{player_id}")
    def retrieve(self, server_id: str, player_id: str) -> Player: ...

    @async_operation(
        OpMethod.POST,
        "/{player_id}/ban",
        status = 200,
        errors = {409: ServerConflictError},
    )
    def ban(self, server_id: str, player_id: str) -> dict[str, Any]: ...

    @async_operation(OpMethod.POST, "/{player_id}/unban")
    def unban(self, server_id: str, player_id: str) -> dict[str, Any]: ...


class ServerSettingsResource(AsyncResource[ServerSettings]):
    """The configuration of one server."""

    PATH = "/{server_id}/settings"

    @async_operation(OpMethod.GET, "/")
    def retrieve(self, server_id: str) -> ServerSettings: ...

    @async_operation(OpMethod.PATCH, "/")
    def update(
        self,
        server_id: Annotated[str, Path()],
        body:      Annotated[dict[str, Any], Body()],
    ) -> ServerSettings: ...


class ServerStatisticsResource(AsyncResource[ServerStatistics]):
    """The counters of one server."""

    PATH = "/{server_id}/statistics"

    @async_operation(OpMethod.GET, "/")
    def retrieve(self, server_id: str) -> ServerStatistics: ...


class Servers(AsyncNamespace[Server]):
    """Every server, and the resources hanging beneath one.

    `ERRORS` applies to this component and everything mounted under it,
    so a 404 anywhere below becomes `ServerNotFoundError` unless a child
    overrides it -- which `Worlds` does.
    """

    PATH   = "/servers"
    ERRORS = {404: ServerNotFoundError}

    @resource()
    def worlds(self) -> Worlds: ...

    @resource()
    def players(self) -> ServerPlayers: ...

    @resource()
    def settings(self) -> ServerSettingsResource: ...

    @resource()
    def statistics(self) -> ServerStatisticsResource: ...

    @async_operation(OpMethod.GET, "/", auth=False)
    def list(
        self,
        status: Annotated[ServerStatus | None, Query()] = None,
        limit:  Annotated[int, Query()]                 = 20,
        cursor: Annotated[str | None, Query()]          = None,
    ) -> Page[Server]:
        """List public servers."""
        ...

    async def pages(self, limit: int = 20) -> AsyncIterator[Page[Server]]:
        """Yield every page of public servers, following its cursor."""
        pages = paginate_async(
            first = await self.list(limit=limit),
            token = lambda page: page.pagination.next_cursor,
            fetch = lambda cursor: self.list(limit=limit, cursor=cursor),
        )
        async for page in pages:
            yield page

    @async_operation(
        OpMethod.POST,
        "/",
        status = 201,
        errors = {409: ServerConflictError},
    )
    def create(self, body: Annotated[CreateServer, Body()]) -> Server: ...

    @async_operation(OpMethod.GET, "/{server_id}", auth=False)
    def retrieve(self, server_id: str) -> Server: ...

    @async_operation(OpMethod.PATCH, "/{server_id}")
    def update(
        self,
        server_id: Annotated[str, Path()],
        body:      Annotated[UpdateServer, Body()],
    ) -> Server: ...

    @async_operation(OpMethod.DELETE, "/{server_id}", status=204)
    def delete(self, server_id: str) -> None: ...

    @async_operation(
        OpMethod.POST,
        "/{server_id}/start",
        status = 202,
        errors = {409: ServerConflictError},
    )
    def start(self, server_id: str) -> ServerJob: ...

    @async_operation(OpMethod.POST, "/{server_id}/stop", status=202)
    def stop(self, server_id: str) -> ServerJob: ...

    @async_operation(
        OpMethod.POST,
        "/{server_id}/restart",
        status = 202,
        retry  = False,
    )
    def restart(self, server_id: str) -> ServerJob:
        """Restart one server.

        Declared non-retryable: repeating it would restart a server that
        had already come back up.
        """
        ...

    @async_operation(
        OpMethod.POST,
        "/{server_id}/icon",
        response = dict[str, Any],
    )
    def upload_icon(
        self,
        server_id: Annotated[str, Path()],
        body:      Annotated[Any, Body(media_type="multipart/form-data")],
    ) -> dict[str, Any]:
        """Upload a server icon as a multipart request."""
        ...

    @async_operation(
        OpMethod.GET,
        "/{server_id}/logs",
        response = Response,
    )
    def logs(self, server_id: str) -> Response:
        """Return the raw response, for a caller reading headers itself."""
        ...


class Inventory(AsyncResource[InventorySlot]):
    """One player's inventory slots."""

    PATH = "/{player_id}/inventory"

    @async_operation(OpMethod.GET, "/")
    def retrieve(self, player_id: str) -> dict[str, Any]: ...

    @async_operation(OpMethod.GET, "/slots/{slot}")
    def slot(self, player_id: str, slot: int) -> InventorySlot: ...

    @async_operation(
        OpMethod.PUT,
        "/slots/{slot}",
        errors = {409: InventorySlotOccupiedError},
    )
    def replace(
        self,
        player_id: Annotated[str, Path()],
        slot:      Annotated[int, Path()],
        body:      Annotated[dict[str, Any], Body()],
    ) -> InventorySlot: ...


class Players(AsyncNamespace[Player]):
    """Every player, independent of which server they are on."""

    PATH = "/players"

    @resource()
    def inventory(self) -> Inventory: ...

    @async_operation(OpMethod.GET, "/")
    def list(self, limit: Annotated[int, Query()] = 20) -> Page[Player]: ...

    @async_operation(OpMethod.GET, "/{player_id}")
    def retrieve(self, player_id: str) -> Player: ...


class Accounts(AsyncNamespace[Account]):
    """Every user account."""

    PATH = "/accounts"

    @async_operation(OpMethod.GET, "/")
    def list(self, limit: Annotated[int, Query()] = 20) -> Page[Account]: ...

    @async_operation(OpMethod.GET, "/me")
    def current(self) -> Account: ...

    @async_operation(OpMethod.GET, "/{account_id}")
    def retrieve(self, account_id: str) -> Account: ...


class Catalog(AsyncNamespace[CatalogItem]):
    """Item, block and entity definitions.

    `AUTH` is false for the whole component, so none of its operations
    send credentials.
    """

    PATH = "/catalog"
    AUTH = False

    @async_operation(OpMethod.GET, "/items")
    def items(
        self,
        search: Annotated[str | None, Query()] = None,
        limit:  Annotated[int, Query()]        = 20,
    ) -> Page[CatalogItem]: ...

    @async_operation(OpMethod.GET, "/items/{item_id}")
    def item(self, item_id: str) -> CatalogItem:
        """Return one item definition.

        `item_id` is namespaced, as in ``minecraft:apple``. The colon is
        percent-encoded as part of a single path segment.
        """
        ...


class AsyncMinecraft(AsyncClient):
    """The Minecraft API, awaited.

    Examples
    --------
    .. code-block:: python

        async with AsyncMinecraft(auth=BearerAuth(token)) as mc:
            page   = await mc.servers.list(limit=20)
            server = await mc.servers.retrieve("srv_001")
            worlds = await mc.servers.worlds.list("srv_001")
    """

    HOST    = BASE_URL
    ADAPTER = PydanticAdapter

    @namespace()
    def servers(self) -> Servers: ...

    @namespace()
    def players(self) -> Players: ...

    @namespace()
    def accounts(self) -> Accounts: ...

    @namespace()
    def catalog(self) -> Catalog: ...


# ── Blocking Declarations ────────────────────────────────────────────────────

# The same API declared for a blocking client, as a representative subset.
# The second tree is ordinary code with no framework difference;
# ``docs/execution.md`` covers generating it rather than typing it twice.

class SyncWorlds(Resource[World]):
    """The worlds of one server, blocking."""

    PATH   = "/{server_id}/worlds"
    ERRORS = {404: WorldNotFoundError}

    @operation(OpMethod.GET, "/")
    def list(
        self,
        server_id: Annotated[str, Path()],
        limit:     Annotated[int, Query()] = 20,
    ) -> Page[World]: ...

    @operation(OpMethod.GET, "/{world_id}")
    def retrieve(self, server_id: str, world_id: str) -> World: ...

    @operation(
        OpMethod.GET,
        "/{world_id}/download",
        media_type = "application/zip",
    )
    def export(self, server_id: str, world_id: str) -> Stream: ...


class SyncServers(Namespace[Server]):
    """Every server, blocking."""

    PATH   = "/servers"
    ERRORS = {404: ServerNotFoundError}

    @resource()
    def worlds(self) -> SyncWorlds: ...

    @operation(OpMethod.GET, "/", auth=False)
    def list(
        self,
        status: Annotated[ServerStatus | None, Query()] = None,
        limit:  Annotated[int, Query()]                 = 20,
    ) -> Page[Server]: ...

    @operation(OpMethod.GET, "/{server_id}", auth=False)
    def retrieve(self, server_id: str) -> Server: ...


class Minecraft(Client):
    """The Minecraft API, blocking.

    Examples
    --------
    .. code-block:: python

        with Minecraft(auth=BearerAuth(token)) as mc:
            server = mc.servers.retrieve("srv_001")
    """

    HOST    = BASE_URL
    ADAPTER = PydanticAdapter

    @namespace()
    def servers(self) -> SyncServers: ...
