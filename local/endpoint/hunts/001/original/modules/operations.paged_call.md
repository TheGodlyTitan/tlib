# operations.paged_call
Verdict: minor changes
Verified: 2026-12-23, 3 confirmed, 1 revised, 0 rejected

## operations.paged_call-01: Pyright on Python 3.13 and later rejects `.items()` on a `Result[Page]` listing
- Verdict:   revised -- reproduced with pyright at 3.14, but no new module or protocol is needed
- Final severity: medium
- Correction: Declare `Result`'s variance in messages/result.py; `PagedCall` and `AsyncPagedCall` stay as they are and there is no `held.py`:

        from typing import TYPE_CHECKING, Generic, TypeVar
        T = TypeVar("T", covariant=True)  # typing: ignore[module-typevar] PEP 695
        @dataclass(frozen=True, slots=True)
        class Result(Generic[T]):

  Checked: `.items()` on `Result[Page]` and `Result[list]` types at pyright 3.12 and 3.14 and mypy; a page with only `.value` is still rejected; assigning `r.value` is still an error; `replace`, `copy`, `pickle`, `Result[int]` work on 3.12; suite (1603 passed), ruff, mypy and `public_interface.txt` unchanged (the variable must be named `T`). The reviewer's trade-off (a page with `.value` and `.response` typed as a `Result`) does not arise. Cost: one old-style `TypeVar`, which the python-coding rule allows only with the suppression comment. The typing-test line and the 3.14 pyright run in the finding still apply; removing the `Result[ItemPage]` overload fails that line.
- Decision: Accept one module-level covariant `TypeVar` against the PEP 695 rule, and add a CI step `pyright --pythonversion 3.14`?
- Where:     `PagedCall.items`, lines 53-66, and `AsyncPagedCall.items`, lines 45-58
- Type:      contract
- Severity:  medium
- Problem:   An SDK user on 3.13 or 3.14 with pyright or Pylance gets an error on a documented call: `.items()` where the listing returns `Result[SearchPage]`. That is the shape for an API with a `Link` header and an envelope page, such as GitHub search. The guide says a page's items are read "inside a `Result` or not". mypy accepts it, and so does pyright at `pythonVersion` 3.12, which is what `pyrightconfig.json` sets, so CI cannot see it.
- Evidence:  From 3.13 a frozen dataclass has a `__replace__` method, and pyright 1.1.414 then treats `Result`'s type parameter as invariant. The overload `self: PagedCall[P, Result[ItemPage[ItemT]]]` then cannot match `Result[Page]`. `Result[list[X]]` still works because it matches exactly.

        @dataclass
        class Page:
            items: list[Item]

        class N(Namespace[Item]):
            @operation.get("/", next_page=nxt)
            def res_page(self) -> Result[Page]: ...

        reveal_type(c.n.res_page.items())

        --pythonversion 3.12:  Type is "Iterator[Item]"
        --pythonversion 3.13:  error: Cannot access attribute "items" for class "PagedCall[(), Result[Page]]"

    The cause on its own (`Box` is a frozen dataclass with `value: T`, `f(b: Box[int]) -> Box[object]: return b`): 0 errors at 3.12; at 3.13 `Type parameter "T@Box" is invariant`.
- Fix:       Match `Result` by what can be read from it. A read-only property is covariant. New module `operations/held.py`:

        class Held[ValueT](Protocol):
            """Types a `Result` by what can be read from it."""

            @property
            def value(self) -> ValueT: ...

            @property
            def response(self) -> Response: ...

    In `paged_call.py` and `async_paged_call.py`, import `Held` under `TYPE_CHECKING` in place of `Result`, and write `Held[list[ItemT]]` and `Held[ItemPage[ItemT]]` in the four `Result` overloads.
- Trade-off: No runtime change. A page class of its own with both `.value` and `.response` would be typed as a `Result`; `page_items` would then raise `DefinitionError`. `response` is in the protocol so that a page with only `.value` (the Microsoft Graph shape) is still rejected (checked). With the fix, the suite (2037 passed), mypy, pyright at 3.12 and ruff pass.
- Test:      A `Result[Shelf]` listing in `tests/typing/accepted.py` with `assert_type(..items(), Iterator[Book])`, and a second CI run `pyright --pythonversion 3.14`. The line alone does not fail at 3.12. Checked: with the line, the unchanged source gives 2 pyright errors at 3.14 and 0 at 3.12; with the fix, 0 at both.

## operations.paged_call-02: `.items()` is rejected for a page annotated `| None`
- Verdict:   confirmed -- mypy and pyright reject the four `| None` shapes; with the fix (and paged_call-01's) both accept them; suite, ruff pass
- Final severity: low
- Decision: Accept that `.items()` on a `-> None` listing is no longer a type error?
- Where:     `PagedCall.items`, lines 49-66, and `AsyncPagedCall.items`, lines 41-58
- Type:      contract
- Severity:  low
- Problem:   `page_items` supports an absent page ("An absent page or list holds none"), for example an empty 204 answer. An SDK that says so in the annotation, `-> list[Item] | None`, `Page | None` or `Result[... | None]`, gets a type error on `.items()`.
- Evidence:  mypy and pyright on the snapshot:

        def opt_list(self) -> list[Item] | None: ...
        c.n.opt_list.items()
        # error: Invalid self argument "PagedCall[[], list[Item] | None]" to attribute function "items"

    The same error for `Page | None`, `Result[list[Item] | None]` and `Result[Page | None]`, and for the awaited class.
- Fix:       Add `| None` inside each of the four `self:` annotations in both modules, for example:

        self: PagedCall[P, list[ItemT] | None], *args: P.args, **kwargs: P.kwargs,
        self: PagedCall[P, Result[list[ItemT] | None]],

    Wrap the `ItemPage` line in `async_paged_call.py`, which passes 88 columns. For `Result[Page | None]` on 3.13+, this also needs operations.paged_call-01.
- Trade-off: `.items()` on a `-> None` listing is now accepted by the checkers (today an error). Such a walk yields nothing. `Any` pages are typed as before. `Sequence[Item]`, `tuple` and `dict` pages are still rejected. No runtime change. With only this change, the suite (2036 passed), mypy, pyright at 3.12 and ruff pass.
- Test:      A `-> Shelf | None` listing in `tests/typing/accepted.py` with `assert_type(..items(), Iterator[Book])`; mypy fails on it today.

## operations.paged_call-03: `pages` does not say a failing `next_page` raises `PaginationError`
- Verdict:   confirmed -- `read_next` raises `PaginationError` for both causes and the docstring names neither; covers errors.pagination-E1
- Final severity: low
- Where:     `PagedCall.pages` docstring, lines 26-33
- Type:      contract
- Severity:  low
- Problem:   Entry errors.pagination-E1, confirmed. The docstring names two causes. `page_calls` also raises it when `next_page` raises, returns the wrong type or returns text that is not a URL. `AsyncPagedCall.pages` and `items` point here.
- Evidence:  `operations/base.py` `read_next`; `tests/test_pages.py::test_a_next_page_that_cannot_be_read_names_the_operation` passes for `KeyError`, a bad URL and `5`. `docs/guides/pagination.md` ("Stopping") lists them.
- Fix:       Replace the `PaginationError` entry:

        `PaginationError`
            If `next_page` fails or returns something else, a page names
            one already visited, or the operation's `page_limit` is
            reached.

- Trade-off: None. A docstring only.
- Test:      None needed: the behaviour is tested.

## operations.paged_call-04: The `.items()` overload for a plain list is not checked
- Verdict:   confirmed -- removing the plain-list overload passes mypy and pyright today and fails them with the new line
- Final severity: low
- Where:     `PagedCall.items`, lines 49-52, and `AsyncPagedCall.items`, lines 41-44
- Type:      test
- Severity:  low
- Problem:   `-> list[X]` is the simplest listing. `tests/typing` calls `.items()` only on `ListObject`, `Result[list]` and page models, so either class can lose this overload and mypy and pyright still pass.
- Evidence:  Mutation 1 in this table and in operations.async_paged_call's.
- Fix:       In `tests/typing/accepted.py`, for `Books` (above its `list` method, which hides the builtin) and `AsyncBooks`:

        @operation.get("/", next_page=lambda page, sent: None)
        def loose(self) -> list[Book]: ...

        assert_type(library.books.loose.items(), Iterator[Book])   # AsyncIterator when awaited

- Trade-off: None. Test file only; mypy and pyright pass with it.
- Test:      With the lines, removing either overload fails mypy and pyright.

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 51 | items overload list removed | `pytest -x` (full), mypy, pyright | survived | operations.paged_call-04 |
| 2 | 55 | items overload Result[list] removed | `pytest -x` (full), mypy, pyright | caught (pyright) | - |
| 3 | 60 | items overload ItemPage removed | `pytest -x` (full), mypy, pyright | caught (mypy, pyright) | - |
| 4 | 62 | items overload Result[ItemPage] removed | `pytest -x` (full), mypy, pyright | survived | operations.paged_call-01: its test line covers it. |
| 5 | 23 | pages typed Any | `pytest -x` (full), mypy, pyright | caught (pytest, mypy, pyright) | - |
| 6 | 36 | using typed Any | `pytest -x` (full), mypy, pyright | caught (pytest, mypy, pyright) | - |
| 7 | 21 | call typed Any | `pytest -x` (full), mypy, pyright | caught (mypy, pyright) | - |

## Considered and kept
- `items` is typed by overloads on `self`, so the item type comes from the page and a page without items is rejected.
- `using` returns a plain `Callable`: the format has no `next_page`, so it has no walks.
- The protocol has no `__name__` or `__doc__`: an SDK's caller calls it, and hovering reads the protocol.

## Unproven
None.
