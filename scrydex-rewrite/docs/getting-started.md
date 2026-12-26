# Getting started

Install the package as the [README](../README.md#install) says.

## Credentials

You need an API key and a team ID from your Scrydex dashboard. Set them in the
environment:

```bash
export SCRYDEX_API_KEY=...
export SCRYDEX_TEAM_ID=...
```

A `.env` file in the working directory is read if the environment has no value.
Do not write credentials in your code.

## A client

`Scrydex` reaches all six games. Each game also has its own client:
`PokemonClient`, `MTGClient`, `LorcanaClient`, `OnePieceClient`,
`GundamClient` and `RiftboundClient`.

```python
from scrydex import PokemonClient, Scrydex

async with Scrydex() as client:
    card = await client.pokemon.get_card("base1-4")

async with PokemonClient() as client:
    card = await client.get_card("base1-4")
```

Use `async with`, or call `close()` when you are done. Entering the block reads
your account's usage, which costs no credit. That proves the credentials and
finds your plan. If you set `plan` in the configuration, nothing is sent.

## Models and enums

Each game has its own models and enums. Import them from the game's package,
because games share enum names.

```python
from scrydex.pokemon import PokemonCard, Rarity
```

Types shared by all games, such as `ImageSize` and `TCG`, come from `scrydex`.

The other pages assume an open `client`.
