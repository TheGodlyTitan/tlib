# PokéAPI — Example specification

A read-only graph of entities that refer to each other by URL.

| | |
|---|---|
| Host | `https://pokeapi.co/api/v2` |
| Authentication | none |

## Structure

```text
PokeAPI
├── pokemon     list, retrieve
├── species     retrieve
├── abilities   retrieve
├── moves       retrieve
├── resolve(reference, model)
└── pages(limit)
```

## Contracts

- An entity is found by name or number.
- A reference is `{name, url}`, and `resolve` follows it.
- Listings hold references and a complete `next` URL.
- Sprites gain keys with each game generation, so they are a `TypedDict`.

## Usage

```python
with PokeAPI() as api:
    pikachu = api.pokemon.retrieve("pikachu")
    species = api.resolve(pikachu.species, Species)
```

## Concepts explored

Nested standard-library models, optional and loose fields, and one client
mixing four model systems through `AdapterRegistry`.

## Tests

`tests/test_pokemon.py`, over responses captured on 2026-12-21 and trimmed.
