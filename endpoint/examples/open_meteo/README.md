# Open-Meteo

A blocking client for [Open-Meteo](https://open-meteo.com/en/docs): weather
forecasts and past weather for any coordinates.

## Setup

From the workspace root:

```bash
pip install -e "./endpoint[pydantic]"
PYTHONPATH=endpoint/examples python your_script.py
```

No credentials are needed.

## Usage

```python
from datetime import date

from open_meteo import OpenMeteo, TemperatureUnit, Units

with OpenMeteo() as api:
    forecast = api.forecast.retrieve(
        latitude  = 32.52,
        longitude = -93.75,
        hourly    = ["temperature_2m", "precipitation"],
        units     = Units(temperature_unit=TemperatureUnit.FAHRENHEIT),
        days      = 3,
    )
    if forecast.hourly:
        print(forecast.hourly.time[0], forecast.hourly_units)

    past = api.archive.retrieve(
        latitude   = 32.52,
        longitude  = -93.75,
        start_date = date(2026, 1, 1),
        end_date   = date(2026, 1, 7),
        daily      = ["temperature_2m_max", "sunrise"],
        timezone   = "America/Chicago",
    )
```

## Operations

| Call | Returns |
|---|---|
| `forecast.retrieve(latitude, longitude, ...)` | `Forecast` |
| `archive.retrieve(latitude, longitude, start_date, end_date, ...)` | `Forecast` |

| Option | Meaning |
|---|---|
| `hourly`, `daily` | The variables to return, by [Open-Meteo's names](https://open-meteo.com/en/docs) |
| `units` | A `Units` of temperature, wind speed and precipitation. A field left out uses the API's default |
| `timezone` | The timezone of the returned times |
| `days` | How many days to forecast. `forecast` only |
| `start_date`, `end_date` | The range to cover. Required by `archive` |

## Behaviour

- **Dates.** `forecast` needs `start_date` and `end_date` together, and never with
  `days`.
- **Series.** `hourly` and `daily` hold one list per variable, aligned with `time`.
  A variable such as `sunrise` is text, not a number.
- **Coordinates** are rounded to six decimal places.

## Errors

A rejected parameter raises `InvalidForecastRequest`, whose `reason` is
Open-Meteo's explanation. Any other failure raises Endpoint's exception for its
status.

## Tests

```bash
pytest examples/open_meteo/tests          # from endpoint/, no network
```
