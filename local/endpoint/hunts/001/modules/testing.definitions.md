# Module: testing.definitions

- Stage: verified
- File: endpoint/src/endpoint/testing/definitions.py

## Considered

- A response type an adapter cannot build (for example one mixing Pydantic and msgspec) raises only when a body is decoded. That is building, not resolving a declaration, and the adapter protocol has no way to ask in advance.
- A path placeholder no argument is named after (`/things/{thing_id}` with `def get(self, thing)`) passes. `bind` may supply it, so the declaration is not broken.
- A mount already in `lineage` is not entered again, which ends self-mounting components.

Every mutation tried is in `../original/modules/testing.definitions.md`.

## Minor

- none

## Unproven

- none
