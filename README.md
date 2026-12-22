# Tommy's Library (tlib)

A home for my personal projects: Python API tooling, data checking, and a Discord bot.

## Projects

| Project | What it is |
| --- | --- |
| [Endpoint] | Infrastructure for hand-written Python API clients |
| [Scrydex.py][Scrydex] | Unofficial async Python SDK for the Scrydex API |
| [Integrity] | Data checker for the Scrydex API |
| [iCollect] | Pokémon TCG collecting game for Discord |

### Endpoint

Reusable infrastructure for **hand-written** Python API clients. Declare an
API's shape, and Endpoint builds the request, sends it, and hands back the
response.

### Scrydex.py

An unofficial, asynchronous Python SDK for the [Scrydex API](https://scrydex.com).
It covers six card games with validated Pydantic models. A local SQLite
database keeps every response your account has paid for, so you never buy the
same lookup twice.

### Integrity

A data checker for the Scrydex API, built on Scrydex.py. It checks that the
API's data is accurate and follows the expected schema, and reports any
inconsistencies it finds.

### iCollect

A Discord bot that turns vintage Pokémon TCG collecting into a gacha-style
game. Players draw randomized cards, own individually numbered copies, and
build a collection.

## License

Unless a project includes its own license, everything here is covered by the
[LICENSE](LICENSE) file in this repository.

## Disclaimer

These are unofficial fan and hobby projects. They are not affiliated with or
endorsed by Scrydex, Nintendo, or The Pokémon Company.

[Endpoint]: endpoint/README.md
[Scrydex]: scrydex/README.md
[Integrity]: integrity/README.md
[iCollect]: icollect/README.md