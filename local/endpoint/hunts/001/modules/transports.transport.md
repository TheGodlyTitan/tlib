# Module: transports.transport

- Stage: verified
- File: endpoint/src/endpoint/transports/transport.py

## Considered

- The `Raises` section names `TransportError` only. The HTTPX transports also raise `RequestValidationError` and `ConfigurationError`, but the protocol states what a transport author must do, and `docs/guides/extending.md` says the same.
- `stream()` is not part of `SyncTransport`. It is optional on purpose (package docstring), and `engine/hops.py` raises `ConfigurationError` when it is missing.
- `@runtime_checkable` compares method names only. `transports.checks` deals with that.

Every mutation tried is in `../original/modules/transports.transport.md`.

## Minor

- none

## Unproven

- none
