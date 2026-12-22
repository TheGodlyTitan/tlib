# Requests and Transport

## Request handling

Request handling prepares a request before it reaches the transport.

Potential responsibilities:

- URL construction.
- Path parameter substitution.
- Query parameter encoding.
- Header merging.
- Request body preparation.
- Content-type handling.
- Authentication application.
- Timeout configuration.
- Request configuration validation.

Request handling should not assume a particular SDK model or serialization library.

SDK developers should be able to provide ordinary Python data, pre-serialized content, or custom serialization behavior where needed.

## Transport

The transport executes HTTP requests.

Conceptual structure:

```text
Transport
├── SyncTransport
│   └── HTTPXTransport
└── AsyncTransport
    └── HTTPXAsyncTransport
```

Potential responsibilities:

- HTTP execution.
- Connection management and pooling.
- Timeouts.
- Redirect handling.
- Proxy configuration.
- TLS configuration.
- Streaming support.

## HTTPX

HTTPX is the intended default implementation because it provides both `httpx.Client` and `httpx.AsyncClient`.

The rest of Endpoint should avoid coupling every component directly to HTTPX-specific objects where a useful abstraction exists.

HTTPX should be the default transport implementation, not necessarily the only possible transport.

## Custom transports and dependency injection

Custom transports may be useful for:

- Tests and mock responses.
- Instrumentation.
- Specialized networking.
- Alternative HTTP implementations.
- Externally managed HTTPX clients.

The abstraction should remain proportional to the actual need. Avoid creating layers that simply forward every HTTPX method without adding useful separation.

## Streaming

Streaming support is a potential transport capability. Its sync and async behavior, response lifetime, and cleanup requirements need to be designed explicitly.

## Open design questions

- What is the public request abstraction?
- What transport interface is actually needed?
- How are externally managed clients injected?
- Does the response wrapper expose the underlying HTTPX response?
- How are streaming response lifetimes managed?
- Which HTTPX options belong in shared client configuration versus transport configuration?
