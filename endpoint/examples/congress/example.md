# Congress.gov — Example specification

The Library of Congress API for bills, laws, amendments, members and committees. [reference.md](reference.md) is the design sketch and [README.md](README.md) the user guide.

| | |
|---|---|
| Host | `https://api.congress.gov/v3` |
| Authentication | API key, as a query parameter |

## Structure

```text
AsyncCongress
├── bills           list, by_congress, by_type
│   ├── item        one bill and nine collections beneath it
│   └── actions     bound by congress, bill_type and bill_number
├── house_bills     the same API, fixed to Congress 119 and type hr
├── laws, amendments, members
└── congresses      list, retrieve, current
```

## Contracts

- Each response wraps its payload in a named envelope.
- `format=json` is a client default.
- Paging is by `offset` and `limit`, or by following `pagination.next`.
- 5,000 requests an hour, reported in `X-RateLimit-*`.

## Usage

```python
async with AsyncCongress(api_key=key) as api:
    await api.bills.list()
    await api.house_bills.retrieve(1)
    await api.bills.bind(
        congress=119, bill_type="hr", bill_number=1,
    ).actions.list()
```

## Concepts explored

One component mounted at several paths, fixed and bound parameters,
envelopes, and two pagination schemes.

## Tests

`tests/test_congress.py`. The live API needs a key and was not called.
