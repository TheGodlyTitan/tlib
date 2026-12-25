---
id: CONTRACT-0017
title: "The docstring offers `NoAuth` for operations, where it sends the credential"
type: contract
severity: low
status: fixed
where: "src/endpoint/auth/none.py:16"
symbol: "NoAuth"
files:
  - "src/endpoint/auth/none.py"
depends: []
after: []
known_as:
  - "HUNT-001/auth.none-01"
question: ""
answer: ""
note: ""
commits:
  - "71ad92e09aceef978b15d75f410bbb8eedfb88a3"
duplicate_of: ""
---

## Problem

It says "for an operation or client". An operation's `auth=` and a component's `AUTH` take a `bool`. A `NoAuth()` there is truthy, so the client's credential is sent. A type checker rejects it, and no example does it.

## Evidence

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

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/auth/none.py:15-17`:

```python
class NoAuth:
    """Applies nothing, for an operation or client that needs no credential."""

```

## Context

- **Callers:** `NoAuth` is not used elsewhere in the package by name. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_client.py`.

Legacy HUNT-001/auth.none-01 · local/endpoint/hunts/001/findings.md:175 · local/endpoint/hunts/001/modules/auth.none.md:6

`endpoint/src/endpoint/auth/none.py:16`. `NoAuth` docstring, line 16

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/auth.none.md:5, trace.md:76. Raised low, verdict confirmed, first check passed, changes src+docs, side effect -. Converted scope is historical. Legacy commits 71ad92e.

## Fix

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

## Test

auth.none-E1 (rejected) would make the wrong use fail loudly.

## Verified

confirmed -- `auth=NoAuth()` and `AUTH = NoAuth()` both send `Authorization: Bearer SECRET`; the docstring invites it
