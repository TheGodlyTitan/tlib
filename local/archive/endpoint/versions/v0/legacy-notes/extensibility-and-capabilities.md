# Extensibility and Optional Capabilities

Endpoint should support customization without requiring every SDK to use every extension point.

Advanced functionality should not make basic API usage complicated.

## Middleware

Middleware is a high-value extension capability to investigate.

Potential use cases:

- Add or modify headers.
- Log requests.
- Track request duration.
- Modify outgoing requests.
- Inspect incoming responses.
- Implement custom behavior around execution.

A coherent middleware pipeline may cover many use cases that would otherwise lead to disconnected callback systems.

The ordering, sync/async contract, and error behavior of middleware require deliberate design.

## Hooks

Hooks can expose specific lifecycle stages for custom behavior. Before adding a hook system, determine whether middleware already covers the required use cases.

Avoid overlapping extension mechanisms without a clear distinction.

## Retry handling

Retry behavior must consider:

- HTTP method and idempotency.
- Retryable status codes.
- Connection failures.
- Maximum attempts.
- Backoff strategies.
- `Retry-After` headers.

Automatic retries must not accidentally duplicate non-idempotent operations.

## Pagination

Pagination strategies differ across APIs:

- Offset-based.
- Page-number-based.
- Cursor-based.
- Link-header-based.

Endpoint may provide reusable pagination infrastructure, but SDK developers should define API-specific pagination behavior.

## Rate limiting

Rate limiting may control request frequency and help SDKs respect provider limits. It is a potential shared capability, but its policy and ownership need to be designed.

## Logging and instrumentation

Potential capabilities:

- Standardized request/response logging.
- Metrics.
- Tracing.
- Request duration measurement.
- Instrumentation hooks.

Logging must avoid exposing credentials, signed URLs, or sensitive request/response content by default.

## Caching

Caching should remain optional and outside fundamental request execution requirements.

SDK developers should be able to integrate their own cache without Endpoint requiring a particular storage implementation.

## Request batching

Batching may be useful for APIs that explicitly offer batch operations. It should not be treated as a universal HTTP behavior.

## Priorities discussed

| Capability | Suggested priority |
|---|---|
| Middleware | High |
| Hooks | High, subject to middleware design |
| Retry handling | High |
| Custom transports | High |
| Logging | Medium |
| Instrumentation | Medium |
| Rate limiting | Medium |
| Pagination | Medium |
| Caching integration | Low |
| Request batching | Low |

These are proposed priorities, not finalized commitments.
