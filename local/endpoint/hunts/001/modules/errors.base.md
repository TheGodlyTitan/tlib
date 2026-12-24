# Module: errors.base

- Stage: verified
- File: endpoint/src/endpoint/errors/base.py

## Considered

- The docstring says "every error this framework raises" (also `docs/reference.md:125` and `docs/guides/errors.md:3`). A search for `raise` of built-in exceptions found these, and each is right:
  - `testing/router.py:185` raises `AssertionError`. It is a test assertion helper and its docstring says so.
  - `twin.py:78` and `:86` raise `ValueError`. It is a code generator tool, the docstring lists it, and `main` catches it.
  - `adapters/dumping.py:52-53` raise `TypeError`. It is a `json.dumps` default hook, and both adapters' `encode` turn it into `RequestEncodingError`.
  - `NotImplementedError` in `binding/declaration.py`, `clients/base.py`, `params/base.py` marks abstract methods. `messages/query.py:132` is an unreachable guard.
  - `adapters/mismatch.py` defines `Mismatch(ValueError)`. It is internal, and `StdlibAdapter` turns it into `ResponseValidationError`.

  This check covered explicit `raise` statements only. Built-in errors that escape from a call are for the review of the module that makes the call.
- `EndpointError` has no `__init__` or attributes. No caller needs shared state: `except EndpointError` (`operations/base.py:377` and `:404`, `examples/scrydex/errors.py:65`) is its whole use.
- `from __future__ import annotations` does nothing in a module with no annotations. It is a harmless header shared with the other modules.
- No entry in `elsewhere.md` is about this module.

Every mutation tried is in `../original/modules/errors.base.md`.

## Minor

- none

## Unproven

- none
