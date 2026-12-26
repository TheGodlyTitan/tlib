# Stage 6 review: syncs, products, listings

## State on 2026-12-26

**All 9 findings are fixed.** Every one reproduced, with a test that failed first. The text below describes the code as it was reviewed.

| Finding | Fix | Test |
|---|---|---|
| 1 | A reading whose total fell is not complete | `test_a_collection_that_shrinks_during_a_walk_is_not_held` |
| 2 | A snapshot is replaced only if it is still the one listed. Refreshes at once share a purchase | `test_a_refresh_leaves_a_snapshot_bought_meanwhile` and the two after it |
| 3 | Any failure of one card counts as a try. One that every card would meet does not: a lost connection, refused credentials, a rate limit or the credit cap. A listing that is no object is left out | `test_a_card_that_always_fails_does_not_stay_first_in_line` |
| 4 | Raises `ModelValidationError` | `test_a_sync_of_a_record_that_cannot_be_kept_says_so` |
| 5 | When a collection was last read is kept apart from whether it is held, in `scrydex_reads`, as the owner decided | `test_an_unusable_record_does_not_make_every_sync_buy` |
| 6 | Shares one call, as in stage 5 finding 3 | `test_syncs_with_a_max_age_at_once_buy_once` |
| 7 | The snapshot is written in the transaction of its last page | `test_a_cancelled_purchase_still_keeps_the_snapshot` |
| 8 | Each listing is kept once | `test_a_listing_repeated_on_a_later_page_is_kept_once` |
| 9 | The docstring says what is spared | |
| Client types | `GameClient` no longer inherits a namespace of `Any` | `tests/typing/clients.py` |
| Whole numbers | `n` and `limit` raise `TypeError` before buying. With `limit=1.5` a walk had no end but the last page | `test_a_number_that_is_not_whole_is_refused_before_buying` |

## The review

Opus review of a frozen copy, stopped early. None was reproduced at the time: all come from reading, and no probe or mutant ran. Write the failing test first; if it passes, the finding was wrong. Paths are under `scrydex-rewrite/src/scrydex/`.

## Must fix

1. **A collection that shrinks during a walk is recorded as held whole, with a record missing.** `fetch/page_walk.py`: `_finish`, `_note`, `_record_coverage`
   - Take 250 cards. Card 1 vanishes after page 1 is bought, so the total becomes 249, later pages shift by one and card 101 is never served. The walk holds 249 distinct IDs, the vanished one included, which equals the last total. Coverage is written.
   - Then `get_all_cards` and `get_expansion_cards` answer without card 101, `max_age` spares the sync that would find it, and a search can report `complete=True`.
   - The "Known limit" in `plan.md` covers only an unchanged total; this one is detectable. The current SDK has the same fault.
   - Fix: a reading isn't complete if `total_count` fell between its pages.
   - Test: delete `held[0]` after page 1 is answered, then check coverage and the next `max_age` sync.
2. **`refresh_listings` can replace a newer, larger snapshot with a smaller one.** `pokemon/listings.py`: `refresh`, `_replace`
   - `oldest()` reads every snapshot before the first purchase. If `discover_listings("b", n=150)` finishes meanwhile, the refresh later buys "b" at its old `n=5` and overwrites the 150. Two refreshes at once buy everything twice, and `clear()` during a refresh lets it recreate cleared snapshots.
   - Fix: re-read the row just before buying each one; skip it if it's gone or its `tried_at` changed.
3. **One card that always fails, other than with a 404, still blocks every refresh.** `pokemon/listings.py`: `refresh`. SDK-23 by another route.
   - A 400, a 500 or an answer that isn't a page ends the loop without `note_try`, so that snapshot stays oldest and every later call stops there.
   - A listing that isn't an object makes `response.stamp` raise a bare `TypeError`.
   - Fix: call `note_try` on any failure for one card, then re-raise. Turn a listing that isn't an object into an SDK error, or skip it.

## Optional

4. **`sync_cards(card_id=...)` can return 0 after paying.** `resources/resource.py`: `sync_record`. An answer that can't be a row gives 0 and a log warning, but 0 is documented as "`max_age` prevented it". Raise instead, as the page path does.
5. **One record that can't be a row stops `max_age` from ever sparing that collection.** `fetch/page_walk.py`: `_finish`. 149 held of 150 is never complete, so every scheduled sync pays in full. Needs a decision, such as recording when a collection was last read separately from whether it's held.
6. **Simultaneous identical syncs each buy, even with `max_age`.** `resources/resource.py`: `sync_record`, `sync_pages`; `fetch/page_walk.py`: `_load`. The age is checked without a lock. Check it again under one.
7. **Cancelling `discover_listings` after its answer arrives loses the snapshot.** `pokemon/listings.py`: `_replace`. The body is stored, but `get_listings` never reads bodies.
8. **Listings aren't deduplicated across pages.** `pokemon/listings.py`: `_replace`. A sale added between pages repeats a listing, and the repeat counts towards `n`. Drop repeated IDs, as `PageWalk` does.
9. **The `max_age` wording of `refresh_listings` isn't exact.** `pokemon/namespace.py`. The filter uses `tried_at`, so an old snapshot whose card returned 404 recently is skipped; the docstring says "Only those older than this".

## Decision for the owner

`max_age` ignores staleness marks and features. After a price event, `sync_cards(raw_prices=True, max_age=day)` is still spared. The docstring and the current SDK both say age alone counts, so this isn't filed as a bug, but a caller syncing from a price handler would get nothing.

## Suspected

- **Client types may collapse to `Any`.** `GameClient` inherits `Namespace[Any, Any, Any]` and comes before `PokemonNamespace` in `PokemonClient`. A clean strict mypy run wouldn't show it. Check `reveal_type` on `get_card`, `get_product` and `get_expansion_cards`, on the client and on the namespace. **Stage 7 copies this pattern to five games.**
- A non-integer `n`, such as 1.5, may pay for a page and then fail on `listings[:n]`.

## Differences from the current SDK missing from plan.md

- Coverage is dated from the oldest page; the current SDK uses the last.
- A sync counts distinct rows held; the current SDK counts every record, repeats included.
- A record without an ID is skipped; the current sync fails on it.
- Listing order given as text works, and an unknown order raises `ValueError` before anything is sent.
- `refresh_listings` doesn't count a card that has gone, where the current SDK raises (SDK-23).

## Not checked

Every probe, the mutation run, the typing check, the coding-rules scripts, and Python 3.12. From reading, no test covers findings 1 to 8, syncs during an event, `clear` or a cancellation, simultaneous refreshes, or short listing pages.
