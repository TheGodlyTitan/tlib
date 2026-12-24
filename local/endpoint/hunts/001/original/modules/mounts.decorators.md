# mounts.decorators
Verdict: minor changes
Verified: 2026-12-23, 2 confirmed, 1 revised, 0 rejected

## mounts.decorators-01: `@namespace` without parentheses silently makes a method
- Verdict:   revised -- real on 3.12 and 3.14; one shared check fixes it and mounts.decorators-E1
- Final severity: low
- Correction: Put the check where both packages already import from, next to `check_name` in binding/declaration.py, and export it from `endpoint.binding`:

        def check_called(decorator: str, argument: object) -> None:
            """Raise if a decorator was written without parentheses."""
            if callable(argument):
                raise DefinitionError(f"write @{decorator}() with parentheses")

  In `namespace` and `resource`, after `where = ...`: `check_called("namespace", where)` ("resource"). In `OperationDecorator.__call__`, before `decorate`: `check_called("operation", method)` and `check_called(f"operation.{str(method).lower()}", path)`. Bare `@namespace`, `@resource`, `@operation` and `@operation.get/post/put/patch/delete` then all raise at class definition; bare `@operation` is also silent today. Suite, ruff, mypy pass.
- Where:     `namespace` (line 27), `resource` (line 66)
- Type:      bug
- Severity:  low
- Problem:   `@namespace` or `@resource` written bare passes the function as `path`. The class attribute becomes the inner `decorate` function. Nothing raises at class definition, and `check_operations` and `uncalled_operations` skip the whole subtree, so a test suite that relies on them passes. The failure appears at use, as an unrelated `AttributeError`. Low: mypy rejects it.
- Evidence:  Python 3.14.
  ```python
  class Items(Namespace[dict]):
      PATH = "/items"
      @operation.get("/{id}")
      def get(self, id: int) -> dict: ...
  class Bare(Client):
      HOST = "https://api.test"
      @namespace
      def items(self) -> Items: ...
  api = Bare(transport=MockTransport())
  print(api.items); print(check_operations(api), uncalled_operations(api)); api.items.get
  ```
  ```
  <bound method namespace.<locals>.decorate of <Bare https://api.test open>>
  None []
  AttributeError 'function' object has no attribute 'get'
  ```
- Fix:       Refuse a function where the path goes, once for both decorators.
  ```python
  from endpoint.errors import DefinitionError

  def check_path(kind: str, path: object) -> None:
      """Raise if a mount was given its function where its path goes."""
      if callable(path):
          raise DefinitionError(f"write @{kind}() with parentheses")

  # in namespace and in resource, after `where = ...`
  check_path("namespace", where)      # "resource" in resource
  ```
- Trade-off: A callable given as a path or as the keyword `path` now raises at once. None works today: it would fail in `PathTemplate.parse`. A keyword static named `path` given with a positional path is untouched, because the check is on `where`. Checked with the full `tests` folder (1603 passed, 1 skipped), ruff and mypy.
- Test:      `with pytest.raises(DefinitionError, match="parentheses"):` around a class that uses bare `@namespace`, and the same for `@resource`.

## mounts.decorators-02: A positional `resource` path is not really tested
- Verdict:   confirmed -- `resource` with `where = statics.pop("path", None)` alone passes `tests`; a positional `/elsewhere` mount catches it
- Final severity: low
- Where:     `resource` (line 96)
- Type:      test
- Severity:  low
- Problem:   `resource` can ignore its positional argument and every test still passes. The only positional use, `@resource("/{path}", path="x")`, renders `/x` either way.
- Evidence:  Mutation 40 survived the full `tests` and `examples` folders (2036 passed, 1 skipped).
- Fix:       Test only. Add to `Browser` in `tests/test_binding.py` a mount `@resource("/elsewhere")` and assert the path it sends.
- Trade-off: None: a test only.
- Test:      The new assertion fails under mutation 40.

## Elsewhere
### mounts.decorators-E1: Bare `@operation.get` silently makes a function too
- Verdict:   confirmed -- reproduced on 3.12 and 3.14; no other finding covers it; fixed by the shared check
- Final severity: low
- Owner: mounts.decorators-01
- Module:    operations.decorators (the call is taken by `Declarator.__call__`, operations.declarator)
- Severity:  low
- Problem:   `@operation.get` without parentheses passes the function as `path`. The attribute becomes a plain function. `check_operations` passes and `uncalled_operations` does not list it. The call fails with an unrelated error. mypy does reject it.
- Evidence:
  ```python
  class N(Namespace[dict]):
      @operation.get
      def get(self) -> dict: ...
  # mounted as C.n
  print(check_operations(api), uncalled_operations(api)); api.n.get()
  ```
  ```
  None []
  AttributeError 'function' object has no attribute 'startswith'
  ```

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 39 | 58 | `namespace`: keyword `path` ignored (`where = None` when omitted) | test_core, test_declarations, test_binding, test_generics, test_inventory | caught | |
| 40 | 96 | `resource`: positional path ignored | same, then tests + examples | survived | mounts.decorators-02 |
| 41 | 61 | `namespace` passes `statics={}` | same | caught | |
| 42 | 99 | `resource` passes `statics={}` | same | caught | |
| 43 | 61 | `namespace` passes `kind="resource"` | same | caught | |
| 44 | 99 | `resource` passes `kind="namespace"` | same | caught (test classes fail at collection) | |

## Considered and kept
- `namespace` and `resource` have the same body and overloads. Each needs its own signature and docstring, and the body is three lines.
- The positional `path` leaves the keyword `path` free to fix a placeholder. It is a recorded decision.

## Unproven
None.
