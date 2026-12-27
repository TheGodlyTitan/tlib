---
id: TYPING-0006
title: "`from_manifest` is typed as a base class that a client's `transport=` refuses"
type: typing
severity: low
status: fixed
where: "src/endpoint/testing/manifest.py:24"
symbol: "from_manifest"
files:
  - "src/endpoint/testing/manifest.py"
  - "tests/typing/accepted.py"
depends: []
after: []
known_as:
  - "submission/refactor-review-01/MANIFEST"
question: ""
answer: ""
note: "The fix is in the working tree, not committed. Found by the refactoring review of 2026-12-25."
commits:
  - "dad3762bb560a629d6f7368a9f85ef9ec4ef6d2f"
duplicate_of: ""
---

## Problem

A test passes the result of `from_manifest` on as a transport.

- **Actual:** it is typed as `MockRouter`, which has no `send`.
- **Expected:** `MockTransport`, or `AsyncMockTransport` with `is_async=True`, which is what it returns.
- **Who meets it:** an SDK author who checks the types of their tests.

## Evidence

```python
from pathlib import Path

from endpoint import AsyncTransport, SyncTransport
from endpoint.testing import from_manifest

blocking: SyncTransport = from_manifest(Path("manifest.json"))
awaited: AsyncTransport = from_manifest(Path("manifest.json"), is_async=True)
```

`mypy --strict evidence.py`:

```text
evidence.py:6: error: Incompatible types in assignment (expression has type "MockRouter", variable has type "SyncTransport")  [assignment]
evidence.py:7: error: Incompatible types in assignment (expression has type "MockRouter", variable has type "AsyncTransport")  [assignment]
Found 2 errors in 1 file (checked 1 source file)
```

Python 3.14.3, httpx2 2.18.2, pydantic 2.14.4, mypy 2.5.0, pyright 1.1.414. Run at b7a9598. In the working tree that follows it, not committed, it prints:

```text
Success: no issues found in 1 source file
```

## Cause

The return annotation names the base class that the two mock transports share.

## Context

- **Line:** `where` is the line at b7a9598
- **At runtime:** nothing is wrong

## Fix

Overload it on `is_async`, as the working tree does.

- **Tried:** yes, in the working tree, with the output above

## Test

In `tests/typing/accepted.py`: the two assignments above.

## Verified

2026-12-26: the claim was read and accepted; see the next line.

2026-12-26: already in main at this commit. mypy --strict rejects the evidence at b7a9598 and accepts it now. Checked by the session that made the change, not by a separate checker.
