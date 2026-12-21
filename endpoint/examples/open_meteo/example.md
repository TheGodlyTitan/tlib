# Open-Meteo — Example specification

Weather forecasts and history, asked for entirely in the query string.

| | |
|---|---|
| Host | `https://api.open-meteo.com`; history at `https://archive-api.open-meteo.com` |
| Authentication | none |

## Structure

```text
OpenMeteo
├── forecast    retrieve
└── archive     retrieve, on its own host
```

## Contracts

- Variables are one comma-separated value.
- Units are enums, given one by one or together as a `Units` model.
- Coordinates are sent in plain decimal, never as an exponent.
- A series is one list per variable, aligned with `time`.
- An error is `{"error": true, "reason": ...}`.

## Usage

```python
with OpenMeteo() as api:
    api.forecast.retrieve(
        latitude         = 32.52,
        longitude        = -93.75,
        hourly           = ["temperature_2m", "precipitation"],
        temperature_unit = "fahrenheit",
    )
```

## Concepts explored

Spread query models, collection styles, encoders, dates, enums and
omitted values.

## Tests

`tests/test_weather_and_fred.py`
