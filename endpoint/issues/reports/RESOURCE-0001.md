---
id: RESOURCE-0001
title: "A blocking client that refuses an awaited `refresh` or `before_send` leaves its HTTPX client open"
type: resource
severity: low
status: fixed
where: "src/endpoint/clients/base.py:211"
symbol: "BaseClient.__init__"
files:
  - "src/endpoint/clients/base.py"
  - "src/endpoint/clients/client.py"
  - "src/endpoint/clients/async_client.py"
  - "tests/test_client.py"
depends: []
after: []
known_as:
  - "submission/refactor-review-01/B2"
question: ""
answer: ""
note: "The fix is in the working tree, not committed. Found by the refactoring review of 2026-12-25, as B2."
commits:
  - "dad3762bb560a629d6f7368a9f85ef9ec4ef6d2f"
duplicate_of: ""
---

## Problem

A blocking `Client` with no `transport=` is given credentials whose `refresh` is a coroutine function, or such a `before_send`.

- **Actual:** it raises `ConfigurationError`, and the `HTTPXTransport` it had made stays open. The caller has no client to close.
- **Expected:** the setting is refused before a transport is made, as an awaited cache is.
- **Who meets it:** a program that mixes up the two modes and builds the client again and again.

## Evidence

```python
from endpoint import BearerAuth, Client, HTTPXTransport

made = []


class Library(Client):
    HOST = "https://h.test"

    def default_transport(self):
        made.append(HTTPXTransport())
        return made[-1]


class Awaited(BearerAuth):
    async def refresh(self, response): ...


async def later(*args): ...


for name, options in (
    ("refresh", {"auth": Awaited("t")}), ("before_send", {"before_send": later}),
):
    made.clear()
    try:
        Library(**options)
    except Exception as exc:
        print(name, type(exc).__name__, "left open:",
              [not each.client.is_closed for each in made])
```

```text
refresh ConfigurationError left open: [True]
before_send ConfigurationError left open: [True]
```

Python 3.14.3, httpx2 2.18.2, pydantic 2.14.4, mypy 2.5.0, pyright 1.1.414, and Python 3.12. Run at b7a9598. In the working tree that follows it, not committed, it prints:

```text
refresh ConfigurationError left open: []
before_send ConfigurationError left open: []
```

## Cause

`BaseClient.__init__` made the default transport first, then used it to tell the modes apart for these two checks.

## Context

- **Line:** `where` is the line at b7a9598
- **Also affected:** `headers=` of a wrong type raised after the transport was made

## Fix

Refuse every setting before the default transport is made. The working tree does this with a `check_awaited` hook on each client class.

- **Tried:** yes, in the working tree, with the output above

## Test

`test_a_refused_setting_leaves_no_transport_open` in `tests/test_client.py`, in the working tree. It fails at b7a9598.

## Verified

2026-12-26: the claim was read and accepted; see the next line.

2026-12-26: already in main at this commit. Undoing the change makes test_a_refused_setting_leaves_no_transport_open fail. Checked by the session that made the change, not by a separate checker.
