# Bugs in the current scrydex SDK

Found while planning and building the rewrite, at commit `5999c72`. All were reproduced offline on Python 3.14.7 with fakes or mock transports, except where a section says otherwise. The current SDK was not changed. Paths are relative to `scrydex/src/scrydex/`.

| ID | Bug | Effect |
|---|---|---|
| SDK-01 | Stale rows are answered from the old stored body | Old prices shown as current |
| SDK-02 | Sealed product bodies are not recognised | Never pruned or reindexed |
| SDK-03 | Language paths are misread | `/ja/` pages never pruned or reindexed |
| SDK-04 | A game client accepts handlers for another game | A wrong `tcg=` filter is not reported |
| SDK-05 | A non-ASCII signature raises `TypeError` | `client.parse` callers get the wrong exception |
| SDK-06 | Only the last `v1` signature is checked | A genuine delivery can be refused |
| SDK-07 | A timestamp of `nan` passes the age check | A signed delivery that never expires |
| SDK-08 | A negative `Content-Length` is not answered | Logged as an internal failure |
| SDK-09 | A header line over 64 KiB is not answered | The same |
| SDK-10 | `repr` of some queries raises `QueryError` | Breaks logging and debugging |
| SDK-11 | Images follow redirects to any host | Content from another host is accepted |
| SDK-12 | `reindex` can put an older body over a newer row | A card goes back to old data and an old fetch time |
| SDK-13 | `reindex` undoes a staleness mark | Prices an event marked stale are served as current |
| SDK-14 | Byte sizes count characters | `stats`, `prune` and `max_response_bytes` undercount non-ASCII bodies |
| SDK-15 | `prune` fails if a stored page holds a record that is not an object | No body can be pruned, and a capped database does not open |
| SDK-16 | A blank webhook secret is accepted | Anyone can sign a delivery |
| SDK-17 | Configuration errors can print the API key | A secret reaches logs |
| SDK-18 | A blank environment variable hides the one in `.env` | Empty credentials are sent |
| SDK-19 | An event is lost if the sender hangs up before its 200 | No handler runs, and nothing is marked stale |
| SDK-20 | An unknown event's `data` is changed or refused | A new kind of event arrives altered, or not at all |
| SDK-21 | `prune` can delete a body that is the only copy | A paid answer is lost |
| SDK-22 | `get_prices` and `get_pop_reports` ignore staleness | Old prices from these two reads |
| SDK-23 | One bad snapshot stops every `refresh_listings` | No listing is refreshed again until that one is deleted |
| SDK-24 | A limited API search can report `complete=True` | Missing matches go unnoticed |
| SDK-25 | `any_of()` and its kind without values crash | A raw `sqlite3.OperationalError` |
| SDK-26 | An expansion search can answer empty from expired rows | Expansions that exist are not found |
| SDK-27 | A sync stops at the first record the models reject | The pages after it are never bought |
| SDK-28 | Tasks that want the same answer each buy it | Credits spent twice |
| SDK-29 | On Windows, a `:` in an image URL leaves an empty file in the cache | An empty image is served from then on |
| SDK-30 | On Windows, a `\` in an image URL reaches another image's file | The wrong image is returned |
| SDK-31 | An image URL that cannot be parsed raises `ValueError` | Callers expect `ImageError` |
| SDK-32 | `prune` can fail while an image is downloaded | `FileNotFoundError` from `prune` or `get_bytes` |
| SDK-33 | Text compared with a number finds nothing in a local search | An empty answer reported as complete |
| SDK-34 | A range operand is sent unquoted | A value can change the meaning of the query |
| SDK-35 | Some bare values are sent as query syntax | `artist="OR"` is sent as an operator |
| SDK-36 | Long value lists crash a local search | A raw `sqlite3.OperationalError` |
| SDK-37 | Unusual values match wrongly or raise raw errors | Wrong matches, or errors outside `ScrydexException` |
| SDK-38 | A collection that shrinks during a walk is recorded as held whole | A record is missing, and `max_age` spares the sync that would find it |
| SDK-39 | One card that fails stops every `refresh_listings` | SDK-23 by another route: a 400 or 500 ends every later call too |
| SDK-40 | Syncs at once each buy, even with `max_age` | Credits spent twice. The same for two refreshes of listings |
| SDK-41 | A listing repeated on a later page is kept twice | A snapshot of 150 holds 149 listings |
| SDK-42 | An image file that is open elsewhere breaks `prune` and reads | `PermissionError` on Windows |
| SDK-43 | On Windows, image names that differ only by case share a cached file | The wrong image is returned |
| SDK-44 | `prune` follows a junction out of the cache folder | Files that are not the cache's are deleted |
| SDK-45 | An image URL may name any port and a login | The login is sent, and any service on that host is asked |
| SDK-46 | Tasks that want the same image each download it | 150 at once send 150 requests |

## SDK-01: Stale rows are answered from the old stored body

- **Seen:** `get_card(raw_prices=True)`, then the row marked stale as a price webhook does, then the same read: one request in total, where two are needed. The same with an expired `entity_ttl`.
- **Cause:** `BaseResource.get` calls `fetch(stored_ok=True)` when the row does not answer (`core/resource.py:321`). With the default `endpoint_ttl=None`, the stored body never expires, so it is replayed.

## SDK-02: Sealed product bodies are not recognised

- **Seen:** `route_for("/pokemon/v1/sealed")` returns `None`.
- **Cause:** `ENTITIES` is keyed `products`, but the path says `sealed` (`storage/manager.py:64`).

## SDK-03: Language paths are misread

- **Seen:** `path_parts("/pokemon/v1/ja/cards")` returns resource `ja` and ID `cards`.
- **Cause:** the parser assumes that resource follows version (`api/utils.py:71`).
- **Not checked:** whether a price event leaves coverage for these paths marked complete.

## SDK-04: A game client accepts handlers for another game

- **Seen:** `PokemonClient(...).event(tcg=TCG.MTG)` is accepted.
- **Cause:** the client reads the class attribute `tcg`, but games declare `GAME` (`core/client.py:163`).

## SDK-05, SDK-06, SDK-07: Signature check

- **Seen:** `v1=é` raises `TypeError`. A header with the right signature first and another after it is refused. `t=nan` with a matching signature is accepted.
- **Cause:** `WebhookReceiver.verify` (`events/receiver.py:161`).
- **Reach:** SDK-07 needs the signing secret. SDK-06 matters only if Scrydex sends two signatures while a secret is rotated, which its docs do not mention.

## SDK-08, SDK-09: Malformed requests

- **Seen:** `ValueError` and `LimitOverrunError` from `_read_request`. From source, `_handle` logs either as an internal failure and closes without a status.
- **Cause:** neither case is caught in `_read_request` (`events/receiver.py`).

## SDK-10: `repr` of some queries raises

- **Seen:** `QueryError` for `any_of`, `none_of` and `has_all` on a text field.
- **Cause:** `__repr__` renders the API form (`query/query.py:160`), which those terms lack.

## SDK-11: Images follow redirects to any host

- **Seen:** a redirect from `images.scrydex.com` to another host was followed, and its content returned.
- **Cause:** `follow_redirects=True` with no second host check (`images.py:434`).
- **Reach:** needs the image host to redirect. No credentials are sent.

## SDK-12: `reindex` can put an older body over a newer row

- **Seen:** a card stored from `cards/{id}`, then again 30 days later from a collection page. After `prune()` and `reindex()`, the row holds the first version and its fetch time.
- **Cause:** a default `prune` removes only collection bodies, so the older single-record body is the one left, and `StorageManager._rebuild` writes it without comparing dates (`storage/manager.py`).

## SDK-13: `reindex` undoes a staleness mark

- **Seen:** `mark_stale(raw_prices=True)` clears the row's flag. `reindex()` sets it again from the same stored body.
- **Cause:** the flags are recomputed from the payload on every write (`storage/repositories/cards.py`, `upsert_card`).

## SDK-14: Byte sizes count characters

- **Seen:** a 34-byte body with a Japanese name is reported as 26 bytes.
- **Cause:** SQLite's `length()` on text counts characters (`storage/repositories/responses.py`, `totals` and `stored`).

## SDK-15: `prune` fails on a record that is not an object

- **Seen:** a stored page with `"data": ["text"]` makes `prune()` raise `sqlite3.OperationalError: malformed JSON`.
- **Cause:** `json_extract` is given the bare text of the record (`storage/manager.py`, `RECORDS_HELD`).
- **Reach:** needs the API to send such a page. With `max_response_bytes` set, the prune on opening would fail too; that part is from source.

## SDK-16: A blank webhook secret is accepted

- **Seen:** with `webhook={"secret": ""}`, or a blank `SCRYDEX_WEBHOOK_SECRET=` in `.env`, a body signed with an empty key passes `verify`.
- **Cause:** the receiver only refuses a secret that is `None` (`config/webhook.py`).
- **Reach:** needs the blank setting, which a copied `.env` template can leave behind.

## SDK-17: Configuration errors can print the API key

- **Seen:** `ScrydexConfig(api_key=...)` beside a `.env` that is not UTF-8 raises a `ValidationError` quoting the key. So does a misspelled setting that holds a secret.
- **Cause:** pydantic quotes the input unless told not to (`config/model.py`).

## SDK-18: A blank environment variable hides the one in `.env`

- **Seen:** `SCRYDEX_API_KEY=""` in the environment and a real key in `.env`: `credentials()` returns an empty key.
- **Cause:** `get_env_fallback` accepts any value that is set (`config/utils.py`).

## SDK-19: An event is lost if the sender hangs up before its 200

- **Seen:** a genuine delivery whose connection drops while the 200 is sent runs no handler. The repeat is answered 200 and runs none either.
- **Cause:** the ID is remembered while reading, but the event is passed on only after the answer is sent (`events/receiver.py`, `_handle`).

## SDK-20: An unknown event's `data` is changed or refused

- **Seen:** `{"x": 1}` arrives as `{"expansion_ids": [], "x": 1}`. If `expansion_ids` is not a list, the delivery is refused with `WebhookError`.
- **Cause:** every payload is read through a model that has that field (`events/models.py`, `WireData`).

## SDK-21: `prune` can delete a body that is the only copy

- **Seen in the rewrite's first version, which had the same logic:** a page whose `data` is not a list counted as held and was deleted. So was a body whose rows another task had written and then rolled back.
- **Cause:** `json_array_length` is 0 for anything but a list, and the bodies are chosen before the write lock is taken (`storage/manager.py`).
- **Not checked:** the current SDK was read for this, not run.

## SDK-22: `get_prices` and `get_pop_reports` ignore staleness

- **Seen in the rewrite's first version:** after `mark_stale`, `get_prices` still returned the old price. The current SDK's queries have no staleness condition either (`storage/repositories/cards.py`), from source.

## SDK-23: One bad snapshot stops every `refresh_listings`

- **Seen:** with a stored listing the models reject, `refresh_listings()` raises `ModelValidationError` before buying anything. With a card the API no longer has, it raises `NotFoundError`, and again on every later call, since that snapshot stays the oldest.
- **Cause:** the snapshots to refresh are read back as models, and a failure ends the loop (`pokemon/listings.py`, `refresh`).

## SDK-24: A limited API search can report `complete=True`

- **Seen in the parity run:** 150 matches, `limit=101`: 101 cards and `complete=True`.
- **Cause:** completeness is counted in records bought, not handed out (`core/resource.py`, `sweep`).

## SDK-25: `any_of()` and its kind without values crash

- **Seen by the agent that built the search:** `search_cards(subtypes=any_of(), local=True)` raises `sqlite3.OperationalError: near ")": syntax error`. The same for `none_of()` and `has_all()`.

## SDK-26: An expansion search can answer empty from expired rows

- **Seen by the agent that built the search:** with `entity_ttl=1` and one expansion read an hour ago, `search_expansions(id=exact("base1"))` returns nothing, from the database.
- **Cause:** the age of the collection is checked, but not whether its rows have expired (`core/expansions.py`).

## SDK-27: A sync stops at the first record the models reject

- **Seen:** `sync_cards()` over 150 cards, the fourth without a name, raises `ModelValidationError` after buying one page of two.
- **Cause:** a sync walks the same generator as `get_all_cards`, which validates each record before it is counted (`core/resource.py`, `sync` and `sweep`).

## SDK-28: Tasks that want the same answer each buy it

- **Seen:** five `get_card` calls at once for one card send five requests.

## SDK-29, SDK-30, SDK-31, SDK-32: Images

All in `images.py`, reproduced by the agent that built the rewrite's images.

- **SDK-29:** `get_bytes(".../pokemon/me1-1/large:x")` raises `OSError` and leaves an empty `large`. `get_bytes(".../large")` then returns `b""` without a request.
- **SDK-30:** with `gundam/EB01-001/large` cached, `get_bytes(".../pokemon/me1-1/..\..\gundam\EB01-001\large")` returns it.
- **SDK-31:** `get_bytes("https://[")` raises `ValueError: Invalid IPv6 URL`.
- **SDK-32:** `prune` reads a file's size after checking that it exists, and a download can rename it in between. Reproduced by forcing that order, not seen by itself.

## SDK-33 to SDK-37: Search values

Found by the stage 5 reviewer, who also saw that both versions built the same `q`, SQL and binds for 12,514 generated queries. All five are fixed in the rewrite. Findings 1, 2, 5, 6 and 7 of [the stage 5 review](review/stage-5.md) hold the examples.

Run in the current SDK on 2026-12-26, over 250 cards with `hp` 360:

- **SDK-33:** `hp=gte("9")` with `local=True` matched 0 cards, and `hp=gte(9)` matched all 250.
- **SDK-36:** `any_of` with 1,100 values raised `sqlite3.OperationalError: Expression tree is too large`.
- **SDK-37:** `contains("\0")` matched every card. A list as a value raised `sqlite3.ProgrammingError`, `gt(2**70)` raised `OverflowError`, and a lone surrogate raised `UnicodeEncodeError`.

SDK-34 and SDK-35 follow from the matching `q` and were not run separately.

## SDK-38: A collection that shrinks during a walk is recorded as held whole

- **Seen:** 250 cards, the first of which goes after page 1 is bought. The walk gives 249 cards without `c100`, coverage says 249 of 249 complete, and `sync_cards(max_age=1 day)` then sends nothing.
- **Cause:** what follows the card that went moves up, so one card moves onto a page already read. The count held still equals the new total (`core/resource.py`, `sweep`).

## SDK-39: One card that fails stops every `refresh_listings`

- **Seen in the rewrite:** a card whose listings answer 400 or 500 stays the oldest snapshot, so every later call stops there too. The current SDK has the same loop without any handling (`pokemon/listings.py`, `refresh`), from source.

## SDK-40: Syncs at once each buy

- **Seen:** two `sync_cards(expansion_id=..., max_age=1 day)` at once over 150 cards sent 4 requests, where 2 are enough. Two `refresh_listings()` at once each bought the one snapshot.

## SDK-41: A listing repeated on a later page is kept twice

- **Seen:** `discover_listings(n=150)` with the last listing of page 1 repeated on page 2 kept 150 listings, 149 of them distinct.

## SDK-42: An image file that is open elsewhere

- **From source:** `prune_folder` calls `path.unlink` and a cached read calls `path.read_bytes`, neither guarded (`images.py`). The rewrite had the same code, and there both raised `PermissionError` on Windows. A cached file of zero bytes is also served as the image.

## SDK-43 to SDK-46: More on images

All four were run against the current SDK on 2026-12-26, on Windows, with a mock in place of the image host.

- **SDK-43:** after `/pokemon/a-1/large`, `/pokemon/A-1/large` returned the first image without a request.
- **SDK-44:** with a junction inside the cache folder, `prune(1)` deleted a file in the folder it points to.
- **SDK-45:** `https://images.scrydex.com:8443/...` was requested, and `https://user:pw@images.scrydex.com/...` was sent with an `Authorization` header.
- **SDK-46:** 150 calls of `get_bytes` for one URL sent 150 requests. The code says so on purpose, as wasted bandwidth.

## Documentation errors

- `README.md` says both that failed requests bill (line 236) and that they do not (line 346). `tests/README.md` says a 4xx bills; `docs/usage.md` says a failure does not. The live docs do not say.
- `README.md` uses `client.usage()`; the method is `client.account.get_usage()`.
- `README.md` says search is not in this release, then documents it.
- `docs/testing.md` (line 17) says a bare `pytest` runs `tests/unit`; `pyproject.toml` says `tests`, which includes the live tests.
- `docs/usage.md` describes a budgeting package that does not exist.
- `examples/13_usage_checking.py` is empty.
