# Module: messages.method

- Stage: verified
- File: endpoint/src/endpoint/messages/method.py

## messages.method-01: A QUERY call is not retried, though its standard says it is safe to repeat

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/messages/method.py:28`, `IDEMPOTENT_METHODS`
- Files: `endpoint/src/endpoint/messages/method.py`, `endpoint/tests/test_messages.py`, `endpoint/docs/guides/reliability.md`
- Depends: none
- After: none
- Question: Repeat `QUERY` automatically, as `GET` is? Recommended: Yes. RFC 10008 now defines it as safe and idempotent.
- Note: none
- Verdict: confirmed

### Problem

A retry policy repeats a failed `GET` but not a failed `QUERY`. A client with `IDEMPOTENCY_HEADER` also makes a key for it, which it does not need.

- **Actual:** One attempt, then the error. With `IDEMPOTENCY_HEADER` set it is repeated, because of the generated key.
- **Expected:** Repeated like `GET`. RFC 10008 (June 2026, https://www.rfc-editor.org/rfc/rfc10008.txt): "QUERY requests can be automatically repeated or restarted without concern for partial state changes." Its registry entry marks it safe and idempotent.
- **Who meets it:** A caller of an API with `QUERY` search endpoints who set a retry policy. No example uses it, and `retry=True` on an operation works around it.

### Evidence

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

### Cause

`IDEMPOTENT_METHODS` holds five methods and was written before the RFC. `may_repeat` (`endpoint/src/endpoint/engine/attempts.py:145`) reads it through `Request.is_idempotent`.

### Context

- **Callers:** `Request.is_idempotent` in `endpoint/src/endpoint/messages/request.py`, `endpoint/src/endpoint/engine/requests.py:111`, which generates a key for a method not in the set, and `endpoint/src/endpoint/operations/pages.py:203`, which makes a fresh key for each later page.
- **Same fault elsewhere:** None. Both client forms read this set.
- **Must keep working:** `POST`, `PATCH` and unknown methods such as `REPORT` stay out (`test_only_some_methods_may_be_repeated`).
- **Useful:** Settles the doubt on `messages.method` left by hunt 001; it has no U- number.

### Fix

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

### Test

Add `("QUERY", True)` to `test_only_some_methods_may_be_repeated` in `endpoint/tests/test_messages.py`.

### Verified

Reproduced on 3.12 and 3.14. Opened RFC 10008 on rfc-editor.org: "The HTTP QUERY Method", Standards Track, June 2026. The quoted sentence is in its abstract, section 2 calls `QUERY` idempotent, and its method registry entry says safe: yes, idempotent: yes. With the fix `QUERY` is sent three times. Added the third caller and the note on `IDEMPOTENCY_HEADER`.

## Checked

- Every problem looked at here became a finding or proved wrong.
