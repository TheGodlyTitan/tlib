# Module: binding.generics

- Stage: verified
- File: endpoint/src/endpoint/binding/generics.py

## binding.generics-01: `type_argument` lets a raw `AttributeError` escape for a dotted name

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/binding/generics.py:82-89`. `type_argument`, lines 82-89
- Files: `endpoint/src/endpoint/binding/generics.py`, `endpoint/tests/test_references.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`class Dotted(Link["models.Nowhere"])` names a type that is not there. The docstring promises `DefinitionError`. Only `NameError` is caught, so a missing attribute raises `AttributeError`. `binding/hints.py` already lists what evaluating an annotation raises, as `UNRESOLVED`. The fix proposed in adapters.generics-01 also catches only `NameError`, so it should use `UNRESOLVED` too.

### Evidence

Same on 3.12 and 3.14:

      @dataclass
      class Link[T]: url: str
      class Dotted(Link["sys.Nowhere"]): pass
      type_argument(Dotted("/"), Link)
      # AttributeError: module 'sys' has no attribute 'Nowhere'

**Shared by every finding in this report:**

The unchanged copy passed first. Line numbers are those of `src/endpoint/binding/generics.py`.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/binding/generics.py:81-90`:

```python
    if isinstance(found, ForwardRef):
        scope = vars(sys.modules[kind.__module__])
        try:
            hints = get_type_hints(NamedAnnotation(found), globalns=scope)
        except NameError as exc:
            raise DefinitionError(
                f"{kind.__name__} names a type that cannot be resolved at "
                f"runtime: {exc}",
            ) from exc
        found = hints["annotation"]
```

### Context

- **Callers:** `type_argument` is not used elsewhere in the package by name. Found by searching for the name.
- **Related findings:** adapters.generics-01.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_references.py`.

### Fix

**Decided when all findings were combined. This wins over the rest:**

- adapters.generics-01, -02, -05, then -03 with its corrected `binding/generics.py`. adapters.generics-01 must catch the four errors listed under binding.generics-01.

**The verifier's correction. It wins over the first proposal below:**

In adapters.generics-01's `written_arguments`, catch `(NameError, TypeError, AttributeError, SyntaxError)`, not `NameError`. Write the tuple there: `UNRESOLVED` lives in `binding`, which `adapters` may not import. Keep this fix too, for an instance made as `StructLink["sys.Nowhere"]()`, and add that case to the test.

**First proposal:**

Use `UNRESOLVED`:

      from .hints import (
          NamedAnnotation,
          UNRESOLVED,
      )
      ...
              except UNRESOLVED as exc:

**Trade-offs and behavior changes:**

The only change in output is the exception class for names that already failed. Each fix was applied alone to a full copy. It passed the whole `tests` folder on 3.14 (1603 passed, 1 skipped) and 3.12 (1601 passed, 3 skipped), `ruff check src` and mypy. No fix depends on another.

### Test

In `tests/test_references.py`, a `Dotted(StructLink["sys.Nowhere"])` case beside `test_a_name_that_leads_nowhere_is_refused`. With the fix the script above gives `DefinitionError`.

### Verified

revised -- reproduced on 3.12 and 3.14; the fix alone passes, but with adapters.generics-01 applied the base-class case still raises AttributeError, from `written_arguments`

## binding.generics-02: Nothing tests that a class with two type parameters is refused

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/binding/generics.py:69`. `type_argument`, line 69
- Files: `endpoint/tests/test_references.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

With `!= 1` weakened to `< 1`, a two-parameter class reaches `[parameter] = own_parameters(generic)` and raises a bare `ValueError`. The whole suite still passes.

### Evidence

Mutation 9 survived the full `tests` folder. The test below passes on the unchanged source and fails under the mutation.

**Shared by every finding in this report:**

The unchanged copy passed first. Line numbers are those of `src/endpoint/binding/generics.py`.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 9 | 69 | `!= 1` to `< 1` | related, then `tests` | survived | binding.generics-02 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/binding/generics.py:68-70`:

```python
    kind = type(value)
    if not isinstance(value, generic) or len(own_parameters(generic)) != 1:
        raise DefinitionError(
```

### Context

- **Callers:** `type_argument` is not used elsewhere in the package by name. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_references.py`.

### Fix

Add the test.

**Trade-offs and behavior changes:**

None: test only. Checked that it passes on 3.12 and 3.14.

### Test

In `tests/test_references.py`:

      @dataclass
      class Pair[A, B]:
          a: int = 0


      def test_a_class_with_two_parameters_is_refused():
          with pytest.raises(DefinitionError, match="one type parameter"):
              type_argument(Pair[int, str](), Pair)

### Verified

confirmed -- mutant `< 1` passes the full `tests` folder and fails the test; the test passes on 3.12 and 3.14, also with every adapters.generics fix applied

## Considered

- The `ForwardRef` branch looks up the name in the module of the value's class. For a base written in another module this is the wrong module. That is the cause adapters.generics-01 fixes at its source, so it is not repeated here.
- `named_arguments` reads `__pydantic_generic_metadata__`, which is private to Pydantic. Pydantic offers no public way, and `test_a_pydantic_model_keeps_it` would show a change.
- A generic Pydantic subclass that passes its parameter on loses it: known as adapters.generics-02.
- `type_argument` reads class defaults only through `type_arguments`: known as adapters.generics-03.

Every mutation tried is in `../original/modules/binding.generics.md`.

## Minor

- none

## Unproven

Checked later. `../original/unproven.md` has the results, and `findings.md` what is left.

* `open_parameters` does not open a `type` alias that takes no arguments. `class R[T](Namespace[T]): type Rows = list[T]` with `-> Rows` returns untyped data on 3.12 and 3.14 instead of building `T` or refusing. A `type` statement that uses the outer class's parameter may be refused by type checkers. Running mypy and pyright on it would settle whether anyone can write it.
* `open_parameters` does not look inside `Unpack[Ts]` or `Callable[[T], int]`. No response model of that shape was found.
