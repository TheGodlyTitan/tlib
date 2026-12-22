# National Weather Service

A blocking client for the [National Weather Service API](https://www.weather.gov/documentation/services-web-api):
forecasts and active alerts for the United States.

## Setup

From the workspace root:

```bash
pip install -e ./endpoint
PYTHONPATH=endpoint/examples python your_script.py
```

There is no key. The service refuses requests that do not name the caller, so the
client takes a user agent. The service asks that it say how to reach you.

## Usage

A point links to its own forecast:

```python
from nws import ForecastFeature, NWS

with NWS("my-weather-app/1.0 (me@example.com)") as api:
    point    = api.points.retrieve(32.52, -93.75)
    forecast = api.follow(point["properties"]["forecast"], ForecastFeature)
    for period in forecast["properties"]["periods"]:
        print(period["name"], period["temperature"])

    alerts = api.alerts.active(area=["TX", "LA"])
    print(len(alerts["features"]))
```

## Operations

| Call | Returns |
|---|---|
| `points.retrieve(latitude, longitude)` | `PointFeature` |
| `gridpoints.forecast(office, x, y)` | `ForecastFeature` |
| `alerts.active(area)` | `AlertCollection` |
| `alerts.export(accept, area)` | The undecoded response, in the format `accept` names |

Results are typed dictionaries that keep the API's own keys.

## Formats

Responses are GeoJSON. Two calls can answer in another format, each with its own
model:

```python
from nws import ATOM_FEED, LINKED

feed   = api.alerts.active.using(ATOM_FEED)(area=["TX", "LA"])    # Atom
linked = api.points.retrieve.using(LINKED)(32.52, -93.75)         # JSON-LD
```

`alerts.export` takes any media type. The service answers one it does not serve
with GeoJSON and no error, so check `media_type` on the response before parsing.

## Behaviour

- **Coordinates** are rounded to four decimal places. The service redirects any
  other spelling.
- **Areas** are sent as one comma-separated value, because the service keeps only
  the last of a repeated parameter.

## Errors

| Exception | Status | When |
|---|---|---|
| `InvalidParameter` | 400 | A value was refused. `parameters` names each one |
| `WeatherNotFound` | 404 | Usually a point outside the area served |

Any other failure raises Endpoint's exception for its status. `detail` holds the
service's explanation, and for a 400 the values each parameter takes.

## Tests

```bash
pytest examples/nws/tests                 # from endpoint/, no network
```
