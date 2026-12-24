# Module: engine.entries

- Stage: verified
- File: endpoint/src/endpoint/engine/entries.py

## Considered

- `write_entry` stores no status. Only a 200 is ever stored, and `read_entry` gives it back as one.
- `Set-Cookie` alone is dropped. The docstring gives the reason: a session must not reach the store.
- `read_entry` does not catch every error a hostile entry could cause, such as `RecursionError`. `exchange` catches and logs anything it raises.
- An entry without an ETag reads as absent, since it cannot be revalidated.

Every mutation tried is in `../original/modules/engine.entries.md`.

## Minor

- none

## Unproven

- none
