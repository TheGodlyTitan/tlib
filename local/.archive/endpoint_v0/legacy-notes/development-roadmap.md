# Development Roadmap

This roadmap is a proposed order of work, not a finalized implementation commitment.

The goal is to establish a small, coherent foundation first, validate it through SDK integration, and add optional capabilities only when justified.

## Stage 1 — Fundamental infrastructure

- [ ] Client and lifecycle management.
- [ ] Synchronous and asynchronous execution.
- [ ] Configuration.
- [ ] Host management.
- [ ] Namespaces.
- [ ] Endpoint definitions.
- [ ] Request construction.
- [ ] Transport abstraction.
- [ ] HTTPX integration.
- [ ] Response handling.
- [ ] Generic exception hierarchy.
- [ ] Authentication interfaces.
- [ ] Sync and async testing infrastructure.

## Stage 2 — Extensibility and reliability

- [ ] Middleware.
- [ ] Hooks, if not adequately covered by middleware.
- [ ] Retry mechanisms.
- [ ] Custom authentication.
- [ ] Serialization/deserialization hooks.
- [ ] Custom transport support.
- [ ] Logging.
- [ ] Testing utilities and mock transports.

## Stage 3 — Additional capabilities

- [ ] Pagination infrastructure.
- [ ] Rate limiting.
- [ ] Instrumentation.
- [ ] Optional caching integration.
- [ ] Streaming enhancements.
- [ ] Request batching support.

## Validation through SDK integration

Endpoint should be validated against more than one API structure before its abstractions are considered stable.

Scrydex is a natural initial integration target.

The integration should validate that:

- The SDK can configure its API host.
- API resources can be organized into namespaces.
- Endpoint definitions can represent Scrydex operations.
- Authentication can be supplied without Scrydex-specific logic in Endpoint.
- HTTP responses can be returned without requiring Pydantic or another model library.
- The SDK resource layer can extract API-specific response envelopes and construct its own models.
- Sync and async execution can be used independently.
- Custom behavior can be introduced without modifying Endpoint internals.

A second, deliberately different mock or real API integration would help verify that the framework is genuinely API-agnostic.

## Development discipline

Do not implement every listed capability before validating the foundation. Use integration feedback to identify missing abstractions and remove unnecessary ones.
