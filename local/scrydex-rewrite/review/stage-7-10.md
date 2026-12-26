# Stage 7 and 10 review, and the review of the fixes to stages 5, 6 and 9

Two Opus reviews of one frozen copy, on 2026-12-26, with Endpoint as it is at commit `5a10cd0`. Every finding was reproduced by running code, unless it says "from reading". **All are fixed**, each code fix with a test that failed first.

## The fixes to stages 5, 6 and 9

| # | Finding | Fix | Test, in `resources/test_paid_answers.py` unless named |
|---|---|---|---|
| 1, must fix | A walk that found a collection not to be whole left its older "held whole" row. Searches then answered 150 of 151 cards, free, with `complete=True`, and never recovered | Such a walk deletes the row, unless a later reading wrote it | `test_a_sync_that_missed_a_new_record_ends_that_it_is_held` and the two beside it |
| 2 | A slow read that ended after a sync put its older date over the sync's, so `max_age` bought everything again | An older reading never replaces a later one | `test_an_older_walk_does_not_undo_a_newer_sync` |
| 3 | A search with a `limit` could report `complete=True` with a record missing, after its walk had started again | Only records of the reading under way count | `test_a_limit_counts_only_the_records_that_are_still_there` |
| 4 | Two walks over a growing collection bought one page twice | A page bought after the walk's own newest page is taken | `test_a_page_another_walk_just_bought_is_not_bought_again` |
| 5 | asyncio could report a failure whose waiting tasks were all cancelled | Every shared call has its failure read | `utils/test_shared_calls.py` |

Confirmed sound: 2,000 random schedules on `SharedCalls`, 480 on the real client, marks with two clients on one file, about 7,000 random searches against a plain Python oracle over six games, listings, and 500 random image runs.

## Stages 7 and 10

| # | Finding | Fix |
|---|---|---|
| 1, must fix | The docs did not say that a repeated search is answered from its stored pages, by default for ever, also with `local=False`. The current SDK does the same and documents it | `docs/searching.md`, `docs/reading-data.md` and the docstring of `search_cards` |
| 2, must fix | The sample in `docs/testing.md` failed: `transport.requests` is `calls` | Fixed, and `test_the_samples_of_a_page_run` now runs every Python sample in the docs and the README |
| 3 | `start()` on a closed client opened the port, then answered events with 500 | Raises `LibraryError` |
| 4 | A closed `LocalScrydex` could be entered | Raises `LibraryError` |
| 5 | Nothing said that a client closes the transport it is given | Documented |
| 6 to 12 | Inaccurate claims on the timeout, the retry wait, the image cap, `prune`, `as_of` and an example, and differences missing from `docs/changes.md` | Corrected |
| 13 to 18 | Six breaks no test noticed: `limit` of two searches, `endpoint_ttl`, `max_response_bytes`, `expansion_ids`, `log_level`, and waiting for an answer while closing | A test for each. Each break was made again, and is noticed |

Confirmed sound: 785 steps run on both SDKs over a loopback server, for all six games on `Scrydex`, on the single-game clients and on `LocalScrydex`. The differences are those in `docs/changes.md`, and some in storage counts and printed listings that were not each traced. `LocalScrydex` sent nothing from any call tried.

## Not checked

The live API, Linux and macOS, two separate processes on one file, a real transport shared by two clients, and the install commands in the README.
