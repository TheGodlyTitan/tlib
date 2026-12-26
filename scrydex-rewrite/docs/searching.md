# Searching

`search_cards` and `search_expansions` work on every game. `search_products`
works on Pokémon and One Piece. Filters are keywords named after model fields,
and all must match.

```python
from scrydex.pokemon import Supertype
from scrydex.query import exact, startswith

results = client.pokemon.search_cards(
    name=startswith("Char"),
    supertype=Supertype.POKEMON,
    expansion={"id": exact("base1")},
    limit=20,
)
async for card in results:
    print(card.name)
```

A search is read once: with `async for`, `await results.to_list()` or
`await results.first()`. Pages are bought as they are read, so `limit`, `break`
and `first()` stop the spending. An unknown field raises `QueryError` before
anything is sent.

## Terms

`scrydex.query` has `exact`, `startswith`, `endswith`, `contains`, `gt`, `gte`,
`lt`, `lte`, `between`, `after`, `before`, `any_of`, `none_of`, `has_all`,
`exists` and `missing`.

A plain string matches loosely. An enum member matches exactly. Nested fields
are written `expansion={"id": ...}` or as `**{"expansion.id": ...}`.

## API or database: `local`

- `local=False` asks the API. It costs credits, unless the
  [same search was bought before](#the-same-search-again).
- `local=True` searches the database. It is free, and sees only what is stored.
- `local=None`, the default, takes the database only if the answer is the same.

With `local=None`, cards come from the database only if every filter means the
same in both places, the search names its expansions with `exact` or `any_of`,
and those expansions are stored whole. A plain string is loose, so it goes to the
API. Expansions come from the database only if they were all read within a day.
Sealed products always come from the API, or its stored answer.

**Ranges on text fields such as `hp` are bought from the API, even if everything
is held, unless you pass `local=True`.** This covers `gt`, `gte`, `lt`, `lte`,
`between`, `after` and `before`. Ranges take numbers or dates.

`any_of`, `none_of` and `has_all` exist only in the database. With
`local=None` such a search reads the database, held whole or not. With
`local=False` it raises `QueryError`.

```python
from scrydex.query import gte

strong = await client.pokemon.search_cards(hp=gte(100), local=True).to_list()
```

Database text matching is SQLite's. It can differ from the API's for letters
outside ASCII.

## The same search again

**A search that was sent to the API before is answered from its stored pages, for
no credit and with the matches of that time. By default they never expire.** This
is so with `local=False` too, and `source` still says the API. `as_of` tells how
old the answer is, and `complete` is about that time.

Set [`storage.endpoint_ttl`](configuration.md) to have a search bought again once
its pages are that old. It applies to every stored response, not only searches.

## What the results tell you

| Attribute | Meaning |
|---|---|
| `source` | What answered: the API, also when its answer was stored, or the database. |
| `total_count` | The API's count of matches. `None` for the database. |
| `as_of` | When the first page was fetched. From the database, when the newest match was: others can be older. |
| `complete` | Whether you got every match from a source that holds them all. |

With the database, `complete` is true only for a card search that chose it by
itself, without a `limit`, read to the end. With `local=True` it stays false.

Cards bought by a search are stored.
