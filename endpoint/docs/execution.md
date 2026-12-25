# Execution modes

Endpoint supports blocking and awaited execution as first-class modes.
Declarations are shared; execution is split.

## The split

```text
Declaration (one set of rules, mode-free)
    paths · parameter binding · error maps · response models
        │
        ├── Client      ──> SyncTransport  ──> httpx2.Client
        └── AsyncClient ──> AsyncTransport ──> httpx2.AsyncClient
```

Everything else is mode-free and written once, retries, redirects,
deadlines and caching included: `engine/` holds them in a generator that
yields each step, and a driver per mode runs the steps. Only these
differ:

| Package | What differs |
|---|---|
| `clients/` | `Client` vs `AsyncClient` -- one `close()` awaits |
| `transports/` | Two protocols and two HTTPX implementations |
| `operations/` | `Caller` returns `T`; `AsyncCaller` returns a coroutine |
| `engine/drivers.py` | `run_sync` calls each step; `run_async` also awaits it |
| `messages/`, `pagination/` | An iterator, and an async iterator |
| `components/`, `cache/`, `testing/` | A class per mode |

`plan_call` and `process_response` neither block nor await, which is what
lets both callers share them.

## Why components are written per mode

An SDK declares its API twice to serve both modes. That is a real cost,
and it is not an oversight.

The operations alone could be shared. Their types can be written so that
one declaration resolves to `Page[Card]` under a blocking client and
`Coroutine[Any, Any, Page[Card]]` under an awaited one: the component
takes its mode as a type parameter, and `Operation.__get__` is overloaded
on the component it is read from. mypy and pyright both accept it.

A component may also hold ordinary methods that call its operations, and
those cannot be shared. One body cannot both block and await:

```python
async def restart_if_online(self, server_id: str) -> ServerJob | None:
    server = await self.retrieve(server_id)
```

A shared component could not hold that method, so an SDK that needs one
would still need two trees. What else was tried, and what each produced:

| Approach | Result |
|---|---|
| Mode as a type parameter, `__get__` not overloaded | Both checkers reveal the wrapper type, not `Page[Card]` |
| An awaitable-and-callable `Protocol` return | Types one mode correctly and the other wrongly |
| Mode read from `def` or `async def` | Rejects an awaited declaration written `def`, which is allowed |
| Two component bases, one decorator | Both checkers reveal the exact type in both modes |

The last is what ships. An awaited declaration may be written `def` or
`async def`; both type as a coroutine of the declared result.
`typecheck.py` holds the assertions, and both checkers agree on every one.

## What the mode split costs an SDK

Mostly the declaration classes, and they are inert: a path, a signature, a
return annotation.

```python
class AsyncWorlds(AsyncResource[World]):
    PATH = "/{server_id}/worlds"

    @operation.get("/{world_id}")
    def retrieve(self, server_id: str, world_id: str) -> World: ...


class Worlds(Resource[World]):
    PATH = "/{server_id}/worlds"

    @operation.get("/{world_id}")
    def retrieve(self, server_id: str, world_id: str) -> World: ...
```

Two tokens differ: the base class and the class name.

## Generating the second tree

Codegen SDKs -- anything Stainless or Speakeasy builds, and the OpenAI and
Anthropic clients -- emit two complete parallel trees, because duplication
costs nothing when a generator writes it. Endpoint is hand-written, so the
same trick needs a small generator of its own.

`python -m endpoint.twin aio.py client.py` writes it. The awaited module
is the one a human maintains; the generator drops `async` and `await` and
the `Async` prefix, helper methods included. `--check` exits 1 when the
twin is out of date. `httpcore` and `elastic-transport` do the same with
`unasync`.

The `github`, `httpbin` and `minecraft` examples are built this way. An SDK needing one
mode writes one tree, which is most of them.

## Mode mismatches are caught early

Three kinds, all reported before a request is built.

An `async def` on a blocking component raises `DefinitionError` while the
class is being defined:

```python
class Bad(Resource[dict]):
    @operation.get("/")
    async def go(self) -> dict: ...      # DefinitionError
```

A component mounted where calls run in the other mode raises
`DefinitionError` when the mount is first read:

```python
class Shop(Client):
    @mount()
    def orders(self) -> AsyncOrders: ...

Shop().orders                            # DefinitionError
```

A transport on the wrong client raises `ConfigurationError` in the
constructor:

```python
Client(transport=AsyncHTTPXTransport())      # ConfigurationError
AsyncClient(transport=HTTPXTransport())      # ConfigurationError
```

The check reads whether `send` is a coroutine function rather than using
`isinstance`. `runtime_checkable` compares method names alone, and both
transports declare `send` and `close`, so a protocol check cannot separate
them.

## Event loops

`AsyncClient` never creates, closes or otherwise touches an event loop,
and makes no blocking call of its own. Whoever owns the loop keeps owning it.

Use an `AsyncClient` in one event loop only. Its open connections and its
renewal lock belong to the loop that first used them, so a second
`asyncio.run` with the same client can raise `RuntimeError`. Make the client
inside the function you give to `asyncio.run`.

What you pass in may block. `SQLiteCache` does: each read and write runs on
the loop, so a slow disk or a locked file holds up other tasks. Wrap it in an
`AsyncCache` that calls it through `asyncio.to_thread` where that matters.
Hooks also run on the loop.

## Testing both modes

`MockTransport` and `AsyncMockTransport` are siblings over a shared
`MockRouter`, not parent and child -- one awaits and the other does not,
so neither can stand in for the other. The router holds all the routing
and recording, which is what lets one set of fixtures verify both
surfaces:

```python
def test_both_modes_build_identical_requests():
    sync_transport  = build_transport(is_async=False)
    async_transport = build_transport(is_async=True)

    with Minecraft(transport=sync_transport) as mc:
        mc.servers.worlds.retrieve("srv_001", "wld_001")

    async def go():
        client = AsyncMinecraft(transport=async_transport)
        await client.servers.worlds.retrieve("srv_001", "wld_001")

    asyncio.run(go())
    assert sync_transport.last.path == async_transport.last.path
```
