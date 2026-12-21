# FRED — Example specification

Economic time series from the Federal Reserve Bank of St. Louis.

| | |
|---|---|
| Host | `https://api.stlouisfed.org/fred`; CSV at `https://fred.stlouisfed.org` |
| Authentication | API key as a query parameter; CSV needs none |

## Structure

```text
FRED
├── series      retrieve, observations, pages
└── graph       rows, download, on its own host without the key
```

## Contracts

- `file_type` chooses JSON or XML, and both build the same models.
- A missing value is `"."`, read as `None` by `Observation.number`.
- Paging is by `offset` and `limit` against a `count`.
- Errors arrive in the format asked for.

## Usage

```python
with FRED(api_key=key) as api:
    api.series.observations("GNPCA", start=date(2000, 1, 1))
    api.graph.rows("GNPCA")
```

## Concepts explored

One model over two wire formats, a custom codec, CSV and streams.

## Tests

`tests/test_weather_and_fred.py`. The JSON and XML fixtures follow the documented samples; CSV and errors were captured.
