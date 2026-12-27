---
id: TYPING-0003
title: "Type checkers reject `None` in `CODECS`, which switches a built-in codec off"
type: typing
severity: low
status: fixed
where: "src/endpoint/clients/base.py:122"
symbol: "BaseClient.CODECS"
files:
  - "src/endpoint/clients/base.py"
  - "src/endpoint/engine/runtime.py"
  - "docs/guides/clients.md"
  - "tests/typing/accepted.py"
  - "tests/test_client.py"
depends: []
after: []
known_as:
  - "submission/refactor-review-01/B5"
question: ""
answer: ""
note: "Found by the refactoring review of 2026-12-25, as B5."
commits:
  - "0015f16fb655f8ffda6baaf504b9db856e310e61"
duplicate_of: ""
---

## Problem

A client sets a media type to `None` in `CODECS`.

- **Actual:** it switches the codec off, as a comment in `BaseClient.__init__` says. mypy and pyright reject it, and neither the docstring of `CODECS` nor the guide mentions it.
- **Expected:** what the code supports is accepted by type checkers and documented.
- **Who meets it:** an SDK whose adapter reads a format itself, and so wants no codec for it.

## Evidence

```python
from endpoint import Client


class Library(Client):
    HOST   = "https://h.test"
    CODECS = {"text/csv": None}


print(Library().runtime.codecs["text/csv"])
```

`mypy --strict evidence.py`:

```text
evidence.py:6: error: Dict entry 0 has incompatible type "str": "None"; expected "str": "Codec"  [dict-item]
Found 1 error in 1 file (checked 1 source file)
```

Python 3.14.3, httpx2 2.18.2, pydantic 2.14.4, mypy 2.5.0, pyright 1.1.414. Run at b7a9598 and in the working tree that follows it (refactors of 2026-12-26, not committed), with the same output. Pyright rejects the same line. Run instead, the script prints `None`.

## Cause

`CODECS` is annotated `ClassVar[Mapping[str, Codec]]`, without `None`. `Runtime.codecs` is annotated the same way, and then holds the `None`.

## Context

- **Callers:** `find_codec`, for each body that has a codec
- **Tests:** none covers `None` in `CODECS`
- **Must keep working:** any other value with neither `decode` nor `encode` is refused

## Fix

Widen the annotation of `CODECS`, and of what reads it, to `Codec | None`. Add a sentence to the docstring and the guide.

- **Tried:** no

## Test

In `tests/typing/accepted.py`: a client with `None` in `CODECS`. In `tests/test_client.py`: a body of that type goes to the adapter alone.

## Verified

2026-12-26: confirmed from the evidence at f513489.

2026-12-26, branch endpoint-issues. mypy and pyright rejected the lines added to tests/typing/accepted.py before the change and accept them after it. The suite passes on Python 3.14.3 and 3.12.10 with current dependencies, and 3.12.10 with httpx2 2.0.0, pydantic 2.4.2 and msgspec 0.18.4. Checked by the session that made the change, not by a separate checker.
