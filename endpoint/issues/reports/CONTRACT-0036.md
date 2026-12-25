---
id: CONTRACT-0036
title: "`idempotency_key` docstring says `None` always generates a key"
type: contract
severity: low
status: fixed
where: "src/endpoint/messages/options.py:30-32"
symbol: "RequestOptions"
files:
  - "src/endpoint/messages/options.py"
depends: []
after: []
known_as:
  - "HUNT-001/messages.options-02"
question: ""
answer: ""
note: ""
commits:
  - "31e21f8f96efddd5f272cbb02e2113233c4c8198"
duplicate_of: ""
---

## Problem

The docstring says `None` "generates one where the client declares a header for it". It does not for `GET`, `HEAD`, `PUT`, `DELETE` and other idempotent methods. It also does not when a key is already among the headers. The docstring does not say either that a key is refused when the client declares no header.

## Evidence

Client with `IDEMPOTENCY_HEADER = "Idempotency-Key"`, `request(method, "/x", dict)`, printing the header sent:

      GET None
      PUT None
      DELETE None
      POST a6a732a3c5fe47c4ade07462f3d66ef7
      PATCH b9451aaae791487abad86981505aa05b

  `engine/requests.py:93-108`: the key comes from the headers first, is generated only if `method.upper() not in IDEMPOTENT_METHODS`, and a given key without a declared header raises `RequestValidationError`.

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/options.py:29-33`:

```python
        out, the client's applies. `None` sets no limit.
    idempotency_key : `str` | `None`
        The key that lets the API recognise a repeated mutation. `None`
        generates one where the client declares a header for it.
    headers : `Mapping[str, str | None]`
```

## Context

- **Callers:** `RequestOptions` is used at `endpoint/src/endpoint/binding/resolve.py:186`, `endpoint/src/endpoint/clients/async_client.py:73`, `endpoint/src/endpoint/clients/async_client.py:86`, `endpoint/src/endpoint/clients/async_client.py:98`, `endpoint/src/endpoint/clients/base.py:294`, `endpoint/src/endpoint/clients/client.py:96`, `endpoint/src/endpoint/clients/client.py:109`, `endpoint/src/endpoint/clients/client.py:121` and 11 more places. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_execution.py`, `endpoint/tests/test_binding.py`, `endpoint/tests/test_client.py`, `endpoint/tests/test_pages.py`.

Legacy HUNT-001/messages.options-02 · local/endpoint/hunts/001/findings.md:271 · local/endpoint/hunts/001/modules/messages.options.md:169

`endpoint/src/endpoint/messages/options.py:30-32`. `RequestOptions` docstring, lines 30-32

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/messages.options.md:84, trace.md:184. Raised low, verdict confirmed, first check passed, changes src, side effect -. Converted scope is historical. Legacy commits 31e21f8.

## Fix

```
idempotency_key : `str` | `None`
    The key that lets the API recognise a repeated mutation. A client
    that declares no header for it refuses one. `None` keeps a key
    already among the headers, else generates one for a method
    unsafe to repeat, where the client declares the header.
```
  Tried in a copy: 1603 passed, 1 skipped; ruff, mypy and `lint_docs.py` clean.

**Trade-offs and behavior changes:**

None. Docstring only; `tests/public_interface.txt` still matches (full suite run).

## Test

None needed for text. The behavior is as intended.

## Verified

confirmed -- header output rerun; matches `engine/requests.py`

2026-12-24. The report described a real fault: independent check of the recorded fix follows.

2026-12-24. Independent check passed. The docstring matches: no key for GET, PUT and DELETE, one for POST and PATCH, a given header kept, and a key refused without a declared header or when empty. Both clients agree. Snapshot 52ba996 on Python 3.14.3 and 3.12.10 with current dependencies, and 3.12.10 with httpx2 2.0.0, Pydantic 2.4.2 and msgspec 0.18.4. Baseline: 3475 passed, 1 skipped, 2 xfailed on 3.14.3 and 3461 passed, 15 skipped, 2 xfailed on 3.12.10. A deliberate failure in the copy was caught.
