# National Weather Service — Example specification

US forecasts and alerts, one API answering in several formats.

| | |
|---|---|
| Host | `https://api.weather.gov` |
| Authentication | none, but a `User-Agent` naming the caller is required |

## Structure

```text
NWS
├── points       retrieve (GeoJSON), linked (JSON-LD)
├── gridpoints   forecast
└── alerts       active (GeoJSON), feed (Atom), export (any)
```

## Contracts

- The `Accept` header chooses the format.
- A point links to its forecast by URL.
- Coordinates have at most four places and no trailing zeros; another
  spelling is redirected.
- Errors are RFC 9457 problem documents.

## Usage

```python
with NWS("my-weather-app/1.0") as api:
    point    = api.points.retrieve(32.52, -93.75)
    forecast = api.follow(point["properties"]["forecast"], ForecastFeature)
    feed     = api.alerts.feed(area="TX")
```

## Concepts explored

Content negotiation, XML with namespaces, keys that are not Python names,
linked data and binary images.

## Tests

`tests/test_weather_and_fred.py`
