# Scope Boundaries

## Core scope

Endpoint is primarily an outbound HTTP API client foundation.

Its core scope includes:

- Synchronous HTTP communication.
- Asynchronous HTTP communication.
- Client configuration and lifecycle.
- Host and URL management.
- Namespaces and endpoint definitions.
- Request construction and execution.
- Authentication mechanisms.
- Response handling.
- Generic error infrastructure.
- Interchangeable transport implementations.

## Webhooks

Webhooks are primarily an inbound integration mechanism: an external service sends HTTP requests to an application's server.

Potential webhook utilities include:

- Signature verification.
- Payload validation.
- Event identification.
- Timestamp validation.
- Replay protection.
- Event deserialization.

However, hosting webhook endpoints, managing HTTP servers, and receiving events are outside Endpoint's responsibilities.

**Direction:** Keep webhook hosting and inbound event handling outside Endpoint. Reusable verification utilities could be implemented in a separate optional package or in individual SDKs.

## WebSockets

WebSockets use persistent, bidirectional connections and introduce a different communication model.

They require additional infrastructure:

- Connection lifecycle.
- Reconnection strategies.
- Heartbeats and ping/pong.
- Message serialization.
- Connection authentication.
- Subscription management.
- Concurrent message handling.
- Connection state management.

**Direction:** Exclude WebSocket functionality from Endpoint. If needed, implement it as a separate client or package that can share carefully selected configuration, authentication, and type infrastructure.

## Potential ecosystem

```text
Shared Client Infrastructure
    ├── Endpoint
    │     └── Outbound HTTP communication
    │
    ├── WebSocket Client (separate)
    │     └── Persistent bidirectional communication
    │
    └── Webhook Utilities (separate)
          └── Inbound event verification and processing
```

## Explicit exclusions

Endpoint is not intended to be:

- A replacement for HTTPX.
- An API server or web framework.
- An API specification generator.
- A collection of API-specific integrations.
- A data modeling or validation framework.
- A database or persistence framework.
- A business logic framework.
- A webhook hosting framework.
- A WebSocket framework.

Some excluded capabilities may be supported through extension points or separate packages.
