"""Runs the Minecraft reference client against the packaged fixtures.

Every route is served by `from_manifest`, which reads the same
``manifest.json`` the example package ships, so these tests assert the
paths and parameters the framework actually built rather than a
restatement of them.
"""
from __future__ import annotations
from pathlib import Path as FilePath
import asyncio
import json

import pytest
from pydantic import BaseModel

from endpoint import (
    UnprocessableEntityError,
    RequestValidationError,
    ResponseDecodingError,
    ConfigurationError,
    HTTPStatusError,
    DefinitionError,
    BearerAuth,
    NotFoundError,
    RateLimitError,
    ApiKeyAuth,
    Response,
)
from endpoint.testing import (
    uncalled_operations,
    AsyncMockTransport,
    MockTransport,
    from_manifest,
    Route,
)
from endpoint.errors import status_error

from minecraft import (
    ServerNotFoundError,
    WorldNotFoundError,
    MinecraftError,
    AsyncMinecraft,
    CreateServer,
    ServerStatus,
    UpdateServer,
    CreateWorld,
    BanPlayer,
    Minecraft,
    Server,
    World,
)


PACKAGE  = FilePath(__file__).resolve().parents[1]
MANIFEST = PACKAGE / "mock_data" / "manifest.json"


def build_transport(is_async: bool = True):
    """Return a transport serving every manifest operation under ``/v1``.

    The manifest records fixture paths relative to the package root, not
    to its own directory, so `fixture_root` names the package.
    """
    return from_manifest(
        MANIFEST,
        base_path    = "/v1",
        is_async     = is_async,
        fixture_root = PACKAGE,
    )


@pytest.fixture
def transport():
    return build_transport(is_async=True)


@pytest.fixture
def client(transport):
    return AsyncMinecraft(transport=transport, auth=BearerAuth("test-token"))


def run(coro):
    """Run one coroutine to completion."""
    return asyncio.run(coro)


# ── Manifest Coverage ────────────────────────────────────────────────────────

OPERATIONS = {
    record["operation_id"]: record
    for record in json.loads(MANIFEST.read_text(encoding="utf-8"))["operations"]
}

CALLS = {
    "list_servers": lambda mc: mc.servers.list(ServerStatus.ONLINE, 1),
    "create_server": lambda mc: mc.servers.create(
        CreateServer(**sent("create_server")),
    ),
    "get_server": lambda mc: mc.servers.retrieve("srv_001"),
    "update_server": lambda mc: mc.servers.update(
        "srv_001", UpdateServer(**sent("update_server")),
    ),
    "delete_server": lambda mc: mc.servers.delete("srv_001"),
    "start_server": lambda mc: mc.servers.start("srv_003"),
    "stop_server": lambda mc: mc.servers.stop("srv_001"),
    "restart_server": lambda mc: mc.servers.restart("srv_001"),
    "upload_server_icon": lambda mc: mc.servers.upload_icon(
        "srv_001", {"icon": ("icon.png", b"PNG", "image/png")},
    ),
    "get_server_logs": lambda mc: mc.servers.logs("srv_001"),
    "list_server_players": lambda mc: mc.servers.players.list("srv_001"),
    "get_server_player": lambda mc: mc.servers.players.retrieve(
        "srv_001", "plr_001",
    ),
    "ban_server_player": lambda mc: mc.servers.players.ban(
        "srv_001", "plr_002", BanPlayer(**sent("ban_server_player")),
    ),
    "unban_server_player": lambda mc: mc.servers.players.unban(
        "srv_001", "plr_002",
    ),
    "list_worlds": lambda mc: mc.servers.worlds.list("srv_001"),
    "create_world": lambda mc: mc.servers.worlds.create(
        "srv_001", CreateWorld(**sent("create_world")),
    ),
    "get_world": lambda mc: mc.servers.worlds.retrieve("srv_001", "wld_001"),
    "delete_world": lambda mc: mc.servers.worlds.delete("srv_001", "wld_002"),
    "download_world": lambda mc: mc.servers.worlds.download(
        "srv_001", "wld_001",
    ),
    "get_server_settings": lambda mc: mc.servers.settings.retrieve("srv_001"),
    "update_server_settings": lambda mc: mc.servers.settings.update(
        "srv_001", sent("update_server_settings"),
    ),
    "get_server_statistics": lambda mc: mc.servers.statistics.retrieve(
        "srv_001",
    ),
    "list_players": lambda mc: mc.players.list(server_id="srv_001"),
    "get_player": lambda mc: mc.players.retrieve("plr_001"),
    "get_inventory": lambda mc: mc.players.inventory.retrieve("plr_001"),
    "get_inventory_slot": lambda mc: mc.players.inventory.slot("plr_001", 0),
    "replace_inventory_slot": lambda mc: mc.players.inventory.replace(
        "plr_001", 1, sent("replace_inventory_slot"),
    ),
    "list_accounts": lambda mc: mc.accounts.list(search="oak"),
    "get_current_account": lambda mc: mc.accounts.current(),
    "get_account": lambda mc: mc.accounts.retrieve("acc_001"),
    "list_catalog_items": lambda mc: mc.catalog.items(),
    "get_catalog_item": lambda mc: mc.catalog.item("minecraft:diamond_sword"),
}
"""One call per operation of the client but `export`, which streams."""


def sent(name: str) -> dict:
    """Return the request body the manifest records for one operation."""
    return json.loads(
        (PACKAGE / "mock_data" / "requests" / f"{name}.json").read_bytes(),
    )


def plain(value: object) -> object:
    """Return a decoded result as the JSON it was read from."""
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json", exclude_unset=True)
    return value


@pytest.mark.parametrize("name", CALLS)
def test_an_operation_matches_the_manifest(name, client, transport):
    recorded = OPERATIONS[name]
    answer   = recorded["response"]
    result   = run(CALLS[name](client))
    request  = transport.last

    assert request.method == recorded["method"]
    assert request.path   == "/v1" + recorded["example_path"]
    for key, value in recorded.get("example_query", {}).items():
        assert request.query_map[key] == [str(value)]
    assert ("Authorization" in request.headers) == (
        recorded["auth"] == "bearer"
    )
    body = recorded.get("request", {})
    if body.get("content_type") == "application/json":
        assert body["fixture"].endswith(f"/{name}.json")
        assert request.json() == {**request.json(), **sent(name)}

    if answer["fixture"] is None:
        assert result is None
        return
    held = (PACKAGE / answer["fixture"]).read_bytes()
    if isinstance(result, Response):
        result = result.json()
    if isinstance(result, bytes):
        assert result == held
    else:
        assert plain(result) == json.loads(held)


def test_every_declared_operation_is_called(client):
    """A new operation has to be added to `CALLS`."""
    async def go():
        for call in CALLS.values():
            await call(client)

    run(go())
    [left] = uncalled_operations(client)
    assert left.name == "servers.worlds.export"     # opened as a stream below


@pytest.mark.parametrize("path, listing", [
    ("/servers", lambda mc: mc.servers.list),
    ("/servers/s/worlds", lambda mc: mc.servers.worlds.bind(server_id="s").list),
    ("/servers/s/players", lambda mc: mc.servers.players.bind(server_id="s").list),
    ("/players", lambda mc: mc.players.list),
    ("/accounts", lambda mc: mc.accounts.list),
    ("/catalog/items", lambda mc: mc.catalog.items),
])
def test_every_listing_follows_its_cursor(path, listing):
    transport = AsyncMockTransport()
    transport.script(*(
        Route.json("GET", f"/v1{path}", {
            "data":       [],
            "pagination": {"has_more": bool(cursor), "next_cursor": cursor},
        })
        for cursor in ("cur_2", None)
    ))
    call = listing(AsyncMinecraft(transport=transport, auth=BearerAuth("t")))

    async def go():
        return [page async for page in call.pages(limit=5)]

    assert len(run(go())) == 2
    assert transport.last.query_map == {"limit": ["5"], "cursor": ["cur_2"]}


# ── Path Resolution ──────────────────────────────────────────────────────────

def test_retrieve_builds_the_declared_path(client, transport):
    async def go():
        return await client.servers.retrieve("srv_001")

    server = run(go())
    assert isinstance(server, Server)
    assert server.id == "srv_001"
    assert transport.last.path == "/v1/servers/srv_001"


def test_nested_resource_inherits_the_parent_path(client, transport):
    async def go():
        return await client.servers.worlds.retrieve("srv_001", "wld_001")

    world = run(go())
    assert isinstance(world, World)
    assert transport.last.path == "/v1/servers/srv_001/worlds/wld_001"


def test_three_segment_action_path(client, transport):
    async def go():
        return await client.servers.players.ban(
            "srv_001", "plr_002", BanPlayer(reason="griefing"),
        )

    run(go())
    assert transport.last.path == "/v1/servers/srv_001/players/plr_002/ban"


def test_literal_path_wins_over_a_placeholder_sibling(client, transport):
    async def go():
        return await client.accounts.current()

    run(go())
    assert transport.last.path == "/v1/accounts/me"


def test_namespaced_id_keeps_its_colon(client, transport):
    """RFC 3986 allows ``:`` in a path segment; encoding it breaks the API."""
    async def go():
        return await client.catalog.item("minecraft:diamond_sword")

    run(go())
    assert transport.last.path == "/v1/catalog/items/minecraft:diamond_sword"


# ── Binding ──────────────────────────────────────────────────────────────────

def test_bind_fixes_a_path_parameter(client, transport):
    async def go():
        server = client.servers.worlds.bind(server_id="srv_001")
        return await server.retrieve("srv_001", "wld_001")

    run(go())
    assert transport.last.path == "/v1/servers/srv_001/worlds/wld_001"


def test_bind_makes_no_request(client, transport):
    client.servers.worlds.bind(server_id="srv_001")
    assert transport.calls == []


def test_bind_returns_an_independent_copy(client):
    worlds = client.servers.worlds
    first  = worlds.bind(server_id="srv_001")
    second = worlds.bind(server_id="srv_002")

    assert first.bound["server_id"]  == "srv_001"
    assert second.bound["server_id"] == "srv_002"
    assert worlds.bound == {}


def test_bind_rejects_an_undeclared_parameter(client):
    with pytest.raises(DefinitionError, match="no path parameter"):
        client.servers.worlds.bind(nonsense="x")


# ── Query Parameters ─────────────────────────────────────────────────────────

def test_query_parameters_are_sent(client, transport):
    async def go():
        return await client.servers.list(status=ServerStatus.ONLINE, limit=1)

    run(go())
    assert transport.last.query_map == {"status": ["online"], "limit": ["1"]}


def test_none_query_parameters_are_omitted(client, transport):
    async def go():
        return await client.servers.list(limit=20)

    run(go())
    assert "status" not in transport.last.query_map
    assert "cursor" not in transport.last.query_map


def test_declared_defaults_are_sent(client, transport):
    async def go():
        return await client.servers.list()

    run(go())
    assert transport.last.query_map["limit"] == ["20"]


# ── Authentication ───────────────────────────────────────────────────────────

def test_authenticated_operation_sends_the_token(client, transport):
    async def go():
        return await client.servers.delete("srv_001")

    run(go())
    assert transport.last.headers["Authorization"] == "Bearer test-token"


def test_public_operation_sends_no_token(client, transport):
    async def go():
        return await client.servers.retrieve("srv_001")

    run(go())
    assert "Authorization" not in transport.last.headers


def test_component_level_auth_false_applies_to_every_operation(
    client, transport,
):
    async def go():
        return await client.catalog.items(limit=20)

    run(go())
    assert "Authorization" not in transport.last.headers


def test_api_key_auth_in_a_query_parameter():
    transport = AsyncMockTransport([
        Route("DELETE", "/v1/servers/srv_001", 204),
    ])
    client = AsyncMinecraft(
        transport = transport,
        auth      = ApiKeyAuth("secret", name="X-Api-Key", location="query"),
    )

    run(client.servers.delete("srv_001"))
    assert transport.last.query_map == {"X-Api-Key": ["secret"]}
    assert "X-Api-Key" not in transport.last.headers


# ── Bodies ───────────────────────────────────────────────────────────────────

def test_request_body_is_encoded_as_json(client, transport):
    async def go():
        return await client.servers.worlds.create(
            "srv_001",
            CreateWorld(name="Nether Expansion", dimension="nether"),
        )

    run(go())
    sent = transport.last.json()
    assert sent["name"]      == "Nether Expansion"
    assert sent["dimension"] == "nether"


def test_body_sets_the_content_type(client, transport):
    async def go():
        return await client.servers.worlds.create(
            "srv_001",
            CreateWorld(name="W"),
        )

    run(go())
    assert transport.last.headers["Content-Type"] == "application/json"


# ── Response Handling ────────────────────────────────────────────────────────

def test_paginated_envelope_decodes_into_a_generic_page(client):
    async def go():
        return await client.servers.list(status=ServerStatus.ONLINE, limit=1)

    page = run(go())
    assert len(page) == 1
    assert isinstance(page.data[0], Server)
    assert page.pagination.has_more is True
    assert page.pagination.next_cursor == "cur_servers_2"


def test_void_operation_returns_none(client):
    async def go():
        return await client.servers.delete("srv_001")

    assert run(go()) is None


def test_binary_operation_returns_bytes(client):
    async def go():
        return await client.servers.worlds.download("srv_001", "wld_001")

    payload = run(go())
    assert isinstance(payload, bytes)
    assert payload[:2] == b"PK"


def test_response_model_returns_the_raw_response(client):
    async def go():
        return await client.servers.logs("srv_001")

    response = run(go())
    assert isinstance(response, Response)
    assert response.status_code == 200


def test_declared_status_is_enforced(client, transport):
    transport.add(Route.json("POST", "/v1/servers/srv_003/start", {}, status=200))

    async def go():
        return await client.servers.start("srv_003")

    with pytest.raises(HTTPStatusError) as caught:
        run(go())
    assert caught.value.status_code == 200


# ── Errors ───────────────────────────────────────────────────────────────────

def error_body(name: str) -> bytes:
    return (MANIFEST.parent / "errors" / name).read_bytes()


def test_component_error_map_applies(transport):
    transport.add(Route(
        method  = "GET",
        path    = "/v1/servers/missing",
        status  = 404,
        content = error_body("404.json"),
        headers = {"content-type": "application/json"},
    ))
    client = AsyncMinecraft(transport=transport, auth=BearerAuth("t"))

    async def go():
        return await client.servers.retrieve("missing")

    with pytest.raises(ServerNotFoundError) as caught:
        run(go())

    assert caught.value.code       == "SERVER_NOT_FOUND"
    assert caught.value.request_id == "req_404"
    assert str(caught.value).endswith(f"404: {caught.value.detail}")
    assert isinstance(caught.value, NotFoundError)


@pytest.mark.parametrize("status", [
    400, 401, 403, 404, 409, 422, 429, 500, 503,
])
def test_every_documented_status_is_a_minecraft_error(status):
    body      = json.loads(error_body(f"{status}.json"))
    transport = AsyncMockTransport([
        Route.json("GET", "/v1/accounts/me", body, status),
    ])
    client = AsyncMinecraft(
        transport=transport, auth=BearerAuth("t"), retry=None,
    )
    with pytest.raises(MinecraftError) as caught:
        run(client.accounts.current())

    assert isinstance(caught.value, status_error(status))
    assert caught.value.code       == body["error"]["code"]
    assert caught.value.request_id == body["error"]["request_id"]


def test_child_error_map_overrides_its_parent(transport):
    transport.add(Route(
        method  = "GET",
        path    = "/v1/servers/srv_001/worlds/missing",
        status  = 404,
        content = error_body("404.json"),
        headers = {"content-type": "application/json"},
    ))
    client = AsyncMinecraft(transport=transport, auth=BearerAuth("t"))

    async def go():
        return await client.servers.worlds.retrieve("srv_001", "missing")

    with pytest.raises(WorldNotFoundError):
        run(go())


def test_rate_limit_exposes_retry_after(transport):
    transport.add(Route(
        method  = "GET",
        path    = "/v1/servers/srv_001",
        status  = 429,
        content = error_body("429.json"),
        headers = {"content-type": "application/json", "retry-after": "30"},
    ))
    client = AsyncMinecraft(transport=transport)

    async def go():
        return await client.servers.retrieve("srv_001")

    with pytest.raises(RateLimitError) as caught:
        run(go())

    assert caught.value.retry_after == 30.0


def test_validation_error_carries_the_body(transport):
    transport.add(Route(
        method  = "POST",
        path    = "/v1/servers",
        status  = 422,
        content = error_body("422.json"),
        headers = {"content-type": "application/json"},
    ))
    client = AsyncMinecraft(transport=transport, auth=BearerAuth("t"))

    async def go():
        return await client.servers.create(
            CreateServer(name="x"),
        )

    with pytest.raises(UnprocessableEntityError) as caught:
        run(go())

    assert caught.value.body["error"]["code"] == "VALIDATION_FAILED"


# ── Argument Validation ──────────────────────────────────────────────────────

def test_missing_required_argument_never_reaches_the_network(
    client, transport,
):
    async def go():
        return await client.servers.worlds.retrieve("srv_001")

    with pytest.raises(RequestValidationError, match="missing required"):
        run(go())

    assert transport.calls == []


def test_unexpected_keyword_is_rejected(client, transport):
    async def go():
        return await client.servers.retrieve("srv_001", nonsense=1)

    with pytest.raises(RequestValidationError, match="unexpected argument"):
        run(go())

    assert transport.calls == []


# ── Both Execution Modes ─────────────────────────────────────────────────────

def test_blocking_client_resolves_the_same_path():
    transport = build_transport(is_async=False)
    with Minecraft(transport=transport, auth=BearerAuth("t")) as mc:
        server = mc.servers.retrieve("srv_001")

    assert isinstance(server, Server)
    assert transport.last.path == "/v1/servers/srv_001"


def test_blocking_and_async_build_identical_requests():
    sync_transport  = build_transport(is_async=False)
    async_transport = build_transport(is_async=True)

    with Minecraft(transport=sync_transport, auth=BearerAuth("t")) as mc:
        mc.servers.worlds.retrieve("srv_001", "wld_001")

    async def go():
        client = AsyncMinecraft(transport=async_transport, auth=BearerAuth("t"))
        await client.servers.worlds.retrieve("srv_001", "wld_001")

    run(go())

    assert sync_transport.last.path  == async_transport.last.path
    assert sync_transport.last.query == async_transport.last.query


def test_async_transport_on_a_blocking_client_is_rejected():
    with pytest.raises(ConfigurationError, match="coroutine function"):
        Minecraft(transport=AsyncMockTransport())


def test_blocking_transport_on_an_async_client_is_rejected():
    with pytest.raises(ConfigurationError, match="not a coroutine"):
        AsyncMinecraft(transport=MockTransport())


# ── Lifecycle ────────────────────────────────────────────────────────────────

def test_closed_client_refuses_to_send():
    transport = build_transport(is_async=False)
    client    = Minecraft(transport=transport)
    client.close()

    with pytest.raises(ConfigurationError, match="closed"):
        client.servers.retrieve("srv_001")


def test_closing_twice_is_safe():
    client = Minecraft(transport=build_transport(is_async=False))
    client.close()
    client.close()
    assert client.closed is True


def test_a_world_is_streamed_without_being_held(client, transport):
    worlds = client.servers.worlds

    async def go():
        held = await worlds.download("srv_001", "wld_001")
        async with await worlds.export("srv_001", "wld_001") as stream:
            return held, b"".join([chunk async for chunk in stream])

    held, streamed = asyncio.run(go())
    assert streamed == held
    assert transport.streams[-1].closed


def test_a_page_is_not_taken_for_a_world():
    page      = Route("GET", "/v1/servers/s/worlds/w/download", 200,
                      b"<html>", {"content-type": "text/html"})
    transport = AsyncMockTransport([page])
    worlds    = AsyncMinecraft(transport=transport).servers.worlds
    with pytest.raises(ResponseDecodingError, match="text/html"):
        asyncio.run(worlds.export("s", "w"))
    assert transport.streams[0].closed


def test_server_pages_follow_the_cursor():
    responses = PACKAGE / "mock_data" / "responses"
    pages = [
        json.loads((responses / f"{name}.json").read_text(encoding="utf-8"))
        for name in ("list_servers", "list_servers_page_2")
    ]
    transport = AsyncMockTransport()
    transport.script(*(
        Route.json("GET", "/v1/servers", page) for page in pages
    ))
    api = AsyncMinecraft(transport=transport)

    async def go():
        return [page async for page in api.servers.list.pages(limit=1)]

    assert len(asyncio.run(go())) == 2
    cursor = pages[0]["pagination"]["next_cursor"]
    assert ("cursor", cursor) in transport.last.query
