# Client and Execution Models

## Client responsibilities

The client is the public entry point and coordinator for API communication.

Potential responsibilities:

- Client configuration and initialization.
- Ownership or coordination of shared components.
- Synchronous or asynchronous request execution.
- Lifecycle management and resource cleanup.
- Context manager support.
- Dependency injection, including externally managed HTTPX clients.

## Sync and async support

Endpoint should support both synchronous and asynchronous clients from the beginning.

Both should be first-class execution models with equivalent capabilities and consistent configuration conventions.

Conceptual synchronous usage:

```python
from endpoint import APIClient

with APIClient(host="https://api.example.com") as client:
    response = client.get("/users/123")
```

Conceptual asynchronous usage:

```python
from endpoint import AsyncAPIClient

async with AsyncAPIClient(host="https://api.example.com") as client:
    response = await client.get("/users/123")
```

These examples are illustrative. Public names and interfaces are not finalized.

## Architectural guidance

- Keep sync and async execution implementations separate.
- Share common concepts, configuration, endpoint definitions, and infrastructure where practical.
- Use separate synchronous and asynchronous transports.
- Do not build one universal client that dynamically switches between blocking and awaitable behavior.
- Support context managers and asynchronous context managers.
- Allow externally managed HTTPX clients or transports to be injected.
- Do not silently create or manage event loops inside the library.
- Do not perform blocking operations inside asynchronous execution paths.

## Conceptual structure

```text
Client
  ├── SyncAPIClient
  │     └── SyncTransport
  │           └── HTTPX Client
  │
  └── AsyncAPIClient
        └── AsyncTransport
              └── HTTPX AsyncClient
```

## Open design questions

- Should the client be concrete, abstract, or extensible through composition?
- What exactly does the public client own?
- How are externally managed HTTPX clients injected?
- How are sync and async configurations kept consistent?
- What happens when a client is closed?
- How are shared components created and disposed of?
