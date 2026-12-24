# Module: transports.async_transport

- Stage: verified
- File: endpoint/src/endpoint/transports/async_transport.py

## Considered

- The `Raises` section names `TransportError` only. The HTTPX transports also raise `RequestValidationError` and `ConfigurationError`, but the protocol states what a transport author must do, and `docs/guides/extending.md` says the same.
- `stream()` is not part of `AsyncTransport`. It is optional on purpose (package docstring), and `engine/hops.py` raises `ConfigurationError` when it is missing.
- `@runtime_checkable` compares method names only. `transports.checks` deals with that.

Every mutation tried is in `../original/modules/transports.async_transport.md`.

## Minor

- none

## Unproven

- none
