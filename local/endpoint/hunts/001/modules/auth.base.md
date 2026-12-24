# Module: auth.base

- Stage: verified
- File: endpoint/src/endpoint/auth/base.py

## Considered

- `Auth` is a `Protocol`, so a subclass that misspells `apply` inherits an empty body that returns `None`. The docstring says no inheritance is needed, and no code subclasses it.
- pyright rejects `def apply(self, req)` because the parameter name differs, though the engine passes it by position. The guide shows `request`, and this is normal for a protocol.

Every mutation tried is in `../original/modules/auth.base.md`.

## Minor

- none

## Unproven

- none
