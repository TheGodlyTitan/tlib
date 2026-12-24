# operations.declarator
Verdict: minor changes
Verified: 2026-12-23, 1 confirmed, 0 revised, 0 rejected

## operations.declarator-01: Nothing checks the type of an `async def` declaration
- Verdict:   confirmed -- `-> Any` in the first overload passes mypy and pyright today and fails them with the new line
- Final severity: low
- Where:     `Declarator.__call__`, first overload, lines 24-29
- Type:      test
- Severity:  low
- Problem:   The first overload exists so that `async def x(...) -> T` types as `T` when awaited. `tests/typing` declares every awaited operation with plain `def`. So the overload's result can become `Any` and the whole suite, mypy and pyright still pass. SDK authors who write `async def` would lose all result types without notice.
- Evidence:  Mutation 2 below: the first overload returns `Operation[OwnerT, P, Any]`. pytest, mypy and pyright all pass.
- Fix:       Add one declaration and one assertion to `tests/typing/accepted.py`:

        class AsyncBooks(AsyncNamespace[Book]):
            @operation.get("/{book_id}/title")
            async def title(self, book_id: int) -> str: ...

        # in awaited()
        assert_type(await library.books.title(1), str)

- Trade-off: None. Test file only. mypy and pyright pass on the unchanged source with these lines.
- Test:      With the lines added, mutation 2 fails: mypy `accepted.py:180: error: Expression is of type "Any", not "str"`, and pyright reports the same.

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 25 | awaited overload owner -> BaseComponent | `pytest -x` (full), mypy, pyright | survived | Does not matter: the only new match is `async def` on a blocking component, which raises `DefinitionError` when the class is defined. |
| 2 | 29 | awaited overload result -> Any | `pytest -x` (full), mypy, pyright | survived | operations.declarator-01 |
| 3 | 36 | plain overload result -> Any | `pytest -x` (full), mypy, pyright | caught (mypy, pyright) | - |
| 4 | 27 | awaited overload no longer unwraps coroutine | `pytest -x` (full), mypy, pyright | caught (pyright) | - |

## Considered and kept
- Two overloads rather than one: the first unwraps the coroutine that `async def` adds (mutation 4 is caught by pyright).
- Type checkers accept `async def` on a blocking component and type the call as returning a coroutine. Recorded in `known.md` (the runtime check is `Operation.__set_name__`).
- The protocol lives in its own module, apart from the decorator: one class per module.

## Unproven
None.
