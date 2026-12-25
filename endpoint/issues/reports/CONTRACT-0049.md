---
id: CONTRACT-0049
title: "`.items()` is rejected for a page annotated `| None`"
type: contract
severity: low
status: fixed
where: "src/endpoint/operations/paged_call.py:49-66"
symbol: "PagedCall.items"
files:
  - "src/endpoint/operations/paged_call.py"
  - "src/endpoint/operations/async_paged_call.py"
  - "tests/typing/accepted.py"
depends:
  - "CONTRACT-0004"
after: []
known_as:
  - "HUNT-001/operations.paged_call-02"
question: "Accept that `.items()` on a listing declared `-> None` is no longer a type error? Recommended: Yes."
answer: "recommended"
note: ""
commits:
  - "34bd00c5149f65655d9428cbb203f2ff34c35805"
duplicate_of: ""
---

## Problem

`page_items` supports an absent page ("An absent page or list holds none"), for example an empty 204 answer. An SDK that says so in the annotation, `-> list[Item] | None`, `Page | None` or `Result[... | None]`, gets a type error on `.items()`.

## Evidence

mypy and pyright on the snapshot:

      def opt_list(self) -> list[Item] | None: ...
      c.n.opt_list.items()
      # error: Invalid self argument "PagedCall[[], list[Item] | None]" to attribute function "items"

  The same error for `Page | None`, `Result[list[Item] | None]` and `Result[Page | None]`, and for the awaited class.

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/operations/paged_call.py:48-67`:

```python

    @overload
    def items[ItemT](
        self: PagedCall[P, list[ItemT]], *args: P.args, **kwargs: P.kwargs,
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

`endpoint/src/endpoint/operations/async_paged_call.py:40-59`:

```python

    @overload
    def items[ItemT](
        self: AsyncPagedCall[P, list[ItemT]], *args: P.args, **kwargs: P.kwargs,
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

Legacy HUNT-001/operations.paged_call-02 · local/endpoint/hunts/001/findings.md:325 · local/endpoint/hunts/001/modules/operations.paged_call.md:142

`endpoint/src/endpoint/operations/paged_call.py:49-66`, `endpoint/src/endpoint/operations/async_paged_call.py:41-58`. `PagedCall.items`, lines 49-66, and `AsyncPagedCall.items`, lines 41-58

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/operations.paged_call.md:52, trace.md:244. Raised low, verdict confirmed, first check passed, changes src+test, side effect -. Converted scope is historical. Legacy commits 34bd00c.

## Fix

Add `| None` inside each of the four `self:` annotations in both modules, for example:

      self: PagedCall[P, list[ItemT] | None], *args: P.args, **kwargs: P.kwargs,
      self: PagedCall[P, Result[list[ItemT] | None]],

  Wrap the `ItemPage` line in `async_paged_call.py`, which passes 88 columns. For `Result[Page | None]` on 3.13+, this also needs operations.paged_call-01.

**Trade-offs and behavior changes:**

`.items()` on a `-> None` listing is now accepted by the checkers (today an error). Such a walk yields nothing. `Any` pages are typed as before. `Sequence[Item]`, `tuple` and `dict` pages are still rejected. No runtime change. With only this change, the suite (2036 passed), mypy, pyright at 3.12 and ruff pass.

## Test

A `-> Shelf | None` listing in `tests/typing/accepted.py` with `assert_type(..items(), Iterator[Book])`; mypy fails on it today.

## Verified

confirmed -- mypy and pyright reject the four `| None` shapes; with the fix (and paged_call-01's) both accept them; suite, ruff pass
