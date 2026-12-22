"""Holds the Minecraft reference client, declared against Endpoint.

The API is fictional and this package sends no real requests. Its value
is as a worked example: every operation here is called against the
fixtures in ``mock_data/``, so a change that breaks one shows up as a
failing test rather than as prose.

``endpoint.twin`` writes ``client.py``, the blocking tree, from this file.

What this file demonstrates, in order of appearance: resource nesting
three levels deep, path parameters inherited from a parent mount,
explicit `Annotated` markers, request and response models, generic
paginated envelopes, per-operation error maps, a declared success status,
void and binary responses, multipart upload, and public operations mixed
with authenticated ones on one component.
"""
from __future__ import annotations
# Any is read at runtime: it appears inside @operation's response=
# argument, which is a call rather than an annotation.
from typing import TYPE_CHECKING, Annotated, Any

from endpoint import (
    AsyncNamespace,
    AsyncStream,
    AsyncResource,
    AsyncClient,
    namespace,
    operation,
    PydanticAdapter,
    Response,
    resource,
    Query,
    Body,
    Path,
)

from .errors import (
    InventorySlotOccupiedError,
    ServerConflictError,
    ServerNotFoundError,
    WorldNotFoundError,
    MinecraftError,
    read_message,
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
    BanPlayer,
    ServerJob,
    Account,
    Player,
    Server,
    World,
    Page,
)


if TYPE_CHECKING:
    from collections.abc import Mapping


__all__ = (
    "AsyncMinecraft",
    "BASE_URL",
)


BASE_URL = "https://api.minecraft.com/v1"
"""The fictional host every operation here resolves against."""


def next_cursor(
    page: Page[Any], sent: Mapping[str, Any],
) -> dict[str, object] | None:
    """Return the cursor after this page, or `None` on the last."""
    cursor = page.pagination.next_cursor
    return None if cursor is None else {"cursor": cursor}


# ── Servers And What Is In One ───────────────────────────────────────────────

class AsyncWorlds(AsyncResource[World]):
    """The worlds belonging to one server.

    `PATH` carries ``{server_id}``, which the parent namespace supplies
    either from a call argument or from `bind`.
    """

    PATH   = "/{server_id}/worlds"
    ERRORS = {404: WorldNotFoundError}

    @operation.get("/", next_page=next_cursor)
    def list(
        self,
        server_id: Annotated[str, Path()],
        limit:     Annotated[int, Query()]        = 20,
        cursor:    Annotated[str | None, Query()] = None,
    ) -> Page[World]: ...

    @operation.post("/", status=201)
    def create(
        self,
        server_id: Annotated[str, Path()],
        body:      Annotated[CreateWorld, Body()],
    ) -> World: ...

    @operation.get("/{world_id}")
    def retrieve(self, server_id: str, world_id: str) -> World: ...

    @operation.delete("/{world_id}", status=204)
    def delete(self, server_id: str, world_id: str) -> None: ...

    @operation.get(
        
        "/{world_id}/download",
        response   = bytes,
        media_type = "application/zip",
    )
    def download(self, server_id: str, world_id: str) -> bytes:
        """Return the world archive as raw bytes."""
        ...

    @operation.get(
        
        "/{world_id}/download",
        media_type = "application/zip",
    )
    def export(self, server_id: str, world_id: str) -> AsyncStream:
        """Return the world archive unread, for one too large to hold."""
        ...


class AsyncServerPlayers(AsyncResource[Player]):
    """The players currently inside one server."""

    PATH = "/{server_id}/players"

    @operation.get("/", next_page=next_cursor)
    def list(
        self,
        server_id: str,
        limit:     Annotated[int, Query()]        = 20,
        cursor:    Annotated[str | None, Query()] = None,
    ) -> Page[Player]: ...

    @operation.get("/{player_id}")
    def retrieve(self, server_id: str, player_id: str) -> Player: ...

    @operation.post(
        
        "/{player_id}/ban",
        status = 200,
        errors = {409: ServerConflictError},
    )
    def ban(
        self,
        server_id: Annotated[str, Path()],
        player_id: Annotated[str, Path()],
        body:      Annotated[BanPlayer, Body()],
    ) -> dict[str, Any]: ...

    @operation.post("/{player_id}/unban")
    def unban(self, server_id: str, player_id: str) -> dict[str, Any]: ...


class AsyncServerSettingsResource(AsyncResource[ServerSettings]):
    """The configuration of one server."""

    PATH = "/{server_id}/settings"

    @operation.get("/")
    def retrieve(self, server_id: str) -> ServerSettings: ...

    @operation.patch("/")
    def update(
        self,
        server_id: Annotated[str, Path()],
        body:      Annotated[dict[str, Any], Body()],
    ) -> ServerSettings: ...


class AsyncServerStatisticsResource(AsyncResource[ServerStatistics]):
    """The counters of one server."""

    PATH = "/{server_id}/statistics"

    @operation.get("/")
    def retrieve(self, server_id: str) -> ServerStatistics: ...


class AsyncServers(AsyncNamespace[Server]):
    """Every server, and the resources hanging beneath one.

    `ERRORS` applies to this component and everything mounted under it,
    so a 404 anywhere below becomes `ServerNotFoundError` unless a child
    overrides it -- which `AsyncWorlds` does.
    """

    PATH   = "/servers"
    ERRORS = {404: ServerNotFoundError}

    @resource()
    def worlds(self) -> AsyncWorlds: ...

    @resource()
    def players(self) -> AsyncServerPlayers: ...

    @resource()
    def settings(self) -> AsyncServerSettingsResource: ...

    @resource()
    def statistics(self) -> AsyncServerStatisticsResource: ...

    @operation.get("/", auth=False, next_page=next_cursor)
    def list(
        self,
        status: Annotated[ServerStatus | None, Query()] = None,
        limit:  Annotated[int, Query()]                 = 20,
        cursor: Annotated[str | None, Query()]          = None,
    ) -> Page[Server]:
        """List public servers."""
        ...

    @operation.post(
        
        "/",
        status = 201,
        errors = {409: ServerConflictError},
    )
    def create(self, body: Annotated[CreateServer, Body()]) -> Server: ...

    @operation.get("/{server_id}", auth=False)
    def retrieve(self, server_id: str) -> Server: ...

    @operation.patch("/{server_id}")
    def update(
        self,
        server_id: Annotated[str, Path()],
        body:      Annotated[UpdateServer, Body()],
    ) -> Server: ...

    @operation.delete("/{server_id}", status=204)
    def delete(self, server_id: str) -> None: ...

    @operation.post(
        
        "/{server_id}/start",
        status = 202,
        errors = {409: ServerConflictError},
    )
    def start(self, server_id: str) -> ServerJob: ...

    @operation.post("/{server_id}/stop", status=202)
    def stop(self, server_id: str) -> ServerJob: ...

    @operation.post(
        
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

    @operation.post(
        
        "/{server_id}/icon",
        response = dict[str, Any],
        status   = 201,
    )
    def upload_icon(
        self,
        server_id: Annotated[str, Path()],
        body:      Annotated[Any, Body(media_type="multipart/form-data")],
    ) -> dict[str, Any]:
        """Upload a server icon as a multipart request."""
        ...

    @operation.get(
        
        "/{server_id}/logs",
        response = Response,
    )
    def logs(self, server_id: str) -> Response:
        """Return the raw response, for a caller reading headers itself."""
        ...


class AsyncInventory(AsyncResource[InventorySlot]):
    """One player's inventory slots."""

    PATH = "/{player_id}/inventory"

    @operation.get("/")
    def retrieve(self, player_id: str) -> dict[str, Any]: ...

    @operation.get("/items/{slot}")
    def slot(self, player_id: str, slot: int) -> InventorySlot: ...

    @operation.put(
        
        "/items/{slot}",
        errors = {409: InventorySlotOccupiedError},
    )
    def replace(
        self,
        player_id: Annotated[str, Path()],
        slot:      Annotated[int, Path()],
        body:      Annotated[dict[str, Any], Body()],
    ) -> InventorySlot: ...


class AsyncPlayers(AsyncNamespace[Player]):
    """Every player, independent of which server they are on."""

    PATH = "/players"

    @resource()
    def inventory(self) -> AsyncInventory: ...

    @operation.get("/", next_page=next_cursor)
    def list(
        self,
        server_id: Annotated[str | None, Query()] = None,
        search:    Annotated[str | None, Query()] = None,
        limit:     Annotated[int, Query()]        = 20,
        cursor:    Annotated[str | None, Query()] = None,
    ) -> Page[Player]: ...

    @operation.get("/{player_id}")
    def retrieve(self, player_id: str) -> Player: ...


class AsyncAccounts(AsyncNamespace[Account]):
    """Every user account."""

    PATH = "/accounts"

    @operation.get("/", next_page=next_cursor)
    def list(
        self,
        search: Annotated[str | None, Query()] = None,
        limit:  Annotated[int, Query()]        = 20,
        cursor: Annotated[str | None, Query()] = None,
    ) -> Page[Account]: ...

    @operation.get("/me")
    def current(self) -> Account: ...

    @operation.get("/{account_id}")
    def retrieve(self, account_id: str) -> Account: ...


class AsyncCatalog(AsyncNamespace[CatalogItem]):
    """Item, block and entity definitions.

    `AUTH` is false for the whole component, so none of its operations
    send credentials.
    """

    PATH = "/catalog"
    AUTH = False

    @operation.get("/items", next_page=next_cursor)
    def items(
        self,
        search: Annotated[str | None, Query()] = None,
        limit:  Annotated[int, Query()]        = 20,
        cursor: Annotated[str | None, Query()] = None,
    ) -> Page[CatalogItem]: ...

    @operation.get("/items/{item_id}")
    def item(self, item_id: str) -> CatalogItem:
        """Return one item definition.

        `item_id` is namespaced, as in ``minecraft:apple``. The colon is
        legal in a path segment and is sent as it is.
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

    ERROR_BASE = MinecraftError

    error_message = staticmethod(read_message)

    @namespace()
    def servers(self) -> AsyncServers: ...

    @namespace()
    def players(self) -> AsyncPlayers: ...

    @namespace()
    def accounts(self) -> AsyncAccounts: ...

    @namespace()
    def catalog(self) -> AsyncCatalog: ...
