# transports.async_transport
Verdict: sound
Verified: 2026-12-23, 0 confirmed, 0 revised, 0 rejected

None.

## Elsewhere
None.

## Mutations
None. The module is a Protocol whose method bodies are `...`, so there is no behavior to mutate. `transports.checks` mutations 72 and 74 cover the `isinstance` checks that read it.

## Considered and kept
- The `Raises` section names `TransportError` only. The HTTPX transports also raise `RequestValidationError` and `ConfigurationError`, but the protocol states what a transport author must do, and `docs/guides/extending.md` says the same.
- `stream()` is not part of `AsyncTransport`. It is optional on purpose (package docstring), and `engine/hops.py` raises `ConfigurationError` when it is missing.
- `@runtime_checkable` compares method names only. `transports.checks` deals with that.

## Unproven
None.
