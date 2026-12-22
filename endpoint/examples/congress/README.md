# Congress.gov

An awaited client for the [Congress.gov API](https://api.congress.gov/): bills,
laws, amendments, members and Congresses. It is read-only, as the API is, and is
not affiliated with the Library of Congress.

## Setup

From the workspace root:

```bash
pip install -e "./endpoint[pydantic]"
PYTHONPATH=endpoint/examples python your_script.py
```

Get a free key at [api.data.gov](https://api.data.gov/signup/). It is sent in the
`X-Api-Key` header.

## Usage

```python
from congress.client import AsyncCongress
from congress.models import BillType

async with AsyncCongress(api_key=key) as congress:
    bill = await congress.bills.item.retrieve(119, BillType.HR, 1)
    print(bill.citation, bill.title)

    async for bill in congress.bills.by_congress.items(119, limit=250):
        print(bill.citation, bill.title)
```

Bind a bill, an amendment or a member once to read what is beneath it:

```python
bill = congress.bills.item.bind(
    congress=119, bill_type=BillType.HR, bill_number=1,
)
actions = await bill.actions.list()
text    = await bill.text.list()
```

`house_bills` is the same data fixed to House bills, so only the Congress is bound:

```python
house = congress.house_bills.bind(congress=119)
bill  = await house.retrieve(1)
```

## Operations

| Namespace | Calls |
|---|---|
| `bills` | `list`, `by_congress`, `by_type`, `item.retrieve` |
| `bills.item` | `actions`, `amendments`, `committees`, `cosponsors`, `related`, `subjects`, `summaries`, `text`, `titles`, each with `list` |
| `house_bills` | `list`, `retrieve`, `actions.list` |
| `laws` | `by_congress`, `by_type`, `retrieve` |
| `amendments` | `list`, `by_congress`, `by_type`, `item.retrieve` |
| `amendments.item` | `actions`, `cosponsors`, each with `list` |
| `members` | `list`, `by_congress`, `by_state`, `by_district`, `item.retrieve` |
| `members.item` | `sponsored`, `cosponsored`, each with `list` |
| `congresses` | `list`, `current`, `retrieve` |

Not covered: members of a district in one Congress, and the API's other families,
such as committees, hearings, nominations, treaties and House votes.

## Listings

A listing returns one page, with the records in `items`. It takes `offset` and
`limit`, 20 by default and 250 at most; the API reduces a larger limit without an
error. `.pages(...)` yields every page and `.items(...)` every record. Both keep the
filters of the call.

Bills and amendments can be sorted:

```python
from congress.sorting import Sort

page = await congress.bills.list(sort=Sort.newest())
```

- **Sorted walks may repeat or miss records.** The API orders bills that share a date
  differently on each page. Compare `number` to drop repeats.
- **Dates.** `from_date_time` and `to_date_time` are text in ISO 8601 with a `Z`, such
  as `2026-01-01T00:00:00Z`.

## Rate limit

The documented allowance is 5,000 requests an hour. A tracker reads what your key
really has:

```python
from congress.ratelimit import RateLimitTracker

tracker = RateLimitTracker()

async with AsyncCongress(api_key=key, on_response=tracker) as congress:
    await congress.congresses.current()
    print(tracker.current)
```

A spent allowance is a 429 that does not say how long to wait.

## Errors

Every failure the API answers with is a `CongressError`, from `congress.errors`, and
also Endpoint's exception for its status. `detail` is the API's message.

| Exception | When |
|---|---|
| `AuthenticationError` | The key is missing or invalid. The API sends 403 for this; `code` says which |
| `NotFoundError` | No such record |
| `BadRequestError` | A malformed filter |
| `RateLimitError` | The allowance is spent |

## Tests

From `endpoint/`:

```bash
pytest examples/congress/tests            # no network
pytest examples/congress/tests/live       # needs CONGRESS_API_KEY
```

The fixtures are written by hand from the API's published examples. A field the API
renames would be noticed only by the live checks.

## Sources

- [LibraryOfCongress/api.congress.gov](https://github.com/LibraryOfCongress/api.congress.gov)
- [api.data.gov developer manual](https://api.data.gov/docs/developer-manual/)
