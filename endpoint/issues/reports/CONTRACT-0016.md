---
id: CONTRACT-0016
title: "Construction errors are not documented"
type: contract
severity: low
status: unverified
where: "src/endpoint/auth/api_key.py:19-27"
symbol: "ApiKeyAuth"
files:
  - "src/endpoint/auth/api_key.py"
  - "src/endpoint/auth/bearer.py"
depends: []
after: []
known_as:
  - "HUNT-001/auth.api_key-02"
question: ""
answer: ""
note: "Check historical fix. "
commits: []
duplicate_of: ""
---

## Problem

Both classes raise `ConfigurationError` when built, and neither says so. `BasicAuth` does. The docstring standard asks for violated preconditions under `Raises`.

## Evidence

`api_key.py` lines 34-40 and `bearer.py` lines 31-32 raise; `basic.py` lines 22-26 has a `Raises` section. `references/docs.md`, "Raises".

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/auth/api_key.py:18-28`:

```python
class ApiKeyAuth:
    """Sends an API key in a header or as a query parameter.

    Attributes
    ----------
    name : `str`
        The header or query-parameter name the API reads the key from.
    location : `str`
        Either ``header`` or ``query``.
    """

```

`endpoint/src/endpoint/auth/bearer.py:18-26`:

```python
    """Sends a token as ``Authorization: Bearer <token>``.

    Attributes
    ----------
    scheme : `str`
        The scheme word before the token, for an API that spells it
        something other than ``Bearer``.
    """

```

## Context

- **Callers:** `ApiKeyAuth` is not used elsewhere in the package by name; `BearerAuth` is not used elsewhere in the package by name. Found by searching for the name.
- **Related findings:** auth.basic-01.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_execution.py`, `endpoint/tests/test_security.py`, `endpoint/tests/test_transports.py`, `endpoint/tests/test_core.py`.

Legacy HUNT-001/auth.api_key-02 · local/endpoint/hunts/001/findings.md:170 · local/endpoint/hunts/001/modules/auth.api_key.md:82

`endpoint/src/endpoint/auth/api_key.py:19-27`, `endpoint/src/endpoint/auth/bearer.py:19-25`. `ApiKeyAuth` docstring, lines 19-27; also `BearerAuth` in `auth/bearer.py`, lines 19-25

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/auth.api_key.md:32, trace.md:70. Raised low, verdict confirmed, first check passed, changes src, side effect -. Converted scope is historical. Legacy commits 6214a2c.

## Fix

**Decided when all findings were combined. This wins over the rest:**

- auth.basic-01 and auth.api_key-02 edit the same `Raises` sections.

**First proposal:**

Add to each class docstring:
```
Raises
------
`ConfigurationError`
    If the key is empty, or `location` is neither ``header`` nor
    ``query``.
```
For `BearerAuth`: "If the token is empty." If auth.basic-01 is taken, add "or not text" to both. Tested alone: `tests`, ruff and mypy pass.

**Trade-offs and behavior changes:**

None. Docstrings only; checked with the suite, which includes the docs tests.

## Test

None needed.

## Verified

confirmed -- both classes raise when built and neither docstring says so
