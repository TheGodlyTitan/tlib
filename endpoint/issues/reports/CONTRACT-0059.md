---
id: CONTRACT-0059
title: "A transport that made and closed its own client says to lend it an open one"
type: contract
severity: low
status: fixed
where: "src/endpoint/transports/httpx_messages.py:43-46"
symbol: "check_open"
files:
  - "src/endpoint/transports/httpx_messages.py"
  - "tests/test_transports.py"
depends: []
after: []
known_as:
  - "HUNT-001/transports.httpx_messages-04"
question: ""
answer: ""
note: ""
commits:
  - "1337539e95b13632dce66a8ca32e12dba7ecc529"
duplicate_of: ""
---

## Problem

`check_open` runs for the transport's own client too. Closing a `Client` closes its transport, so a second `Client` sharing it, or direct use after `close()`, is told to "lend it an open one" though nothing was lent.

## Evidence

```python
t = HTTPXTransport(); t.close(); t.send(Request("GET", url))
```
```
ConfigurationError the transport's HTTPX client is closed; lend it an open one
```

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/transports/httpx_messages.py:42-47`:

```python
    """
    if client.is_closed:
        raise ConfigurationError(
            "the transport's HTTPX client is closed; lend it an open one",
        )

```

## Context

- **Callers:** `check_open` is used at `endpoint/src/endpoint/transports/async_httpx.py:93`, `endpoint/src/endpoint/transports/async_httpx.py:103`, `endpoint/src/endpoint/transports/httpx.py:91`, `endpoint/src/endpoint/transports/httpx.py:101`. Found by searching for the name.

Legacy HUNT-001/transports.httpx_messages-04 · local/endpoint/hunts/001/findings.md:367 · local/endpoint/hunts/001/modules/transports.httpx_messages.md:364

`endpoint/src/endpoint/transports/httpx_messages.py:43-46`. `check_open`, lines 43-46

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/transports.httpx_messages.md:162, trace.md:289. Raised low, verdict confirmed, first check passed, changes src+test, side effect -. Converted scope is historical. Legacy commits 1337539.

## Fix

**Decided when all findings were combined. This wins over the rest:**

- The first ones, up to adapters.dumping-01, and transports.httpx_messages-04 change code or messages. The rest are wording only, which Haiku can do.

**First proposal:**

Drop the advice: `"the transport's HTTPX client is closed"`.

**Trade-offs and behavior changes:**

Someone who did lend a client loses the hint. No test matches the removed words (full `tests` pass).

## Test

```python
def test_a_closed_transport_says_so():
    transport = HTTPXTransport()
    transport.close()
    with pytest.raises(ConfigurationError, match="closed$"):
        transport.send(Request("GET", "https://a.test/"))
```

The hunt named no test file. `endpoint/tests/test_transports.py` is where tests of this code are now.

## Verified

confirmed -- a transport that lent nothing says "lend it an open one"; the shorter text is true in both cases
