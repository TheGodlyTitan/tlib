---
id: TYPING-0005
title: "`Request.params` is typed as text alone, though a value may be `bytes`"
type: typing
severity: low
status: fixed
where: "src/endpoint/messages/request.py:83"
symbol: "Request.params"
files:
  - "src/endpoint/messages/request.py"
  - "src/endpoint/messages/query.py"
  - "src/endpoint/testing/recorded_call.py"
  - "tests/public_interface.txt"
depends: []
after: []
known_as:
  - "submission/refactor-review-01/PARAMS"
question: ""
answer: ""
note: "The fix is in the working tree, not committed. Found by the refactoring review of 2026-12-25, in its item 11."
commits:
  - "dad3762bb560a629d6f7368a9f85ef9ec4ef6d2f"
duplicate_of: ""
---

## Problem

A query value is given as `bytes`, which Endpoint keeps.

- **Actual:** `Request.params` holds the `bytes`, and its annotation says `str`. mypy rejects a request made with one.
- **Expected:** `str | bytes`.
- **Who meets it:** an author of a transport or `apply` who trusts the type and treats each value as text. The cache key did so: BUG-0201.

## Evidence

```python
from endpoint import Request

Request("GET", "https://h.test/x", params=(("q", b"caf\xe9"),))
```

`mypy --strict evidence.py`:

```text
evidence.py:3: error: Argument "params" to "Request" has incompatible type "tuple[tuple[str, bytes]]"; expected "tuple[tuple[str, str], ...]"  [arg-type]
Found 1 error in 1 file (checked 1 source file)
```

Python 3.14.3, httpx2 2.18.2, pydantic 2.14.4, mypy 2.5.0, pyright 1.1.414. Run at b7a9598. In the working tree that follows it, not committed, it prints:

```text
Success: no issues found in 1 source file
```

## Cause

The annotation was not widened when `encode_params` kept `bytes`.

## Context

- **Line:** `where` is the line at b7a9598
- **Also affected:** `Request.with_params` and `RecordedCall.query`

## Fix

Annotate the values `str | bytes`, as the working tree does.

- **Tried:** yes, in the working tree, with the output above

## Test

Both type checkers over the package, and the script above.

## Verified

2026-12-26: the claim was read and accepted; see the next line.

2026-12-26: already in main at this commit. mypy --strict rejects the evidence at b7a9598 and accepts it now. Checked by the session that made the change, not by a separate checker.
