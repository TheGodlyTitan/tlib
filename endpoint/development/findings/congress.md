# What building the Congress.gov wrapper changed in Endpoint

A record of what the third integration found. Each entry names what the
API needed, what Endpoint did instead, and what changed.

Congress.gov was chosen because it is real and read-only, so its
conventions were not designed to suit the framework. Five of the six
findings below are things the fictional API never exercised.

| # | Finding | Status |
|---|---|---|
| 1 | An absolute URL could not be sent at all | **fixed** |
| 2 | Response headers were unreachable from a decoded call | **fixed** |
| 3 | An error map could not be declared on a client | **fixed** |
| 4 | A followed URL carried credentials to any host | **fixed** |
| 5 | A recorded call hid a query that came in the URL | **fixed** |
| 6 | An error map cannot dispatch on a body field | **not changed, by decision** |

Everything below is covered by a test in `tests/test_congress.py`.

---

## 1. An absolute URL could not be sent

**What the API does.** A list response carries its next page as a
complete URL:

```json
"pagination": {
  "count": 149,
  "next": "https://api.congress.gov/v3/bill?fromIntroducedDate=2026-11-30&sort=introducedDate desc&offset=5&limit=5&format=json"
}
```

Following that link is better than rebuilding the request with a bumped
offset, because the link already carries every filter the original call
used. Nothing can drift between pages.

**What Endpoint did.** `Runtime.url_for` prepended the host
unconditionally, so an absolute URL became

```text
https://api.congress.gov + https://api.congress.gov/v3/bill?...
```

There was no way to reach an absolute URL at all.

**What changed.**

- `Runtime.url_for` returns a URL that is already absolute unchanged.
- `Client.follow` / `AsyncClient.follow` send one URL and decode it into
  a given model, reusing the same decode rules a declared operation uses.
- `pipeline.decode_body` was extracted so `follow` and `process_response`
  cannot drift apart.

The URL is sent exactly as given: its query is neither reordered nor
re-encoded. That is also what `ISSUES.md` issue 12 asked for on signed
URLs, so this closes most of it.

**Where the strategy stayed out.** `follow` sends one URL. Walking a
whole collection is `examples/congress/pagination.py`, in the wrapper,
because the three reference APIs paginate three different ways. Issue 10
records that boundary.

## 2. Response headers were unreachable from a decoded call

**What the API does.** Reports its hourly allowance on every response:

```text
X-RateLimit-Limit: 5000
X-RateLimit-Remaining: 4997
```

There is no `Retry-After`, so a 429 says nothing about when to retry.
Watching `remaining` fall is the only warning available.

**What Endpoint did.** An operation declaring `-> BillPage` discarded the
headers before the caller saw anything. Declaring `-> Response` kept them
at the cost of the model. Nothing could have both.

**What changed.** A client takes one `on_response` observer, called with
every response **before the status is judged** — so a 429, where the
allowance matters most, is seen too.

```python
tracker = RateLimitTracker()
client  = AsyncCongress(api_key=key, on_response=tracker)
await client.bills.search(limit=5)
tracker.current          # 4997/5000 requests remaining
```

**Why this and not middleware.** It observes; it cannot intercept. No
replacing a response, no retrying, no serving from cache, no modifying a
request. That is what keeps it safe to ship before the middleware
pipeline of issue 8 exists: there is no ordering contract to design when
nothing in the chain can change anything.

**Why now.** Issue 8 was deferred because five features wanted the same
seam and designing it for one would get it wrong for the others. Two
independent integrations have now asked for the observe-only half of it
— Scrydex for credit metering, Congress.gov for a rate-limit budget — and
they agree on the shape. `docs/observers.md` states the contract.

## 3. An error map could not be declared on a client

**What the API does.** Answers an authentication failure with **403**,
not 401:

```json
{"error": {"code": "API_KEY_INVALID", "message": "An invalid api_key was supplied."}}
```

Endpoint's default maps 403 to `ForbiddenError`, which is correct for
most APIs and wrong for this one. 404 and 429 also need their own classes,
and all three apply to every endpoint.

**What Endpoint did.** `ERRORS` existed only on `BaseComponent`. Five
namespaces would each have restated the same three-entry map, and a sixth
added later would silently not have it.

**What changed.** `BaseClient.ERRORS` is declared once and inherited by
every component beneath it. Resolution runs most specific last:

```text
client ERRORS  →  component ERRORS (down the MRO)  →  operation errors
```

```python
class AsyncCongress(AsyncClient):
    ERRORS = {
        403: ApiKeyError,
        404: CongressNotFoundError,
        429: RateLimitedError,
    }
```

A test asserts the client's map reaches a resource three levels down.

**What this validates.** That the framework's defaults are overridable
rather than assumed. The right fix was not to change the default — 403
means forbidden at most APIs — but to make overriding it cost one line in
one place.

## 4. A followed URL carried credentials to any host

Found while building improvement 1, and the reason it is listed
separately: a pagination link comes out of a **response body**. A body is
data. It can name any host.

Sending the API key to whatever host a response names is the exact shape
of `ISSUES.md` issue 13, which had sat open with `CREDENTIAL_HEADERS` and
`same_origin` defined and called by nothing.

**What changed.** `follow` checks the URL's origin against the client's
host. A same-origin link gets credentials; a cross-origin one is still
followed, with every header in `CREDENTIAL_HEADERS` stripped.

```python
await client.follow("https://evil.test/elsewhere", BillPage)
# the request goes out; X-Api-Key does not
```

This wires up the dead code for the `follow` path. **Issue 13 stays
open** for transport-level redirects, which HTTPX still follows with the
original headers attached. That needs redirect handling moved into the
pipeline, which is a larger change than this one.

## 5. A recorded call hid a query that came in the URL

**What happened.** A test asserting that a followed URL kept its
`offset=1` failed with `KeyError: 'offset'`.

Not a framework bug — the query was in the URL string, which is the whole
point of not re-encoding it. But `RecordedCall.query` read only
`Request.params`, so a test could not see it.

**What changed.** `MockRouter.record` parses the URL's own query and
records it alongside `Request.params`. A test now asserts a query the
same way whether an operation built it or a followed URL carried it.

Worth noting as a class of problem: a testing helper that cannot observe
a legitimate code path makes that path look broken.

## 6. An error map cannot dispatch on a body field — not changed

**What the API does.** Returns 403 for both a missing key
(`API_KEY_MISSING`) and an invalid one (`API_KEY_INVALID`). The status is
identical; only `error.code` differs.

**What Endpoint does.** `ERRORS` maps a status to a class. It cannot read
the body to pick between two classes for one status.

**Why nothing changed.** Letting `ERRORS` take a callable would widen a
simple mapping into a dispatch mechanism, and nothing here needs it: both
codes mean "fix your key", so one `ApiKeyError` exposing `.code` serves
the caller exactly as well.

```python
except ApiKeyError as error:
    if error.code == "API_KEY_MISSING":
        ...
```

Recorded because the next API may genuinely need two different classes
for one status. If a second one does, revisit — one is not a pattern.

---

## Two things the wrapper confirmed rather than changed

**Envelopes stay the SDK's business.** Congress.gov keys a list by a
plural (`bills`, `members`, `congresses`), a detail by a singular
(`bill`), and `/text` by `textVersions` — a key that disagrees with its
own path. `subjects` nests its collection two levels deep. No framework
rule could have guessed any of that, and the declaration-level answer —
annotate the envelope, not the item — handled all of it.

**A space in a query value needed nothing.** `sort=updateDate desc` is a
legal query value; HTTPX encodes the space. The framework's
`query_scalar` passes it through untouched and a test asserts it arrives
intact. Worth checking rather than assuming, since an over-eager encoder
would have broken it.

## What is still not fixed

Unchanged by this integration, and still in `ISSUES.md`:

| Issue | Why the wrapper did not force it |
|---|---|
| 2, retry unused | The API is read-only, so every call is idempotent and a retry would be safe — but nothing here needed one |
| 8, middleware | The observe-only half now exists and covered this case |
| 10, pagination helper | A third strategy appeared, confirming the shape differs per API |
| 13, redirect credentials | Fixed for `follow`; transport redirects still unhandled |
| 16, no CI | Still nothing runs the checkers automatically |
