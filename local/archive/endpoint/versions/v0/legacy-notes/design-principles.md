# Design Principles

These principles should guide architectural and implementation decisions throughout Endpoint.

## 1. API agnostic

Endpoint must not contain API-provider-specific models, endpoints, schemas, or business logic.

## 2. Model agnostic

Endpoint must not require a particular data-modeling, validation, or serialization ecosystem.

SDK developers may choose Pydantic, msgspec, dataclasses, TypedDict, custom classes, or another approach.

Endpoint should not require SDK models to inherit from an Endpoint base class.

## 3. Reusable

Components should be suitable for multiple independent SDKs, not designed around the requirements of one integration.

## 4. Extensible

SDK developers should be able to customize behavior without modifying Endpoint itself.

Custom transports, authentication, serialization, and request behavior should be possible through deliberate extension points.

## 5. Composable

Prefer small components with clear responsibilities. Avoid combining unrelated concerns into one large client or manager.

## 6. Maintainable

Avoid abstractions that do not solve a demonstrated problem. Prefer straightforward implementations and clear ownership.

## 7. Type safe

Use Python type hints, protocols, generics, and structured interfaces where they improve correctness and usability.

## 8. Execution flexibility

Synchronous and asynchronous execution should both be first-class capabilities. Their concepts and configuration should be consistent, while their execution implementations remain appropriately separate.

## 9. Lightweight

Keep dependencies minimal. Every dependency should be justified by actual framework functionality.

## 10. Progressive complexity

A simple API integration should remain simple. Advanced capabilities such as middleware, retries, custom transports, and pagination should not be mandatory knowledge for basic use.

## Architectural boundaries

| Boundary | Rule |
|---|---|
| API agnosticism | Endpoint never knows which API it is communicating with. |
| Model agnosticism | Endpoint never dictates how data is represented or validated. |
| Transport independence | The framework is not permanently tied to HTTPX. |
| Execution independence | Sync and async share concepts, not necessarily execution code. |
| Extensibility | SDK developers can customize behavior without modifying Endpoint. |
| Scope discipline | Endpoint focuses on outbound HTTP API client infrastructure. |
| Simplicity | Advanced functionality should not complicate basic API usage. |

## Guiding principle

**Endpoint handles communication; SDK developers handle API behavior and data representation.**
