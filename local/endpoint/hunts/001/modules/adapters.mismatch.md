# Module: adapters.mismatch

- Stage: verified
- File: endpoint/src/endpoint/adapters/mismatch.py

## Considered

- A whole module for a two-line class. The owner decided on one class or job per module (known.md). Both `stdlib.py` and `structure.py` import it.
- Not placed in `endpoint.errors` and not an Endpoint error. It is an internal signal: `StdlibAdapter.convert` turns it into `ResponseValidationError` and keeps it as the cause. `build_value` has no other outside caller (grep of `snapshot/src`).
- `ValueError` as the base. Nothing depends on it (mutations 1 and 2). It is the normal base for a bad value, so changing it would be taste.
- The name `Mismatch` without an `Error` suffix. It is private to the package, ruff passes, and the docstring says what it means.
- The docstring says "shape", but `Mismatch` is also raised for a refused `Literal`, enum or date value, or a `__post_init__` refusal. No caller is misled: each raise site writes its own message, and the public error says "does not satisfy".

Every mutation tried is in `../original/modules/adapters.mismatch.md`.

## Minor

- none

## Unproven

- none
