---
id: CONTRACT-0073
title: "A QUERY call is not retried, though its standard says it is safe to repeat"
type: contract
severity: low
status: fixed
where: "src/endpoint/messages/method.py:28"
symbol: "IDEMPOTENT_METHODS"
files:
  - "docs/guides/reliability.md"
  - "src/endpoint/messages/method.py"
  - "tests/test_messages.py"
depends: []
after: []
known_as:
  - "HUNT-002/messages.method-01"
question: "Repeat `QUERY` automatically, as `GET` is? Recommended: Yes. RFC 10008 now defines it as safe and idempotent."
answer: "recommended"
note: ""
commits:
  - "ed06f64b14ee4145a788eb851d49fdf8ff2172eb"
duplicate_of: ""
---

## Problem

A retry policy repeats a failed `GET` but not a failed `QUERY`. A client with `IDEMPOTENCY_HEADER` also makes a key for it, which it does not need.

- **Actual:** One attempt, then the error. With `IDEMPOTENCY_HEADER` set it is repeated, because of the generated key.
- **Expected:** Repeated like `GET`. RFC 10008 (June 2026, https://www.rfc-editor.org/rfc/rfc10008.txt): "QUERY requests can be automatically repeated or restarted without concern for partial state changes." Its registry entry marks it safe and idempotent.
- **Who meets it:** A caller of an API with `QUERY` search endpoints who set a retry policy. No example uses it, and `retry=True` on an operation works around it.

## Evidence

```python
from endpoint import Client, EndpointError, RetryPolicy
from endpoint.testing import MockTransport, Route

for method in ("GET", "QUERY", "POST"):
    transport = MockTransport([Route.json(method, "/x", {}, 503)])
    api = Client(host="https://a.test", transport=transport, retry=RetryPolicy(base_delay=0))
    try:
        api.request(method, "/x", dict)
    except EndpointError as error:
        print(method, "sent", len(transport.calls), type(error).__name__)
```

```text
GET sent 3 InternalServerError
QUERY sent 1 InternalServerError
POST sent 1 InternalServerError
```

Same on Python 3.12.10 and 3.14.3.

## Cause

`IDEMPOTENT_METHODS` holds five methods and was written before the RFC. `may_repeat` (`endpoint/src/endpoint/engine/attempts.py:145`) reads it through `Request.is_idempotent`.

## Context

- **Callers:** `Request.is_idempotent` in `endpoint/src/endpoint/messages/request.py`, `endpoint/src/endpoint/engine/requests.py:111`, which generates a key for a method not in the set, and `endpoint/src/endpoint/operations/pages.py:203`, which makes a fresh key for each later page.
- **Same fault elsewhere:** None. Both client forms read this set.
- **Must keep working:** `POST`, `PATCH` and unknown methods such as `REPORT` stay out (`test_only_some_methods_may_be_repeated`).
- **Useful:** Settles the doubt on `messages.method` left by hunt 001; it has no U- number.

Legacy HUNT-002/messages.method-01 · local/endpoint/hunts/002/findings.md:120 · local/endpoint/hunts/002/modules/messages.method.md:6

`endpoint/src/endpoint/messages/method.py:28`, `IDEMPOTENT_METHODS`

Baseline 6d97b68b0d02. Recorded outcome open.

Candidate paths docs/guides/reliability.md, src/endpoint/messages/method.py, tests/test_messages.py

## Fix

Add the plain name. `OpMethod` need not grow a member, which would change the public API.

```python
IDEMPOTENT_METHODS: frozenset[str] = frozenset({
    ...,
    OpMethod.OPTIONS,
    "QUERY",
})
```

Add `QUERY` to the table of repeated methods in the reliability guide.

- **Tried:** Yes: `QUERY` is sent three times; the full suite passes on 3.12 and 3.14; ruff and mypy are clean.
- **Behavior changes:** A failed `QUERY` is repeated under a retry policy, and no key is generated for it.
- **Trade-offs:** The RFC's appendix names `PROPFIND`, `REPORT` and `SEARCH` as safe and idempotent too; they stay out, as a test holds for `REPORT`. An API that used `QUERY` for something unsafe would see repeats; `retry=False` stops them.
- **Rejected:** none

## Test

Add `("QUERY", True)` to `test_only_some_methods_may_be_repeated` in `endpoint/tests/test_messages.py`.

## Verified

Reproduced on 3.12 and 3.14. Opened RFC 10008 on rfc-editor.org: "The HTTP QUERY Method", Standards Track, June 2026. The quoted sentence is in its abstract, section 2 calls `QUERY` idempotent, and its method registry entry says safe: yes, idempotent: yes. With the fix `QUERY` is sent three times. Added the third caller and the note on `IDEMPOTENCY_HEADER`.

Prior recovery note preserved from the handoff. STATE: fixed on endpoint-002/transports.log_filter-01 (a691328), not merged, check unfinished, no fault found. Do not fix again: check it. Not done: undoing the source to see the test fail, async, that no idempotency key is made

2026-12-24. Independent recovery check passed. Reverting the method set failed the QUERY case. All nine method tests passed with it restored. Across 24 method and key checks per environment, blocking and async QUERY calls rose from one attempt to three without a generated key. Other methods kept their behavior. Integrated baseline on Python 3.12.10 (3470 passed, 15 skipped, 2 xfailed) and 3.14.3 (3484 passed, 1 skipped, 2 xfailed). Ruff, mypy and Pyright clean. Docstrings had three existing review items.
