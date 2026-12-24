# Module: mounts.decorators

- Stage: verified
- File: endpoint/src/endpoint/mounts/decorators.py

## mounts.decorators-01: `@namespace` without parentheses silently makes a method

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/mounts/decorators.py:27`, `endpoint/src/endpoint/mounts/decorators.py:66`. `namespace` (line 27), `resource` (line 66)
- Files: `endpoint/src/endpoint/mounts/decorators.py`, `endpoint/src/endpoint/binding/declaration.py`, `endpoint/tests/test_binding.py`, `endpoint/src/endpoint/operations/declarator.py`, `endpoint/src/endpoint/binding/__init__.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`@namespace` or `@resource` written bare passes the function as `path`. The class attribute becomes the inner `decorate` function. Nothing raises at class definition, and `check_operations` and `uncalled_operations` skip the whole subtree, so a test suite that relies on them passes. The failure appears at use, as an unrelated `AttributeError`. Low: mypy rejects it.

### Evidence

Python 3.14.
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

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/mounts/decorators.py:26-28`:

```python
    *,
    path: str | None = None,
    **statics: object,
```

`endpoint/src/endpoint/mounts/decorators.py:65-67`:

```python
@overload
def resource[CompT: BaseComponent](
    path: str | None,
```

### Context

- **Callers:** `namespace` is not used elsewhere in the package by name; `resource` is not used elsewhere in the package by name. Found by searching for the name.
- **Same fault elsewhere:** also reported as mounts.decorators-E1, below.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_generics.py`, `endpoint/tests/test_declarations.py`, `endpoint/tests/test_binding.py`, `endpoint/tests/test_core.py`.

**mounts.decorators-E1, seen from `mounts.decorators`: Bare `@operation.get` silently makes a function too**

`@operation.get` without parentheses passes the function as `path`. The attribute becomes a plain function. `check_operations` passes and `uncalled_operations` does not list it. The call fails with an unrelated error. mypy does reject it.

Verdict: confirmed -- reproduced on 3.12 and 3.14; no other finding covers it; fixed by the shared check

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

### Fix

**Decided when all findings were combined. This wins over the rest:**

- After proposal 022, mounts.decorators-01 covers `@mount` in place of `@namespace` and `@resource`, and mounts.mount-01 parses the path into the field that 022 adds.
- mounts.decorators-01 and -E1. Chosen: One `check_called` in `binding/declaration.py`. Why: Covers mounts and operations, and bare `@operation` too.

**The verifier's correction. It wins over the first proposal below:**

Put the check where both packages already import from, next to `check_name` in binding/declaration.py, and export it from `endpoint.binding`:

      def check_called(decorator: str, argument: object) -> None:
          """Raise if a decorator was written without parentheses."""
          if callable(argument):
              raise DefinitionError(f"write @{decorator}() with parentheses")

In `namespace` and `resource`, after `where = ...`: `check_called("namespace", where)` ("resource"). In `OperationDecorator.__call__`, before `decorate`: `check_called("operation", method)` and `check_called(f"operation.{str(method).lower()}", path)`. Bare `@namespace`, `@resource`, `@operation` and `@operation.get/post/put/patch/delete` then all raise at class definition; bare `@operation` is also silent today. Suite, ruff, mypy pass.

**First proposal:**

Refuse a function where the path goes, once for both decorators.
```python
from endpoint.errors import DefinitionError

def check_path(kind: str, path: object) -> None:
    """Raise if a mount was given its function where its path goes."""
    if callable(path):
        raise DefinitionError(f"write @{kind}() with parentheses")

# in namespace and in resource, after `where = ...`
check_path("namespace", where)      # "resource" in resource
```

**Trade-offs and behavior changes:**

A callable given as a path or as the keyword `path` now raises at once. None works today: it would fail in `PathTemplate.parse`. A keyword static named `path` given with a positional path is untouched, because the check is on `where`. Checked with the full `tests` folder (1603 passed, 1 skipped), ruff and mypy.

### Test

`with pytest.raises(DefinitionError, match="parentheses"):` around a class that uses bare `@namespace`, and the same for `@resource`.

The hunt named no test file. `endpoint/tests/test_binding.py` is where tests of this code are now.

### Verified

revised -- real on 3.12 and 3.14; one shared check fixes it and mounts.decorators-E1 (this fault)

## mounts.decorators-02: A positional `resource` path is not really tested

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/mounts/decorators.py:96`. `resource` (line 96)
- Files: `endpoint/tests/test_binding.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`resource` can ignore its positional argument and every test still passes. The only positional use, `@resource("/{path}", path="x")`, renders `/x` either way.

### Evidence

Mutation 40 survived the full `tests` and `examples` folders (2036 passed, 1 skipped).

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 40 | 96 | `resource`: positional path ignored | same, then tests + examples | survived | mounts.decorators-02 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/mounts/decorators.py:95-97`:

```python
    """
    where = statics.pop("path", None) if path is ... else path

```

### Context

- **Callers:** `resource` is not used elsewhere in the package by name. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_binding.py`, `endpoint/tests/test_declarations.py`, `endpoint/tests/test_inventory.py`, `endpoint/tests/test_generics.py`.

### Fix

Test only. Add to `Browser` in `tests/test_binding.py` a mount `@resource("/elsewhere")` and assert the path it sends.

**Trade-offs and behavior changes:**

None: a test only.

### Test

The new assertion fails under mutation 40.

### Verified

confirmed -- `resource` with `where = statics.pop("path", None)` alone passes `tests`; a positional `/elsewhere` mount catches it

## Considered

- `namespace` and `resource` have the same body and overloads. Each needs its own signature and docstring, and the body is three lines.
- The positional `path` leaves the keyword `path` free to fix a placeholder. It is a recorded decision.

Every mutation tried is in `../original/modules/mounts.decorators.md`.

## Minor

- none

## Unproven

- none
