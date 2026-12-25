# Bugs in the current scrydex SDK

Found while planning and building the rewrite, at commit `5999c72`. All were reproduced offline on Python 3.14.7 with fakes or mock transports, except SDK-21 and SDK-22, as noted there. The current SDK was not changed. Paths are relative to `scrydex/src/scrydex/`.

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

## Documentation errors

- `README.md` says both that failed requests bill (line 236) and that they do not (line 346). `tests/README.md` says a 4xx bills; `docs/usage.md` says a failure does not. The live docs do not say.
- `README.md` uses `client.usage()`; the method is `client.account.get_usage()`.
- `README.md` says search is not in this release, then documents it.
- `docs/testing.md` (line 17) says a bare `pytest` runs `tests/unit`; `pyproject.toml` says `tests`, which includes the live tests.
- `docs/usage.md` describes a budgeting package that does not exist.
- `examples/13_usage_checking.py` is empty.
