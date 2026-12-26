# Stage 5 review: query, search, and the fixes to stages 1 to 4

## State on 2026-12-26

**All 11 findings are fixed**, each with a test that failed first. The text below describes the code as it was reviewed.

| Finding | Fix | Test |
|---|---|---|
| 1 | Operands are read as the field's own type, in `query/operands.py`. What cannot be is bought and not answered locally | `query/test_held_whole.py` |
| 2 | A range takes numbers and dates only | `test_a_range_takes_only_numbers_and_dates` |
| 3 | `utils/shared_calls.py`: one call for everyone waiting, failure included. 30 reads of a missing card: 3.46 s and 30 requests before, 0.20 s and 1 after. `PlanAccess.read` had the same fault | `resources/test_shared_answers.py` |
| 4 | The cancellation is raised, and the storage failure logged | `test_a_cancellation_is_not_lost_when_saving_then_fails` |
| 5 | Reserved words and values with `<`, `>` or `=` are quoted. Loose empty text is refused, since it matches every record that has the field | `test_text_that_reads_as_syntax_is_quoted` |
| 6 | Values are bound as one JSON array. Too long a pattern raises `QueryError` | `test_a_list_of_values_has_no_limit` |
| 7 | Such values raise `QueryError`, and `any_of` compares each by its own type | `test_a_value_neither_source_can_take_is_refused` |
| 8 | Marks are in the table `scrydex_marks`, read before sending and compared in the saving transaction | `test_an_event_another_client_took_overtakes_an_answer_too` |
| 9 | A walk that starts again takes any page bought since the change was seen, also by another walk | `test_a_page_just_bought_is_not_bought_again_when_a_walk_restarts` |
| 10 | `serve()` answers the deliveries it has read, and waits for their handlers | `test_a_delivery_being_accepted_is_finished_before_the_end` |
| 11 | Every SQLite failure but a broken constraint or a misused connection is a `StorageError` | `test_a_damaged_file_raises_a_storage_error` |

## The review

Opus review of a frozen copy, stopped early. Findings 1 to 9 and 11 were reproduced by running code; 10 was reproduced on the receiver alone. Paths are under `scrydex-rewrite/src/scrydex/`, and line numbers are from the frozen copy.

Old and new gave the same `q`, SQL, binds and errors on 12,514 generated queries, except for the intended empty-collection errors. So 1, 2, 5, 6 and 7 are inherited from the current SDK and belong in [scrydex-bugs.md](../scrydex-bugs.md) as well. **3 is a regression from the fixes made after review 4.**

## Must fix

1. **Automatic routing gives a wrong free answer and calls it complete.** `query/op.py:39`, `query/search_term.py:34`, `query/sql.py:104-125, 202-214`
   - Text operands count as mode-stable, but SQLite never equates text with a JSON number and compares text ranges as text.
   - With the expansion held whole and `local=None`: `expansion.total=exact("130")` and `hp=gte("9")` each returned 0 of 150, `source=local`, `complete=True`. `total=gte("1")`, `national_pokedex_numbers=exact("6")` and `is_online_only=exact("false")` were empty and complete. `release_date=exact("2025-11-14")` misses a row holding `2025/11/14`, and `gte(datetime(2025, 11, 14))` misses that same day.
   - With `local=True`, `hp=gte("100")` also matched hp 90.
   - Fix: convert operands to the field's type and normalise dates on both sides. Where that can't be done, don't count the term as mode-stable.
2. **A range operand can change the meaning of `q`.** `query/lucene.py:86-96`
   - Range values are written unquoted: `hp=gt("1 TO *} OR name:{*")` was sent as `hp:{1 TO *} OR name:{* TO *}`.
   - Fix: refuse text that isn't a number or date. Quoting is the alternative, but how the live API reads a quoted bound is unmeasured.
3. **Waiters repeat a failure one after another (regression).** `resources/resource.py:76`, `fetch/page_walk.py:160`, `fetch/fetcher.py:57`
   - The request lock is held through the send, so if the holder fails each waiter sends its own request in turn. 30 simultaneous reads of a missing card at 0.1 s each took 3.36 s, against 0.19 s before.
   - Fix: share one in-flight result per request, failure included. A cancelled leader must not cancel the others.
4. **A cancellation is lost if saving then fails.** `fetch/fetcher.py:130-145`
   - If the retried `_save` raises `StorageError`, it replaces the `CancelledError`, and a task looping on `except ScrydexException` runs on.
   - Fix: when `cancelled` is set and the retry raises, log the failure and raise `cancelled`.
5. **Bare values can be read as syntax.** `query/lucene.py:44, 116-128`
   - Not quoted: `""`, `>5`, `<5`, `=x`, `OR`, `AND`, `NOT`, `TO`. `search_cards(name="", hp=">5", artist="OR")` sent `artist:OR hp:>5 name:`. The API's reading of that is unmeasured.
   - Fix: quote empty strings, the reserved words, and values containing `<`, `>` or `=`. Consider refusing `""`, which locally matches every non-null value.
6. **Long value lists fail with a misleading error.** `query/sql.py:75-85, 126-131`, `storage/repositories/repository.py:28-33`
   - `any_of` fails at 999 values and `has_all` at 1,100 with `StorageError: the database cannot be used: Expression tree is too large`. Text of 50,001 characters fails the same way.
   - Fix: bind the values as one JSON array and test through `json_each(?)`. Report a pattern that is too long as `QueryError`.
7. **Other bad values give wrong matches or raw errors.** `query/build.py:63`, `query/sql.py:147, 202`
   - `contains("\0")` matched every row. `number=any_of("TG01", 5)` missed `TG01`, because one number casts the column for every value. `number=lt(5)` matched `TG01`.
   - Raised outside `ScrydexException` at the first read: `subtypes=["a"]` and `any_of(["a"])` (`ProgrammingError`), `gt(2**70)` (`OverflowError`), a lone surrogate (`UnicodeEncodeError`, API searches too).
   - Fix: refuse unsupported types, NUL, surrogates and oversized integers with `QueryError` in `check_values`; cast per value in `any_of`.
8. **An event taken by another client on the same file is still overtaken.** `storage/storage.py:86-88, 204-222`
   - Marks live in one storage object's memory. With A's request in flight, B took the price event, and A's answer was stored as up to date. A webhook process beside a reader process has the same hole.
   - Fix: keep the marks in a table and compare them inside the save transaction.

## Optional

9. **A growing collection buys a page twice.** `fetch/page_walk.py:111-115`. With page 1 stored and the collection grown from 250 to 251, the pages bought were `[2, 1, 2, 3]`. On the restart, reuse pages this walk has just bought.
10. **A handler can start after `serve()` has returned.** `events/receiver.py:160-171, 186-198`. Seen when `serve` is cancelled while `prepare` runs. Track connections being accepted and wait for them before gathering handlers.
11. **A corrupt file raises raw `sqlite3.DatabaseError`.** `storage/repositories/repository.py:32`. Translate the corruption and not-a-database codes too, but leave `IntegrityError` and `ProgrammingError`, which `store()` relies on.

Worth knowing: reads share one connection thread with writes. While another process held the write lock for 3 s and a write was queued, reading a held card took 3.1 s. With `LOCK_TIMEOUT` that could reach 30 s.

## Surviving mutants

About 40 of 90 ran, against `tests/unit/query` and `tests/unit/resources` only. 19 survived:

- `sql.py`: the escaping of `\`, `%` and `_` in LIKE can each be removed. **The most important gap.**
- `tree.py`: `found & ids` to `found | ids`; the intersection replaced by the last clause; the `expansion.id` check loosened to any path ending in `id`.
- `op.py`: `EXISTS` and `MISSING`, or `BETWEEN`, dropped from `MODE_STABLE`.
- `search_term.py`: `bool(values) and all(` to `any(`, and to `all(`.
- `build.py`: vocabulary checked on the first value only; the enum exemption in the loose-ID warning; `field=` left out of the `None` error.
- `field_path.py`: the two-lists refusal removed; `list_at = index` to `0`; the multi-type union guard removed; the bare-`list` guard removed. The last two may be equivalent.
- `lucene.py`: booleans rendered as `True` instead of `true`.

`probes-5/mut.py` holds the full mutant list.

## Confirmed sound

- SDK-24, SDK-25 and SDK-26 reproduce in a copy of the current SDK and are fixed here.
- Every value is bound in SQL, and field names are refused unless they are model fields.
- `SearchResults`: state before reading, `first`, a break and a second read.
- Closing at 0 to 8 event-loop turns after a billed request: always stored, 18 runs on the mock transport.
- 6 processes opening one new file at once, 8 rounds: 48 of 48 succeeded.

## Not checked

Mutants for the rest of `sql.py`, `search_results`, `search_query`, `resources/*` and `page_walk`; a real HTTP transport while closing; searches on games other than Pokémon beyond a diff of the params; how the live API treats case, quoted bounds and reserved words.
