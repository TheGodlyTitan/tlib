# Module: engine.runtime

- Stage: verified
- File: endpoint/src/endpoint/engine/runtime.py

## Considered

- `plans: dict[Any, Any]` is loose on purpose, to avoid an import loop (decisions).
- The class docstring leaves `adapter`, `auth`, `headers` and `timeout` out of Attributes. Their names and types say what they are.
- `renewal` defaults to a thread lock. Only the clients build a `Runtime`, and the async one passes its own.

Every mutation tried is in `../original/modules/engine.runtime.md`.

## Minor

- none

## Unproven

- none
