---
id: CONTRACT-0004
title: "Pyright on Python 3.13 and later rejects `.items()` on a `Result[Page]` listing"
type: contract
severity: medium
status: fixed
where: "src/endpoint/operations/paged_call.py:53-66"
symbol: "PagedCall.items"
files:
  - "src/endpoint/operations/paged_call.py"
  - "src/endpoint/operations/async_paged_call.py"
  - "src/endpoint/messages/result.py"
  - "tests/public_interface.txt"
  - "tests/typing/accepted.py"
depends: []
after: []
known_as:
  - "HUNT-001/operations.paged_call-01"
question: "Allow one covariant `TypeVar` for `Result`, and check types for Python 3.14 in CI? Recommended: Yes. CI checks only 3.12, so it cannot see this error."
answer: "recommended"
note: ""
commits:
  - "198455ca9b7ecc421cf2eaccc82f022e4c2d7697"
duplicate_of: ""
---

## Problem

An SDK user on 3.13 or 3.14 with pyright or Pylance gets an error on a documented call: `.items()` where the listing returns `Result[SearchPage]`. That is the shape for an API with a `Link` header and an envelope page, such as GitHub search. The guide says a page's items are read "inside a `Result` or not". mypy accepts it, and so does pyright at `pythonVersion` 3.12, which is what `pyrightconfig.json` sets, so CI cannot see it.

## Evidence

From 3.13 a frozen dataclass has a `__replace__` method, and pyright 1.1.414 then treats `Result`'s type parameter as invariant. The overload `self: PagedCall[P, Result[ItemPage[ItemT]]]` then cannot match `Result[Page]`. `Result[list[X]]` still works because it matches exactly.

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

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 4 | 62 | items overload Result[ItemPage] removed | `pytest -x` (full), mypy, pyright | survived | operations.paged_call-01: its test line covers it. |

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/operations/paged_call.py:52-67`:

```python
    ) -> Iterator[ItemT]: ...
    @overload
    def items[ItemT](
        self: PagedCall[P, Result[list[ItemT]]],
        *args: P.args, **kwargs: P.kwargs,
    ) -> Iterator[ItemT]: ...
    @overload
    def items[ItemT](
        self: PagedCall[P, ItemPage[ItemT]], *args: P.args, **kwargs: P.kwargs,
    ) -> Iterator[ItemT]: ...
    @overload
    def items[ItemT](
        self: PagedCall[P, Result[ItemPage[ItemT]]],
        *args: P.args, **kwargs: P.kwargs,
    ) -> Iterator[ItemT]: ...
    def items(self, *args: Any, **kwargs: Any) -> Iterator[Any]:
```

`endpoint/src/endpoint/operations/async_paged_call.py:44-59`:

```python
    ) -> AsyncIterator[ItemT]: ...
    @overload
    def items[ItemT](
        self: AsyncPagedCall[P, Result[list[ItemT]]],
        *args: P.args, **kwargs: P.kwargs,
    ) -> AsyncIterator[ItemT]: ...
    @overload
    def items[ItemT](
        self: AsyncPagedCall[P, ItemPage[ItemT]], *args: P.args, **kwargs: P.kwargs,
    ) -> AsyncIterator[ItemT]: ...
    @overload
    def items[ItemT](
        self: AsyncPagedCall[P, Result[ItemPage[ItemT]]],
        *args: P.args, **kwargs: P.kwargs,
    ) -> AsyncIterator[ItemT]: ...
    def items(self, *args: Any, **kwargs: Any) -> AsyncIterator[Any]:
```

## Context

- **Callers:** `PagedCall` is used at `endpoint/src/endpoint/operations/blocking.py:43`, `endpoint/src/endpoint/operations/blocking.py:67`, `endpoint/src/endpoint/operations/declared.py:58`, `endpoint/src/endpoint/operations/declared.py:63`, `endpoint/src/endpoint/operations/paged_call.py:51`, `endpoint/src/endpoint/operations/paged_call.py:55`, `endpoint/src/endpoint/operations/paged_call.py:60`, `endpoint/src/endpoint/operations/paged_call.py:64`; `AsyncPagedCall` is used at `endpoint/src/endpoint/operations/async_paged_call.py:43`, `endpoint/src/endpoint/operations/async_paged_call.py:47`, `endpoint/src/endpoint/operations/async_paged_call.py:52`, `endpoint/src/endpoint/operations/async_paged_call.py:56`, `endpoint/src/endpoint/operations/awaited.py:43`, `endpoint/src/endpoint/operations/awaited.py:67`, `endpoint/src/endpoint/operations/declared.py:54`, `endpoint/src/endpoint/operations/declared.py:63`. Found by searching for the name.

Legacy HUNT-001/operations.paged_call-01 · local/endpoint/hunts/001/findings.md:105 · local/endpoint/hunts/001/modules/operations.paged_call.md:6

`endpoint/src/endpoint/operations/paged_call.py:53-66`, `endpoint/src/endpoint/operations/async_paged_call.py:45-58`. `PagedCall.items`, lines 53-66, and `AsyncPagedCall.items`, lines 45-58

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/operations.paged_call.md:5, trace.md:243. Raised medium, verdict revised, first check passed, changes src+test, side effect -. Converted scope is historical. Legacy commits 198455c.

Original files `endpoint/src/endpoint/operations/paged_call.py`, `endpoint/src/endpoint/operations/async_paged_call.py`, `endpoint/src/endpoint/messages/result.py`, `endpoint/tests/public_interface.txt`, `endpoint/tests/typing/accepted.py`, `.github/workflows/ci.yml`

## Fix

**Decided when all findings were combined. This wins over the rest:**

- operations.paged_call-01: make `Result` covariant in `messages/result.py`. The new `held.py` module is not needed.
- operations.paged_call-01 before -02. operations.pages-01 and -E1 edit the same docstring and guide.
- operations.paged_call-01: new module, or `Result` covariant. Chosen: `Result` covariant. Why: No new module, and two overloads stay as they are.

**The verifier's correction. It wins over the first proposal below:**

Declare `Result`'s variance in messages/result.py; `PagedCall` and `AsyncPagedCall` stay as they are and there is no `held.py`:

      from typing import TYPE_CHECKING, Generic, TypeVar
      T = TypeVar("T", covariant=True)  # typing: ignore[module-typevar] PEP 695
      @dataclass(frozen=True, slots=True)
      class Result(Generic[T]):

Checked: `.items()` on `Result[Page]` and `Result[list]` types at pyright 3.12 and 3.14 and mypy; a page with only `.value` is still rejected; assigning `r.value` is still an error; `replace`, `copy`, `pickle`, `Result[int]` work on 3.12; suite (1603 passed), ruff, mypy and `public_interface.txt` unchanged (the variable must be named `T`). The reviewer's trade-off (a page with `.value` and `.response` typed as a `Result`) does not arise. Cost: one old-style `TypeVar`, which the python-coding rule allows only with the suppression comment. The typing-test line and the 3.14 pyright run in the finding still apply; removing the `Result[ItemPage]` overload fails that line.

**First proposal:**

Match `Result` by what can be read from it. A read-only property is covariant. New module `operations/held.py`:

      class Held[ValueT](Protocol):
          """Types a `Result` by what can be read from it."""

          @property
          def value(self) -> ValueT: ...

          @property
          def response(self) -> Response: ...

  In `paged_call.py` and `async_paged_call.py`, import `Held` under `TYPE_CHECKING` in place of `Result`, and write `Held[list[ItemT]]` and `Held[ItemPage[ItemT]]` in the four `Result` overloads.

**Trade-offs and behavior changes:**

No runtime change. A page class of its own with both `.value` and `.response` would be typed as a `Result`; `page_items` would then raise `DefinitionError`. `response` is in the protocol so that a page with only `.value` (the Microsoft Graph shape) is still rejected (checked). With the fix, the suite (2037 passed), mypy, pyright at 3.12 and ruff pass.

## Test

A `Result[Shelf]` listing in `tests/typing/accepted.py` with `assert_type(..items(), Iterator[Book])`, and a second CI run `pyright --pythonversion 3.14`. The line alone does not fail at 3.12. Checked: with the line, the unchanged source gives 2 pyright errors at 3.14 and 0 at 3.12; with the fix, 0 at both.

## Verified

revised -- reproduced with pyright at 3.14, but no new module or protocol is needed
