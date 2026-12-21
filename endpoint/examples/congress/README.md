# Congress.gov wrapper

A working wrapper for the [Congress.gov API](https://api.congress.gov/),
built on Endpoint. Real, read-only, and the integration that proves the
framework is not shaped around one API.

Get a key at [api.data.gov](https://api.data.gov/signup/). Nothing here
sends a request without one, and the test suite sends none at all.

```python
from congress.client import AsyncCongress
from congress.models import BillType
from congress.ratelimit import RateLimitTracker

tracker = RateLimitTracker()

async with AsyncCongress(api_key=key, on_response=tracker) as congress:
    page = await congress.bills.search(limit=250)
    for bill in page.items:
        print(bill.citation, bill.title)

    bill = await congress.bills.item.retrieve(119, BillType.HR, 1)
    print(bill.bill.latest_action.text)

    print(tracker.current)       # 4998/5000 requests remaining
```

## The API

| Property | Value |
|---|---|
| Host | `https://api.congress.gov` |
| Version | `/v3` path prefix |
| Auth | `X-Api-Key` header (an `api_key` query parameter also works) |
| Rate limit | 5,000 requests/hour, reported in `X-RateLimit-*`, no `Retry-After` |
| Auth failure | **403**, not 401 |
| Paging | `offset` and `limit`; default 20, maximum 250 |
| Next page | A complete URL in `pagination.next` |
| Format | `format=json`, sent on every request by this client |

## Coverage

Five of the API's nineteen endpoint families, chosen to exercise
different shapes rather than for breadth.

| Namespace | Routes |
|---|---|
| `bills` | list, by congress, by type, detail, and nine sub-resources |
| `laws` | by congress, by type, detail |
| `amendments` | list, by congress, by type, detail, actions, cosponsors |
| `members` | list, detail, by congress, by state, by district, sponsored, cosponsored |
| `congresses` | list, current, detail |

Not covered: committee, committee-report, committee-print,
committee-meeting, hearing, congressional-record,
daily-congressional-record, bound-congressional-record,
house-communication, house-requirement, senate-communication, nomination,
treaty, crsreport, house-roll-call-vote. Each follows a shape already
exercised above; adding one is a namespace and a model.

## Layout

```text
congress/
├── client.py      → the declaration tree: client, namespaces, resources
├── models.py      → response models, camelCase aliased to snake_case
├── errors.py      → the API's exceptions, extending Endpoint's
├── ratelimit.py   → the allowance tracker, an on_response observer
├── pagination.py  → walking a collection by following its next links
├── sorting.py     → building the API's space-separated sort values
└── fixtures.py    → response fixtures shaped like the live API's
```

## Things worth copying

**Annotate the envelope, not the item.** The API keys a list by a plural
(`bills`), a detail by a singular (`bill`), `/text` by `textVersions`,
and nests `subjects` two levels deep. An operation returns the envelope
and the model names the key:

```python
@async_operation(OpMethod.GET, "/")
def search(self, limit: Annotated[int, Query()] = 20) -> BillPage: ...
```

**Extend the framework's exceptions.** `ApiKeyError` subclasses
`AuthenticationError`, so a caller who never heard of this API can still
write `except AuthenticationError`. The 403-means-auth correction is one
entry in `ERRORS` on the client:

```python
class AsyncCongress(AsyncClient):
    ERRORS = {403: ApiKeyError, 404: CongressNotFoundError, 429: RateLimitedError}
```

**Follow the API's own links.** `pagination.next` carries every filter
the original call used, so following it cannot drift. Rebuilding the
request with a bumped offset can.

```python
page = await congress.follow(page.pagination.next, BillPage)
```

A cross-origin link is still followed, with credentials stripped — a
response body is data and may name any host.

**Distinguish unknown from zero.** `RateLimit.is_exhausted` is false when
the headers are absent, because an absent header is not evidence of an
exhausted budget. A mocked response must not look like a spent one.

## Tests

```bash
cd endpoint && pytest tests/test_congress.py
```

59 tests, no network. `fixtures.py` carries responses shaped like the
live API's, hand-written from its published examples so no key appears in
the tree.

## What this integration changed in Endpoint

Five framework improvements, each driven by something this API does that
the fictional one does not. `docs/improvements-congress.md` records them
in full; the short version:

1. An absolute URL could not be sent at all — `follow` added.
2. Response headers were unreachable from a decoded call — `on_response` added.
3. An error map could not be declared on a client — `ERRORS` added there.
4. A followed URL carried credentials to any host — origin check added.
5. A recorded call hid a query that arrived inside the URL — fixed in `testing`.

## Caveats

- **Not official.** No affiliation with the Library of Congress.
- **Read-only.** Every route is a GET; the API offers no writes.
- **Fixtures are hand-written**, not captured, so a field the live API
  has renamed would not show up here. `extra="ignore"` on every model
  means a newly *added* field is harmless.
- **The date filters** (`fromDateTime`, `toDateTime`) are typed `str`
  rather than `datetime`. The API wants ISO 8601 with a `Z`, and
  converting is the caller's choice until something needs it.

## Sources

- [Congress.gov API](https://api.congress.gov/)
- [LibraryOfCongress/api.congress.gov](https://github.com/LibraryOfCongress/api.congress.gov)
- [api.data.gov developer manual](https://api.data.gov/docs/developer-manual/)
