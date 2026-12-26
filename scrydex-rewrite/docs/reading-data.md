# Reading data and what costs credits

The API charges one credit for a request. A page holds up to 100 records.

```python
card  = await client.pokemon.get_card("base1-4")
exp   = await client.pokemon.get_expansion("base1")
cards = await client.pokemon.get_expansion_cards("base1", limit=50)

async for card in client.pokemon.get_all_cards(limit=200):
    ...

async for exp in client.pokemon.get_all_expansions():
    ...
```

Pokémon and One Piece also have sealed products: `get_product`,
`get_all_products` and `get_expansion_products`. Other games raise
`UnsupportedResourceError`.

## What is free

A `get_` call reads the database first and asks the API only for what is
missing.

- A stored record is free.
- A collection is free once it has been read whole and its rows are still there.
- A card marked stale by an event is free to a read that does not ask for that
  data. It has the old values.
- A card carries its expansion, so reading a card stores the expansion too.
- The [same search again](searching.md#the-same-search-again) is free, and gives
  the old matches.
- `client.account.get_usage()` is free.
- Images are free.

## What costs credits

- A record or page that is not stored.
- A row older than `storage.entity_ttl`, or marked stale by an
  [event](events.md), when you ask for that data.
- Every `sync_` call, unless [`max_age`](syncing.md) spares it.
- A new [search](searching.md) sent to the API, one credit for each page.

`get_all_cards` over *n* cards costs about *n* / 100 credits the first time.
Pages are bought whole, so `limit=101` costs two. `limit` and a `break` stop
later pages from being bought.

## Prices and population reports

Every card request asks for them, at no extra cost. The keywords say what the
card must be up to date in. A stored card that is not is bought again.

```python
card = await client.pokemon.get_card(
    "base1-4", raw_prices=True, graded_prices=True, pop_reports=True,
)
```

If your plan lacks one of these and the card must be bought, `PlanAccessError`
is raised before the request is sent.

## Sharing requests

Tasks that ask for the same thing at once share one request, and its failure. A
`PlanAccessError` is each task's own.

## Market listings (Pokémon)

Listings are kept as snapshots: one card in one order, replaced whole.

```python
from datetime import timedelta

from scrydex.pokemon import ListingSort

await client.pokemon.discover_listings("base1-4", ListingSort.CHEAPEST, n=50)
snapshot = await client.pokemon.get_listings("base1-4", ListingSort.CHEAPEST)
await client.pokemon.refresh_listings(
    max_age=timedelta(minutes=30), max_snapshots=25,
)
```

`discover_listings` and `refresh_listings` cost credits. `get_listings` never
does, and returns `None` if nothing was bought.

## The database

```python
info   = await client.storage.stats()
held   = await client.storage.coverage()
report = await client.storage.prune(dry_run=True)
count  = await client.storage.reindex()
freed  = await client.storage.vacuum()
```

`prune` deletes the response bodies of pages whose records are all stored as
rows. `prune(responses="all")` does the same for single records.
`reindex` rebuilds rows from the bodies still held. `client.storage.clear()`
deletes what is stored, so you would pay for it again.
