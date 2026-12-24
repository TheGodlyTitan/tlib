# errors.status
Verdict: minor changes
Verified: 2026-12-23, 1 confirmed, 0 revised, 0 rejected

## errors.status-01: No test checks two promises of `combine_errors`
- Verdict:   confirmed -- both mutants pass the full suite on 3.14, and each test fails on its own mutant
- Final severity: low
- Where:     `combine_errors`, lines 164-180; the tests belong in `tests/test_error_base.py`
- Type:      test
- Severity:  low
- Problem:   The code is right today, but two of its promises can break unnoticed. First, the docstring says what `base` defines wins over `error`. An SDK whose `ERROR_BASE` defines its own `retry_after` relies on this. Second, the combined class is kept per pair. If it were kept by the status class alone, two SDKs in one process would raise each other's errors, and `except` clauses would miss them.
- Evidence:  Two changes to a copy of the module each leave the whole `tests` folder passing (1603 passed, 1 skipped):

  ```python
  # Mutation 23: the parents of the built class swapped
  (error, base),       # was (base, error)

  # Mutation 22: the lookup ignores the base
  combined = next((v for (b, e), v in COMBINED_ERRORS.items() if e is error), None)
  # was COMBINED_ERRORS.get((base, error))
  ```

  The existing tests use one `ERROR_BASE` (`ApiError`), and it defines nothing that a status class also defines.
- Fix:       No source change. Add to `tests/test_error_base.py`:

  ```python
  def test_the_base_wins_over_the_class_for_the_status():
      class Late(HTTPStatusError):
          retry_after = 5.0

      class Slow(Api):
          ERROR_BASE = Late

      error = fail(lambda api: api.things.read(), 429, kind=Slow)
      assert isinstance(error, RateLimitError)
      assert error.retry_after == 5.0


  def test_two_clients_do_not_share_a_combined_class():
      class OtherError(HTTPStatusError):
          """Another API's own error."""

      class Other(Api):
          ERROR_BASE = OtherError

      first  = fail(lambda api: api.things.read(), 404)
      second = fail(lambda api: api.things.read(), 404, kind=Other)
      assert isinstance(second, OtherError)
      assert not isinstance(second, ApiError)
      assert not isinstance(first, OtherError)
  ```

  Tried in a copy: `tests/test_error_base.py` passes on Python 3.12 and 3.14 (21 passed), the full `tests` folder passes on 3.14, and ruff is clean. With the new tests, mutation 23 fails the first one and mutation 22 fails the second.
- Trade-off: None. Tests only.
- Test:      The two tests above.

## Elsewhere
None.

## Mutations
"Related" is `tests/test_error_base.py tests/test_core.py tests/test_execution.py`, run with `-x`. "Full" is the `tests` folder. All ran on Python 3.14. The test named is the first that failed.

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 0 | - | Unmutated copy | full | 1603 passed, 1 skipped | Baseline |
| 1 | 56 | `status_code` returns 500 | related | Caught by `test_a_caller_revalidating_itself_sees_the_304` | Covered |
| 2 | 64 | `body` reads JSON only, without the codecs | related | Caught by `test_an_error_carries_the_apis_own_message` | Covered |
| 3 | 72 | `detail` returns `str(self)` | related | Caught by `test_an_error_carries_the_apis_own_message` | Covered |
| 4 | 80 | `__str__` uses `self.detail` | related | Caught by `test_an_exception_may_define_its_own_detail_and_constructor` | Covered |
| 5 | 81 | `__str__` leaves out the explanation | related | Caught by `test_an_error_carries_the_apis_own_message` | Covered |
| 6 | 83 | `__reduce__` removed | related | Caught by `test_a_combined_error_and_its_explanation_survive_pickling` | Covered |
| 7 | 88 | Uploaded files kept | related | Caught by `test_an_error_leaves_an_uploaded_file_behind` | Covered |
| 8 | 86 | Request always dropped | related | Caught by `test_an_error_leaves_an_uploaded_file_behind` | Covered |
| 9 | 92 | `raw` kept | related | Caught by `test_a_status_error_survives_being_copied[pickle]` | Covered |
| 10 | 93 | `_decode` kept | related | Caught by `test_an_error_leaves_an_uploaded_file_behind` | Covered |
| 11 | 97 | Copied explanation lost | related | Caught by `test_a_combined_error_and_its_explanation_survive_pickling` | Covered |
| 12 | 97 | `_explain` copied as it is | related | Caught by `test_a_combined_error_and_its_explanation_survive_pickling` | Covered |
| 13 | 97 | `explanation and` removed | related | Caught by `test_a_status_error_survives_being_copied[copy]` | Covered |
| 14 | 99 | `_PARENTS` ignored | related | Caught by `test_a_combined_error_and_its_explanation_survive_pickling` | Covered |
| 15 | 99 | `getattr(kind, ...)` instead of `vars(kind).get(...)` | full | Survived | Does not matter. It differs only for a subclass of a combined class. Nothing in the package or examples makes one. The current code handles that case, checked by script |
| 16 | 84 | `state` is the live `__dict__` | related | Caught by `test_an_error_leaves_an_uploaded_file_behind` | Covered |
| 17 | 141 | `retry_after` returns `None` | related | Caught by `test_a_retry_after_past_the_limit_ends_the_call` | Covered |
| 18 | 164 | `error` extends `base` shortcut removed | related | Caught by `test_an_entry_already_under_the_base_is_raised_as_written` | Covered |
| 19 | 166 | `base` extends `error` shortcut removed | related | Caught by `test_a_status_no_class_covers_is_the_base_itself` | Covered |
| 20 | 168 | Stored class not looked up first | full | Survived | Does not matter. `setdefault` still returns the first class built, so the result is the same. Only a wasted class is built |
| 21 | 179 | Built class not stored | related | Caught by `test_a_combined_error_and_its_explanation_survive_pickling` | Covered |
| 22 | 168 | Lookup by `error` alone | full | Survived | errors.status-01. Caught with its tests |
| 23 | 172 | Parents of the built class swapped | full | Survived | errors.status-01. Caught with its tests |
| 24 | 171 | Names swapped in the class name | related | Caught by `test_the_combined_class_is_built_once_and_says_what_it_is` | Covered |
| 25 | 174 | `__module__` from `error` | related | Caught by `test_the_combined_class_is_built_once_and_says_what_it_is` | Covered |
| 26 | 175 | `__doc__` from `base` | full | Survived | Does not matter. Only `help()` on a built class shows it, and no contract mentions it |
| 27 | 196 | `args` not passed to `__new__` | related | Caught by `test_a_combined_error_and_its_explanation_survive_pickling` | Covered |
| 28 | 197 | State not restored | related | Caught by `test_an_error_leaves_an_uploaded_file_behind` | Covered |
| 29 | 196 | `rebuild_error` calls `__init__` | related | Caught by `test_a_status_error_survives_being_copied[copy]` | Covered |

## Considered and kept
- A copied error whose body is XML has `body` as `None`. The class docstring says so. The codecs belong to the client and may not pickle. `detail` and the message are kept as text.
- `combine_errors` raises a bare `TypeError` where the two classes list shared parents in opposite orders, for example `Api(Mixin, HTTPStatusError)` and `Gone(HTTPStatusError, Mixin)`. Through a client this replaces the 404. It was reproduced by script, but it needs an unusual mistake in the SDK's own classes. Python's message names the clashing parents, and the first test of that status shows it. An `ERROR_BASE` whose `__init_subclass__` needs an argument fails in the same way.
- A subclass with `__slots__` loses those values when copied. Python's own exceptions do the same: only `__dict__` is carried. The base has a `__dict__`, so slots gain nothing here.
- A subclass whose `__new__` needs the response cannot be copied. The comment and docstrings promise support for an own `__init__`, not `__new__`. Keyword-only `__init__` arguments work, checked by script.
- `rebuild_error` skips `__init__`. A subclass may take other arguments (`Told` in the tests), and `args` holds the message alone.
- Combining a class that is already combined gives an error that does not pickle. The engine never does it: `base` is always the client's `ERROR_BASE`, and rules name ordinary classes. `combine_errors` is not exported from `endpoint.errors`.
- `COMBINED_ERRORS` never drops a class. It holds one per pair of declared classes, which is a small fixed number. Its `setdefault` keeps one class when two threads build at once.
- `__str__` calls `_explanation()` and not `detail`. A subclass may build `detail` from `str(self)`, which would then recurse. Mutation 4 shows the test for it.
- `_explain` is set by `engine/failures.py` after construction. This lets a subclass define its own `__init__`, as the comment says.
- Notes added with `add_note` survive copying and pickling, checked by script on both Pythons. The cause and traceback do not, as with any pickled Python exception.
- No entry in `elsewhere.md` is about this module.

## Unproven
None.
