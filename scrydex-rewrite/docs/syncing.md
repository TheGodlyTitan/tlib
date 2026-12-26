# Syncing and `max_age`

A `sync_` call buys records again and stores them. It returns how many it
stored, not the records.

```python
from datetime import timedelta

await client.pokemon.sync_cards(card_id="base1-4")
await client.pokemon.sync_cards(expansion_id="base1")
await client.pokemon.sync_expansions(max_age=timedelta(days=1))
await client.pokemon.sync_products(expansion_id="base1")

result = await client.pokemon.sync_catalog(expansion_id="base1")
print(result.cards, result.expansions, result.products)
```

`sync_cards` with no ID buys every card of the game, at one credit for each 100.
`sync_catalog` buys expansions, cards and sealed products. Listings are not
synced: see [reading data](reading-data.md#market-listings-pokémon).

A sync needs `storage.enabled`, or it raises `StorageRequiredError`.

## `max_age`

With `max_age`, nothing is bought that was already bought that recently. Without
it, the call always buys.

**`max_age` counts age alone.** It spares a sync even after an event has marked
prices stale. So a price handler that wants fresh rows leaves `max_age` out. A
`get_` call with `raw_prices=True` does buy stale prices again.

A collection with a record that cannot be stored as a row counts as read for
`max_age`. Searches over it never say `complete`.

## Languages

The API has separate Pokémon paths for English and Japanese.

```python
from scrydex.pokemon import Language

await client.pokemon.sync_catalog(language=Language.JAPANESE)
```

Any other language, or game, raises `UnsupportedLanguageError` before a request.
Sealed products are not separated by language.
