# API endpoints

The API surface as observed from the Scrydex documentation and site. It is a
record of what exists, not of what the SDK implements. Re-check it before
building a game namespace, since nothing here is guaranteed current.

Base URL: `https://api.scrydex.com`. Every endpoint is a GET.

## Path shape

```text
/{tcg}/v1/{resource}/{id}
/{tcg}/v1/{resource}/{id}/{sub-resource}
/{tcg}/v1/{language}/{resource}          # Pokémon only, so far
```

Three observations the SDK is built on:

1. The resource vocabulary is shared. `cards`, `expansions`, `sealed`,
   `listings` and `price_history` mean the same thing in every game, which
   is what makes generic resource classes possible.
2. Availability is not shared. Each game serves a subset, so a resource
   class must only be attached where the API serves it.
3. Only the path differs between games. A resource implementation needs
   its path, its model and its cache tier, and nothing else.

## Availability

| Game | Path segment | Cards | All cards | Expansions | Expansion cards | Sealed | Listings | Price history |
|---|---|---|---|---|---|---|---|---|
| Pokémon | `pokemon` | yes | yes | yes | yes | yes | yes | yes |
| Lorcana | `lorcana` | yes | yes | yes | — | — | — | yes |
| MTG | `magicthegathering` | yes | — | yes | — | — | — | yes |
| Gundam | `gundam` | yes | yes | yes | — | — | — | yes |
| One Piece | `onepiece` | yes | yes | yes | yes | yes | — | yes |
| Riftbound | `riftbound` | yes | yes | yes | yes | yes | — | yes |

A dash means it was not found in the documentation, which is not proof it
does not exist. Confirm before concluding a resource is unavailable.

Availability also depends on the account. Price history costs three credits
and needs the Growth plan or above; Vision costs five and needs the same.
Everything else costs one credit and is available on every plan. The plan
table and the gating rules are in [usage.md](usage.md).

## Pokémon

```text
GET /pokemon/v1/cards
GET /pokemon/v1/cards/{id}
GET /pokemon/v1/cards/{id}/price_history
GET /pokemon/v1/cards/{id}/listings
GET /pokemon/v1/expansions
GET /pokemon/v1/expansions/{id}
GET /pokemon/v1/expansions/{expansion_id}/cards
GET /pokemon/v1/expansions/{expansion_id}/sealed
GET /pokemon/v1/sealed
GET /pokemon/v1/sealed/{id}
GET /pokemon/v1/listings
GET /pokemon/v1/listings/{id}
```

`expansions/{id}/sealed` and the `sealed` collection are undocumented and
**unconfirmed** on the same terms, and are implemented anyway as
`get_expansion_products` and `get_all_products`. Record the answer here
when someone makes the call.

`cards/{id}/listings` is undocumented and **unconfirmed**: it was given to
the SDK by the owner, and `discover_listings` assumes it answers with the
same page envelope every other collection uses. The first call either
returns one or raises; it costs a credit only if it answers. Record the
answer here when someone makes it.

The `listings` collection and `listings/{id}` are not implemented. The
collection is every listing of every card, unbounded and growing with every
sale, so there is no `total_count` that makes walking it safe and no
timestamp that makes storing the result honest; the SDK stores snapshots of
one card's listings instead — see
[resources.md](resources.md#listings-are-not-synced). `listings/{id}` went
with the per-listing table it was the only reader of.

**`orderBy` on listings is unconfirmed.** `ListingSort` maps its four
members onto `orderBy=-sold_at`, `sold_at`, `price` and `-price`, taken from
the listing model's own field names and the `-` prefix the documented
`orderBy` examples use. Neither the field names nor the prefix has been
confirmed against this endpoint. An `orderBy` the API does not understand is
*ignored rather than rejected* and the page is served at full cost (see
[usage.md](usage.md)), so a wrong value is a snapshot that claims an order
it does not hold rather than an error. One `discover_listings` call per sort
order settles it; record the answer here.

### Language

Without a language segment, responses contain cards in every language.

```text
GET /pokemon/v1/cards        # all languages
GET /pokemon/v1/en/cards     # English only
GET /pokemon/v1/en/expansions
GET /pokemon/v1/ja/cards     # Japanese only
GET /pokemon/v1/ja/expansions
```

The language is part of the cache key, since the same path returns different
data per language. See [resources.md](resources.md).

## Lorcana

```text
GET /lorcana/v1/cards
GET /lorcana/v1/cards/{id}
GET /lorcana/v1/cards/{id}/price_history
GET /lorcana/v1/expansions/{id}
```

`GET /lorcana/v1/expansions/{expansion_id}/cards` is **not** confirmed and
is deliberately absent from the list above. The SDK implements it anyway,
as `lorcana.get_expansion_cards`, on the same grounds as Gundam's: the
first call either works or raises `NotFoundError`, and costs a credit
only if it works. Record the answer here when someone makes that call.

## Magic: The Gathering

```text
GET /magicthegathering/v1/cards/{id}
GET /magicthegathering/v1/cards/{id}/price_history
GET /magicthegathering/v1/expansions/{id}
```

The path segment is `magicthegathering` while the SDK calls the game
`mtg` everywhere else. That is a documented fact about the API and **no
v1.0 code implements a mapping for it**: a resource declares its own
literal path, the transport sends the path it is given, and only `pokemon/`
is populated in v1.0. Whoever adds the game writes
`magicthegathering/v1/...` into its resources and nothing anywhere
translates.

## Gundam

```text
GET /gundam/v1/cards
GET /gundam/v1/cards/{id}
GET /gundam/v1/cards/{id}/price_history
GET /gundam/v1/expansions
GET /gundam/v1/expansions/{id}
```

All three of the undocumented ones were confirmed on 2026-11-19: the card
collection by the owner, `expansions/{id}` by a stored response body for
`GD06`, and the expansion collection by probe_gundam_expansion.py. Only
the documentation was ever missing them, which is what the dash in the
matrix means.

`GET /gundam/v1/expansions/{expansion_id}/cards` is **not** confirmed and
is deliberately absent from the list above. The SDK implements it anyway,
as `gundam.get_expansion_cards`, on the grounds that two of this row's
three dashes were already wrong: the first call either works or raises
`NotFoundError`, and costs a credit only if it works. Record the answer
here when someone makes that call.

## One Piece

```text
GET /onepiece/v1/cards
GET /onepiece/v1/cards/{id}
GET /onepiece/v1/cards/{id}/price_history
GET /onepiece/v1/expansions/{id}
GET /onepiece/v1/expansions/{expansion_id}/cards
GET /onepiece/v1/sealed/{id}
GET /onepiece/v1/sealed
GET /onepiece/v1/expansions/{expansion_id}/sealed
```

The single product is documented. `sealed` and
`expansions/{id}/sealed` are **unconfirmed** — the path block lists
neither — and are implemented anyway as `get_all_products` and
`get_expansion_products`, on the same terms as Pokemon's. Record the
answer here when someone makes the call.

## Riftbound

```text
GET /riftbound/v1/cards
GET /riftbound/v1/cards/{id}
GET /riftbound/v1/expansions/{id}
GET /riftbound/v1/expansions/{expansion_id}/cards
GET /riftbound/v1/sealed/{id}
```

## Account

```text
GET /account/v1/usage
```

Returns `total_credits_consumed`, `overage_credits_consumed`,
`credits_remaining`, `period_start`, `period_end` and `daily_usage`. It
costs no credit, which is what makes enforcement possible. See
[usage.md](usage.md).

## Vision

Not documented here. Out of scope until the `VisionClient` is built, and its
endpoints need recording first.

## Pagination

Confirmed against `/pokemon/v1/cards` on 2026-11-11:

```json
{
    "page": 1,
    "page_size": 100,
    "count": 100,
    "total_count": 48054,
    "data": []
}
```

- `page` and `page_size` are the parameters, echoed back in the response.
- The default page size is 100, and the documentation gives 100 as the
  highest allowable value, so the default is also the maximum.
- `count` is the records in this page, `total_count` the records in the
  whole collection.
- **A page costs one credit, whatever it holds.** Measured 2026-11-12: a
  page of 25 and a page of 1 cost a credit each.
- **48,186 Pokémon cards**, read on 2026-11-28; it was 48,054 on
  2026-11-11, so the catalogue grows and any count here is a reading rather
  than a constant. At a hundred per page — the documented maximum — that is
  482 requests for a full sweep, so 482 credits, about a tenth of a Starter
  month, and no pagination choice can reduce it.

**Invalid query parameters are ignored, not rejected.** `?page=not-a-number`
returned 200 with page 1 and a full hundred records, at full cost. Nothing
in the API tells a caller their parameter was wrong, so the SDK validates
them before sending. A silently unfiltered response is worse than an error:
it costs the same and looks like an answer.

Single-record and error responses also carry a `_cache_metadata` block;
the collection response did not. See [http.md](http.md).

## Catalogue sizes

What a full sweep of a collection costs, at one credit per page of a
hundred records. Each figure is a reading rather than a constant: a
catalogue grows, so a sweep priced off this page is an estimate.

| Game | Cards | Expansions | Sealed products |
|---|---|---|---|
| Pokémon | 48,186 (2026-11-28) | 464 (2026-11-27) | 2,702 (2026-11-25) |
| One Piece | unread | unread | 382 (2026-11-25) |
| Magic: The Gathering | unread | unread | not served |
| Lorcana | unread | unread | not served |
| Gundam | unread | unread | not served |
| Riftbound | unread | unread | not served |

An `unread` cell is a `total_count` nobody has paid the one credit to
read. `Namespace.get_all_cards` and `Namespace.sync_cards` point here
for what a catalogue costs.

## The `q` parameter

`/pokemon/v1/cards` serves `q`. Measured 2026-11-28 by
`scripts/probes/probe_card_search.py` — one control and seven query forms,
one request and one credit each. The control read `total_count` 48,186.

| Form sent | Answer | What it was asking |
|---|---|---|
| `name:Charizard` | 200, 237 | the simplest form there is |
| `name:Charizard supertype:Pokemon` | 200, 235 | a space-separated AND |
| `!supertype:"Pokémon"` | 200, 39,864 | the exact marker, quoted, non-ASCII |
| `subtypes:(Basic OR Stage)` | **500** | a parenthesised OR inside a field |
| `-!subtypes:ex` | **400** | negation and the exact marker together |
| `notafield:xyz` | 200, **0** | an unknown field |
| `name:charzard~1` | **400** | the fuzzy form |

Four things follow, and the SDK acts on each in
[queries.md](queries.md):

1. **`q` is read, and the exact marker with it.** A bare term, a
   space-separated AND, and `!field:"value"` — quotes and a non-ASCII
   character included — all narrow the collection.
2. **Grouping is not served.** `field:(a OR b)` is answered with a 500,
   not a parse error, so what breaks is inside the API rather than in the
   query. This is what made a live `search_cards` fail on 2026-11-27: the
   example's query carried `any_of`.
3. **Negation and the exact marker do not combine.** `-!field:value` is a
   400.
4. **An unknown field is not ignored — it matches nothing.** Unlike
   `page=not-a-number` above, which is dropped and the page served in
   full, `notafield:xyz` returned `total_count` 0. It still bills — it
   is a 200 — but a zero is at least visible where an unfiltered page is
   not.

Every refusal above is a 4xx or 5xx, and none of them bills — see
[usage.md](usage.md). What they buy is an error instead of an answer,
which is why the SDK renders none of these three forms and raises
instead.

## Unanswered

- **Which OR form the API does serve**, if any. The grouped form is
  measured dead; `(field:a OR field:b)` — clause-level, which the renderer
  emits for `|` — is untested, and so is whether the 500 is about the
  parentheses or about the `OR`. Two requests, two credits, the owner's to
  run. Until then `any_of`, `none_of` and `|` have no API form.
- Sorting and field selection. `scripts/probes/probe_listing_sort.py` is
  written and unrun, and settles `orderBy`'s casing and `ListingSort` with
  it.
- Whether every collection endpoint reads `q` the same way. Only
  `/pokemon/v1/cards` was probed.
- Whether the envelope is identical across games.
- Whether `expansions` without an identifier is served by every game that
  serves a single expansion.
- Whether languages exist for any game besides Pokémon.
- Whether a collection page costs more than one credit. Still open in
  [usage.md](usage.md).

Recorded responses for each game are in [../json/](../json/).
