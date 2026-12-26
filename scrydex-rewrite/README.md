# scrydex-rewrite

An unofficial, asynchronous Python SDK for the [Scrydex API](https://scrydex.com),
rebuilt on Endpoint. It covers Pokémon, Magic: The Gathering, Lorcana, One
Piece, Gundam and Riftbound. What you buy is stored in a local SQLite database,
so the same lookup is not bought twice.

**State: private pre-alpha.** It is not published, and its interface can change.
It is not affiliated with or endorsed by Scrydex.

It imports as `scrydex`, like the current SDK. **Install it in its own
environment: the two cannot be installed side by side.**

## Install

Python 3.12 or newer. From the workspace root:

```bash
python -m venv scrydex-rewrite/.venv
scrydex-rewrite/.venv/Scripts/python -m pip install -e ./endpoint -e "./scrydex-rewrite[dev]"
```

On Linux and macOS the interpreter is `.venv/bin/python`.

## First example

Set `SCRYDEX_API_KEY` and `SCRYDEX_TEAM_ID`, then:

```python
import asyncio

from scrydex import Scrydex


async def main() -> None:
    async with Scrydex() as client:
        card = await client.pokemon.get_card("base1-4")
        print(card.name, card.rarity, card.expansion.name)


asyncio.run(main())
```

The first run costs one credit. Later runs read the database.

## Documentation

- [Getting started](docs/getting-started.md)
- [Configuration](docs/configuration.md)
- [Reading data and what costs credits](docs/reading-data.md)
- [Syncing and `max_age`](docs/syncing.md)
- [Searching](docs/searching.md)
- [Events and webhooks](docs/events.md)
- [Images](docs/images.md)
- [The local client](docs/local-client.md)
- [Errors](docs/errors.md)
- [Logging](docs/logging.md)
- [Testing your own code](docs/testing.md)
- [Changes from the previous SDK](docs/changes.md)
- [Structure](docs/structure.md), for maintainers

Runnable scripts are in [examples/](examples/).

## Tests

The tests are offline. From `scrydex-rewrite/`:

```bash
.venv/Scripts/python.exe -m pytest
.venv/Scripts/python.exe -m mypy src
.venv/Scripts/python.exe -m ruff check src tests examples
```
