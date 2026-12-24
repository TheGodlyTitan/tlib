# Module: testing.recorded_call

- Stage: verified
- File: endpoint/src/endpoint/testing/recorded_call.py

## Considered

- `json()` on a form or binary body raises `JSONDecodeError`. It is a test helper and the failure is loud.
- The case-sensitive `headers` is a real fault, fixed where the mapping is built: testing.router-02.
- `timeout` is recorded, not applied. A test asserts it directly.

Every mutation tried is in `../original/modules/testing.recorded_call.md`.

## Minor

- none

## Unproven

- none
