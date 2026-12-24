# Module: operations.declarator

- Stage: verified
- File: endpoint/src/endpoint/operations/declarator.py

## operations.declarator-01: Nothing checks the type of an `async def` declaration

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/operations/declarator.py:24-29`. `Declarator.__call__`, first overload, lines 24-29
- Files: `endpoint/tests/typing/accepted.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The first overload exists so that `async def x(...) -> T` types as `T` when awaited. `tests/typing` declares every awaited operation with plain `def`. So the overload's result can become `Any` and the whole suite, mypy and pyright still pass. SDK authors who write `async def` would lose all result types without notice.

### Evidence

Mutation 2 below: the first overload returns `Operation[OwnerT, P, Any]`. pytest, mypy and pyright all pass.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 2 | 29 | awaited overload result -> Any | `pytest -x` (full), mypy, pyright | survived | operations.declarator-01 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/operations/declarator.py:23-30`:

```python

    @overload
    def __call__[OwnerT: AsyncComponent, **P, T](
        self,
        fn: Callable[Concatenate[OwnerT, P], Coroutine[Any, Any, T]],
        /,
    ) -> Operation[OwnerT, P, T]: ...

```

### Context

- **Callers:** `Declarator` is used at `endpoint/src/endpoint/operations/decorators.py:46`, `endpoint/src/endpoint/operations/decorators.py:137`, `endpoint/src/endpoint/operations/decorators.py:143`, `endpoint/src/endpoint/operations/decorators.py:149`, `endpoint/src/endpoint/operations/decorators.py:155`, `endpoint/src/endpoint/operations/decorators.py:161`. Found by searching for the name.

### Fix

Add one declaration and one assertion to `tests/typing/accepted.py`:

      class AsyncBooks(AsyncNamespace[Book]):
          @operation.get("/{book_id}/title")
          async def title(self, book_id: int) -> str: ...

      # in awaited()
      assert_type(await library.books.title(1), str)

**Trade-offs and behavior changes:**

None. Test file only. mypy and pyright pass on the unchanged source with these lines.

### Test

With the lines added, mutation 2 fails: mypy `accepted.py:180: error: Expression is of type "Any", not "str"`, and pyright reports the same.

### Verified

confirmed -- `-> Any` in the first overload passes mypy and pyright today and fails them with the new line

## Considered

- Two overloads rather than one: the first unwraps the coroutine that `async def` adds (mutation 4 is caught by pyright).
- Type checkers accept `async def` on a blocking component and type the call as returning a coroutine. Recorded in `known.md` (the runtime check is `Operation.__set_name__`).
- The protocol lives in its own module, apart from the decorator: one class per module.

Every mutation tried is in `../original/modules/operations.declarator.md`.

## Minor

- none

## Unproven

- none
