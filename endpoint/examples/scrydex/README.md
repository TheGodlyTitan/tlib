# Scrydex

An awaited client for the [Scrydex API](https://scrydex.com): trading cards,
expansions, sealed products and prices. It covers Pokémon, Lorcana, Magic: The
Gathering and One Piece.

This is an example, not the published SDK. For real work use the `scrydex` package,
which adds storage and synchronisation.

## Setup

From the workspace root:

```bash
pip install -e "./endpoint[pydantic]"
PYTHONPATH=endpoint/examples python your_script.py
```

The API needs a key and a team ID, both sent with every request. The example is
imported as `scrydex`, like the SDK, so the two cannot be used together.

## Usage

```python
from scrydex import CreditBudget, Scrydex

budget = CreditBudget(500)

async with Scrydex(
    key, team_id, on_request=budget.check, on_response=budget.record,
) as sx:
    card = await sx.pokemon_cards.retrieve("me2-125")
    async for page in sx.pokemon_cards.search.pages(q="name:Charizard"):
        print(len(page), budget.remaining)
```

`ScrydexGame` is the same API for one game chosen at run time. It offers only what
every game serves:

```python
from scrydex import ScrydexGame

async with ScrydexGame(key, team_id, game="lorcana") as lorcana:
    page = await lorcana.cards.search(q="name:Elsa")
```

## Operations

| Namespace | Calls |
|---|---|
| `pokemon_cards` | `search`, `retrieve`, `price_history.list`, `listings.list` |
| `lorcana_cards`, `mtg_cards`, `one_piece_cards` | `search`, `retrieve`, `price_history.list` |
| `pokemon_expansions`, `one_piece_expansions` | `search`, `retrieve`, `cards.list`, `sealed.list` |
| `lorcana_expansions`, `mtg_expansions` | `search`, `retrieve` |
| `pokemon_sealed` | `search`, `retrieve` |
| `account` | `usage` |

`search` takes a Scrydex query as `q`, with `page` and a `page_size` of 100 at most.
`search` and every `list` return a `Page`, whose records are in `data`. `.pages(...)`
yields every page and `.items(...)` every record.

## Credits

Requests are billed. Price history costs three credits, `account.usage` none, and
anything else one. A failed request is not billed. Each page of a walk is a request.

`CreditBudget` refuses a request that would pass its limit, and raises
`CreditBudgetError` without sending it. Requests in flight together can still pass
the limit, so rely on the account's own cap as the hard one.

The API ignores a parameter it does not know and still charges for the call.

## Errors

Every failure the API answers with is a `ScrydexError`, and also Endpoint's
exception for its status. `code` is the API's own, where it sends one.

| Exception | When |
|---|---|
| `CreditCapError` | The account's credit cap was reached, a 403 |
| `CreditBudgetError` | Your own `CreditBudget` refused the call. Not a `ScrydexError` |

## Tests

```bash
pytest examples/scrydex/tests             # from endpoint/, no network
```

The fixtures are trimmed copies of responses the real SDK recorded.
