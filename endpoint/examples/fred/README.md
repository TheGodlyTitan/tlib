# FRED

A blocking client for the [FRED API](https://fred.stlouisfed.org/docs/api/fred/),
the economic time series published by the Federal Reserve Bank of St. Louis.
JSON, XML and CSV responses are all read into Python values.

## Setup

From the workspace root:

```bash
pip install -e "./endpoint[msgspec]"
PYTHONPATH=endpoint/examples python your_script.py
```

The API needs a [free key](https://fred.stlouisfed.org/docs/api/api_key.html).
The CSV downloads under `graph` need none.

## Usage

```python
from datetime import date

from fred import FRED

with FRED(api_key=key) as api:
    series = api.series.retrieve("GNPCA")
    print(series.title, series.units)

    page = api.series.observations("GNPCA", start=date(2000, 1, 1))
    for item in page.observations:
        print(item.date, item.number)
```

Without a key, only `graph` works:

```python
from datetime import date

from fred import FRED

with FRED() as api:
    rows = api.graph.rows("GNPCA", start=date(2000, 1, 1))
    with api.graph.download("GNPCA") as stream:
        for chunk in stream:
            file.write(chunk)
```

## Operations

| Call | Returns |
|---|---|
| `series.retrieve(series_id)` | `Series` |
| `series.observations(series_id, start, end, limit, offset)` | `Observations` |
| `graph.rows(series_id, start, end)` | A list with a dictionary of text for each CSV row |
| `graph.download(series_id, start, end)` | The CSV as an unread stream |

`series.observations.pages(...)` takes the same arguments and yields every page.
`.items(...)` yields every observation.

## Behaviour

- **Format.** Both `series` calls take `file_type=FileType.XML`. The models are
  the same as for JSON, but a line break in `notes` arrives as a space.
- **Missing values.** FRED sends `"."`. `Observation.number` reads it as `None`,
  and `Observation.value` keeps the text.
- **Key.** It is sent as a query parameter, and never to the CSV host.

## Errors

Every failure the API answers with is a `FREDError`, and also Endpoint's
exception for its status, such as `BadRequestError`. `reason` holds FRED's
explanation. An unknown series is a 400, not a 404.

Calling `series` without a key raises `ConfigurationError`, and nothing is sent.

## Tests

From `endpoint/`:

```bash
pytest examples/fred/tests                # no network
pytest live/test_fred_live.py             # needs FRED_API_KEY
```
