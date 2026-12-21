# Execution modes

Endpoint supports blocking and awaited execution as first-class modes.
Declarations are shared; execution is split.

## The split

```text
Declaration (one set of rules, mode-free)
    paths · parameter binding · error maps · response models
        │
        ├── Client      ──> SyncTransport  ──> httpx.Client
        └── AsyncClient ──> AsyncTransport ──> httpx.AsyncClient
```

Roughly ninety percent of the framework is mode-free and written once:
`paths.py`, `params.py`, `binding.py`, `pipeline.py`, `request.py`,
`response.py`, `errors.py`, `auth.py`, `adapters.py`. Only three things
differ between modes:

| Module | What differs |
|---|---|
| `client.py` | `Client` vs `AsyncClient` -- one `close()` awaits |
| `transport.py` | Two protocols and two HTTPX implementations |
| `operations.py` | `Operation` returns `T`; `AsyncOperation` returns a coroutine |

`build_request` and `process_response` neither block nor await, which is
what lets both operation descriptors share them.

## Why declarations are written per mode

An SDK declares its API twice to serve both modes. That is a real cost,
and it is not an oversight.

Python has no conditional type. One declaration cannot resolve to
`Page[Card]` under a blocking client and `Coroutine[Any, Any, Page[Card]]`
under an async one, because expressing that needs a type-level function
from a mode parameter to a return type. Neither mypy nor pyright can do
it, and a `Protocol` that is both awaitable and callable types one of the
two modes as a lie.

What was tried, and what each produced:

| Approach | Result |
|---|---|
| One decorator, mode as a class type parameter | The parameter is inert. Both checkers reveal the wrapper type, not `Page[Card]` |
| An awaitable-and-callable `Protocol` return | Types one mode correctly and the other wrongly |
| Two decorators, two component bases | Both checkers reveal the exact type in both modes |

The third is what ships. `typecheck.py` holds the assertions, and both
checkers agree on every one.

## What the mode split costs an SDK

Only the declaration classes, and they are inert: a path, a signature, a
return annotation. No logic is duplicated, because no logic lives in a
declaration.

```python
class Worlds(AsyncResource[World]):
    PATH = "/{server_id}/worlds"

    @async_operation(OpMethod.GET, "/{world_id}")
    def retrieve(self, server_id: str, world_id: str) -> World: ...


class SyncWorlds(Resource[World]):
    PATH = "/{server_id}/worlds"

    @operation(OpMethod.GET, "/{world_id}")
    def retrieve(self, server_id: str, world_id: str) -> World: ...
```

Three tokens differ: the base class, the decorator, and the class name.

## Generating the second tree

Codegen SDKs -- anything Stainless or Speakeasy builds, and the OpenAI and
Anthropic clients -- emit two complete parallel trees, because duplication
costs nothing when a generator writes it. Endpoint is hand-written, so the
same trick needs a small generator of its own.

`httpcore`, `elastic-transport` and `urllib3` solve it with `unasync`: the
async source is the one a human maintains, and a build step strips `async`
and `await` to produce the sync twin. The same transformation applied to
Endpoint declarations is three substitutions:

| Async | Sync |
|---|---|
| `AsyncNamespace` | `Namespace` |
| `AsyncResource` | `Resource` |
| `@async_operation` | `@operation` |

No statement rewriting is needed, because a declaration body is `...`.

**Not implemented.** See `ISSUES.md` issue 1. Until it exists, an SDK
needing both modes writes both trees, and an SDK needing one writes one.
Most need one.

## Mode mismatches are caught early

Two kinds, both reported before a request is built.

A decorator on the wrong base raises `DefinitionError` while the class is
being defined:

```python
class Bad(AsyncNamespace[dict]):
    @operation(OpMethod.GET, "/")        # DefinitionError
    def go(self) -> dict: ...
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
and no blocking call runs inside an async path. Whoever owns the loop
keeps owning it.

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
