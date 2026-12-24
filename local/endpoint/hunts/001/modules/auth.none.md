# Module: auth.none

- Stage: verified
- File: endpoint/src/endpoint/auth/none.py

## auth.none-01: The docstring offers `NoAuth` for operations, where it sends the credential

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/auth/none.py:16`. `NoAuth` docstring, line 16
- Files: `endpoint/src/endpoint/auth/none.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

It says "for an operation or client". An operation's `auth=` and a component's `AUTH` take a `bool`. A `NoAuth()` there is truthy, so the client's credential is sent. A type checker rejects it, and no example does it.

### Evidence

```python
class Status(Namespace[dict]):
    @operation.get("/x", auth=NoAuth())
    def health(self) -> dict: ...

class Open(Namespace[dict]):
    AUTH = NoAuth()
    @operation.get("/x")
    def health(self) -> dict: ...
```
Each mounted on a client with `auth=BearerAuth("SECRET")` sends `Authorization: Bearer SECRET`.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/auth/none.py:15-17`:

```python
class NoAuth:
    """Applies nothing, for an operation or client that needs no credential."""

```

### Context

- **Callers:** `NoAuth` is not used elsewhere in the package by name. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_client.py`.

### Fix

```python
"""Applies nothing, for a client that needs no credential.

Notes
-----
An operation or a component takes no auth object. Turn credentials off
there with ``auth=False`` or ``AUTH = False``.
"""
```
Tested alone: `tests`, ruff and mypy pass.

**Trade-offs and behavior changes:**

None. Docstring only; checked with the suite.

### Test

auth.none-E1 (rejected) would make the wrong use fail loudly.

### Verified

confirmed -- `auth=NoAuth()` and `AUTH = NoAuth()` both send `Authorization: Bearer SECRET`; the docstring invites it

## Considered

- `NoAuth()` does the same as `auth=None` on a client. It is public and listed in the reference, so removing it would break callers for little gain.

Every mutation tried is in `../original/modules/auth.none.md`.

## Minor

- none

## Unproven

- none
