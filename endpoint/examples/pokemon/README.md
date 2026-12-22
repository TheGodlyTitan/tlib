# PokéAPI

A blocking client for [PokéAPI](https://pokeapi.co/docs/v2), a read-only graph of
Pokémon, species, abilities and moves that link to each other.

## Setup

From the workspace root:

```bash
pip install -e ./endpoint
PYTHONPATH=endpoint/examples python your_script.py
```

No credentials are needed.

## Usage

```python
from endpoint import MemoryCache
from pokemon import PokeAPI

with PokeAPI(cache=MemoryCache()) as api:
    pikachu = api.pokemon.retrieve("pikachu")
    species = api.resolve(pikachu.species)          # Species
    print(pikachu.weight, species.capture_rate)

    for page in api.moves.list.pages(limit=500):
        print(len(page.results), "of", page.count)
```

## Operations

`pokemon`, `species`, `abilities` and `moves` each provide:

| Call | Returns |
|---|---|
| `retrieve(key)` | The record, by name or number |
| `list(limit, offset)` | A `Page` of references to records |
| `list.pages(...)` | Every page |
| `list.items(...)` | Every reference |

`resolve(reference)` fetches the record a reference points to. The reference knows
its own type, so a `Reference[Species]` returns a `Species`. A link to a kind of
record with no model here, such as a type or a habitat, returns a dictionary.

## Behaviour

- **Listings hold references, not records.** Resolve the ones you need.
- **Caching.** With `cache=`, a repeated read still asks PokéAPI whether the record
  changed. If it has not, the body is not sent again.
- **Sprites** are a dictionary, because each game generation adds keys.
- **Errors.** An unknown name or number raises Endpoint's `NotFoundError`.

## Tests

```bash
pytest examples/pokemon/tests             # from endpoint/, no network
```
