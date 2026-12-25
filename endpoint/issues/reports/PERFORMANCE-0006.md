---
id: PERFORMANCE-0006
title: "A hostile `Link` header makes `links` take seconds"
type: performance
severity: low
status: fixed
where: "src/endpoint/messages/response.py:40"
symbol: "LINK_PATTERN"
files:
  - "src/endpoint/messages/response.py"
  - "tests/test_messages.py"
depends:
  - "BUG-0011"
after: []
known_as:
  - "HUNT-001/messages.response-02"
question: ""
answer: ""
note: ""
commits:
  - "bd1108ae7c39bbb57060e1ccf030cb6d3ee9529e"
  - "d98386018a370681d86e64263b5f85f47688455c"
duplicate_of: ""
---

## Problem

The URL part, `<([^>]*)>`, may itself contain `<`. For a header of many `<` and no `>`, every `<` scans to the end, so the time grows with the square of the length. It holds up the caller, or the whole event loop of an async client. Only a server the client already talks to can do it, and only where `links` is read.

## Evidence

The header also passes through the real HTTPX transport. A loopback server sending `"<" * 32000` as its `Link` header made one `pages()` walk with `links.get("next")` take 4.0 s, against 0.02 s with the fix.

```python
import time
from endpoint import Response
for n in (16000, 64000):
    start = time.perf_counter()
    Response(200, {"link": "<" * n}).links
    print(n, round(time.perf_counter() - start, 4))
```

```
snapshot:  16000 0.9467    64000 15.2827
fixed:     16000 0.0004    64000 0.0015
```

Five other repeated shapes (`<a>\"`, spaces, a long name, `;a`, `;a="`) stay under 0.02 s at 64000 characters with the fix.

**Shared by every finding in this report:**

All fixes below were applied together to one copy. The full suite (`tests` and
`examples`) passes there on Python 3.14 and 3.12, and ruff and mypy pass on the
module. Each script ran with `PYTHONPATH` set to the snapshot's `src`.

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/response.py:39-41`:

```python

LINK_PATTERN = re.compile(
    r"<([^>]*)>[^<]*?;\s*rel=(?:\"([^\"]*)\"|([^\s;,\"]+))",
```

## Context

- **Callers:** `LINK_PATTERN` is not used elsewhere in the package by name. Found by searching for the name.

Legacy HUNT-001/messages.response-02 · local/endpoint/hunts/001/findings.md:285 · local/endpoint/hunts/001/modules/messages.response.md:185

`endpoint/src/endpoint/messages/response.py:40`. `LINK_PATTERN`, line 40

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/messages.response.md:113, trace.md:200. Raised low, verdict revised, first check passed, changes test, side effect -. Converted scope is historical. Legacy commits d983860.

## Fix

**Decided when all findings were combined. This wins over the rest:**

- messages.response-01 and -02. Chosen: The corrected pattern of -01. Why: The pattern in -02 breaks a URL that holds `<`.

**The verifier's correction. It wins over the first proposal below:**

Fixed by messages.response-01, with the corrected pattern given there. Do not use `[^<>]*`: its trade-off is not "None", since it breaks a URL holding `<`. With the corrected pattern, the slowest of twelve hostile shapes of about 64,000 characters took 0.03 s. Merge this finding into messages.response-01 and keep its test.

**First proposal:**

The patterns in messages.response-01. Alone, changing `[^>]*` to `[^<>]*` in the first group is the part that matters.

**Trade-offs and behavior changes:**

None. `<` is not allowed in a URL.

## Test

`Response(200, {"Link": "<" * 100_000}).links == {}`. It would take over half a minute without the fix. No time limit is needed in the test.

The hunt named no test file. `endpoint/tests/test_messages.py` is where tests of this code are now.

## Verified

revised -- reproduced (0.9 s at 16,000 characters, growing with the square), but it needs no change of its own

2026-12-24. The report described a real fault: independent check of the recorded fix follows.

2026-12-24. Independent check passed. 16,000 `<` characters are read in under 0.1 s; the pre-fix source took longer. The test for it is in tests/test_messages.py. Snapshot 52ba996 on Python 3.14.3 and 3.12.10 with current dependencies, and 3.12.10 with httpx2 2.0.0, Pydantic 2.4.2 and msgspec 0.18.4. Baseline: 3475 passed, 1 skipped, 2 xfailed on 3.14.3 and 3461 passed, 15 skipped, 2 xfailed on 3.12.10. A deliberate failure in the copy was caught.
