# Module: binding.hints

- Stage: verified
- File: endpoint/src/endpoint/binding/hints.py

## binding.hints-01: On 3.14, a name not yet assigned in an enclosing function raises a bare `ValueError`

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/binding/hints.py:144-147`. `enclosed_names`, lines 144-147
- Files: `endpoint/src/endpoint/binding/hints.py`, `endpoint/tests/test_late_annotations.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

When one annotation fails, `type_hints` reads the closure of `__annotate__`. A cell for a name that is not assigned is empty, and `cell_contents` raises `ValueError: Cell is empty`. It happens when a component is declared inside a function and names a class defined later there, or imported under `TYPE_CHECKING` inside it. This also breaks the promise that an unresolvable return annotation is left out.

### Evidence

3.14 only (3.12 keeps no such closure):

      def factory():
          if TYPE_CHECKING:
              from nowhere import Model
          def go(self, key: int) -> Model: ...
          plan_binding(go, PathTemplate.parse("/"))   # ValueError: Cell is empty
      factory()

**Shared by every finding in this report:**

The unchanged copy passed first. Line numbers are those of `src/endpoint/binding/hints.py`. Each fix was applied alone to a full copy. It passed the whole `tests` folder on 3.14 (1603 passed, 1 skipped) and 3.12 (1601 passed, 3 skipped), `ruff check src` and mypy. No fix depends on another.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/binding/hints.py:143-148`:

```python
    names = annotate.__code__.co_freevars
    return {
        name: cell.cell_contents for name, cell in zip(names, cells)
        if name != "__classdict__"
    }

```

### Context

- **Callers:** `enclosed_names` is not used elsewhere in the package by name. Found by searching for the name.

### Fix

Skip empty cells:

      found: dict[str, Any] = {}
      for name, cell in zip(names, cells):
          # A name not yet assigned leaves its cell empty.
          with suppress(ValueError):
              if name != "__classdict__":
                  found[name] = cell.cell_contents
      return found

      with `from contextlib import suppress` at the top.

**Trade-offs and behavior changes:**

Only declarations that raised `ValueError` change. They now give the plan, or `DefinitionError` naming the parameter. Each fix was applied alone to a full copy. It passed the whole `tests` folder on 3.14 (1603 passed, 1 skipped) and 3.12 (1601 passed, 3 skipped), `ruff check src` and mypy. No fix depends on another.

### Test

The script above as a test, skipped below 3.14, in a module without the `__future__` import (`tests/test_late_annotations.py`).

### Verified

confirmed -- reproduced on 3.14 (3.12 evaluates at definition); fix and test pass alone and combined

## binding.hints-02: A decorated operation is resolved in the wrapper's module

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/binding/hints.py:67`. `type_hints`, line 67
- Files: `endpoint/src/endpoint/binding/hints.py`, `endpoint/tests/test_generics.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

An SDK may put its own `functools.wraps` decorator under `operation`. The first pass follows `__wrapped__`, but the fallback reads `fn.__globals__`, which belongs to the decorator's module. If any one annotation fails, such as a `TYPE_CHECKING` return beside `response=`, every module-level type is reported as unresolvable.

### Evidence

Same on 3.12 and 3.14. `deco.wrap` is a plain `functools.wraps` decorator in another module:

      # other.py
      from __future__ import annotations
      import deco
      class Local: pass
      @deco.wrap
      def go(self, f: Local) -> Missing: ...

      type_hints(other.go)
      # DefinitionError: 'go' annotates 'f' as 'Local', which cannot be resolved ...

**Shared by every finding in this report:**

The unchanged copy passed first. Line numbers are those of `src/endpoint/binding/hints.py`. Each fix was applied alone to a full copy. It passed the whole `tests` folder on 3.14 (1603 passed, 1 skipped) and 3.12 (1601 passed, 3 skipped), `ruff check src` and mypy. No fix depends on another.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/binding/hints.py:66-68`:

```python
    # the type. The text is then read in the module's.
    known    = {**getattr(fn, "__globals__", {}), **enclosed_names(fn), **scope}
    texts    = written_annotations(fn)
```

### Context

- **Callers:** `type_hints` is used at `endpoint/src/endpoint/binding/resolve.py:72`, `endpoint/src/endpoint/mounts/mount.py:96`, `endpoint/src/endpoint/operations/base.py:159`. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_generics.py`.

### Fix

**Decided when all findings were combined. This wins over the rest:**

- binding.hints-02 and -04 edit one expression. Keep `unwrap(fn)`.

**First proposal:**

Read the globals of the wrapped function:

      from inspect import signature, unwrap
      ...
          known    = {**getattr(unwrap(fn), "__globals__", {}), **enclosed_names(fn), **scope}

**Trade-offs and behavior changes:**

A wrapper that rewrites annotations in its own module's names would now be read in the wrapped one, which is what the first pass already does. Unwrapped functions are unaffected. Each fix was applied alone to a full copy. It passed the whole `tests` folder on 3.14 (1603 passed, 1 skipped) and 3.12 (1601 passed, 3 skipped), `ruff check src` and mypy. No fix depends on another.

### Test

Two small modules as above; assert `type_hints(go) == {"f": Local}`.

The hunt named no test file. `endpoint/tests/test_generics.py` is where tests of this code are now.

### Verified

confirmed -- reproduced on 3.12 and 3.14; fix and test pass

## binding.hints-03: The fallback forgets the function's own type parameters

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/binding/hints.py:52-55`. `type_hints`, lines 52-55
- Files: `endpoint/src/endpoint/binding/hints.py`, `endpoint/tests/test_generics.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

For `def go[M](self, x: list[M]) -> Missing`, the error blames `x`, which is fine, and not the return. The first pass knows `M`; the fallback gets only the class's parameters.

### Evidence

Same on 3.12 and 3.14, with the `__future__` import:

      def f[M](self, x: list[M]) -> Missing: ...
      type_hints(f)
      # DefinitionError: 'f' annotates 'x' as 'list[M]', which cannot be resolved ...

**Shared by every finding in this report:**

The unchanged copy passed first. Line numbers are those of `src/endpoint/binding/hints.py`. Each fix was applied alone to a full copy. It passed the whole `tests` folder on 3.14 (1603 passed, 1 skipped) and 3.12 (1601 passed, 3 skipped), `ruff check src` and mypy. No fix depends on another.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/binding/hints.py:51-56`:

```python
    """
    scope = {
        parameter.__name__: parameter
        for parameter in getattr(owner, "__type_params__", ())
    }
    try:
```

### Context

- **Callers:** `type_hints` is used at `endpoint/src/endpoint/binding/resolve.py:72`, `endpoint/src/endpoint/mounts/mount.py:96`, `endpoint/src/endpoint/operations/base.py:159`. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_generics.py`.

### Fix

Add them to `scope`:

      for parameter in (
          *getattr(owner, "__type_params__", ()),
          *getattr(fn, "__type_params__", ()),
      )

**Trade-offs and behavior changes:**

`scope` also becomes `localns` on the first pass, where `get_type_hints` already sees these names. A function's parameter hides a class's of the same name, as in Python. Each fix was applied alone to a full copy. It passed the whole `tests` folder on 3.14 (1603 passed, 1 skipped) and 3.12 (1601 passed, 3 skipped), `ruff check src` and mypy. No fix depends on another.

### Test

Assert `set(type_hints(f)) == {"x"}` for the function above.

The hunt named no test file. `endpoint/tests/test_generics.py` is where tests of this code are now.

### Verified

confirmed -- reproduced on 3.12 and 3.14; fix and test pass

## binding.hints-04: On 3.14, the fallback loses types declared in the component's body

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/binding/hints.py:64-69`. `type_hints`, lines 64-69
- Files: `endpoint/src/endpoint/binding/hints.py`, `endpoint/tests/test_generics.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Without the `__future__` import, 3.14 reads annotations in class scope, so a nested `Filter` class works. In a component that also has an operation named `list` and an annotation `list[...]` (the I-014 shape), the whole evaluation fails, the text `Filter` is read in the module, and a working type is refused.

### Evidence

3.14:

      class Books(Namespace[dict]):
          class Filter(str): pass
          @operation.get("/")
          def list(self) -> dict: ...
          @operation.get("/search")
          def search(self, ids: list[int], f: Filter) -> dict: ...

      api.books.search([1], Books.Filter("x"))
      # DefinitionError: 'Books.search' annotates 'f' as 'Filter', which cannot be resolved ...

**Shared by every finding in this report:**

The unchanged copy passed first. Line numbers are those of `src/endpoint/binding/hints.py`. Each fix was applied alone to a full copy. It passed the whole `tests` folder on 3.14 (1603 passed, 1 skipped) and 3.12 (1601 passed, 3 skipped), `ruff check src` and mypy. No fix depends on another.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/binding/hints.py:63-70`:

```python

    # One at a time, so that one failure does not lose the others. Python 3.14
    # reads a name in the class's scope, where an operation called `list` hides
    # the type. The text is then read in the module's.
    known    = {**getattr(fn, "__globals__", {}), **enclosed_names(fn), **scope}
    texts    = written_annotations(fn)
    receiver = next(iter(signature_of(fn)), None)

```

### Context

- **Callers:** `type_hints` is used at `endpoint/src/endpoint/binding/resolve.py:72`, `endpoint/src/endpoint/mounts/mount.py:96`, `endpoint/src/endpoint/operations/base.py:159`. Found by searching for the name.
- **Related findings:** binding.hints-02.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_generics.py`.

### Fix

**Decided when all findings were combined. This wins over the rest:**

- binding.hints-02 and -04 edit one expression. Keep `unwrap(fn)`.

**First proposal:**

Add the owner's classes, and only its classes, so an operation cannot hide a type:

      nested   = {
          name: value for name, value in getattr(owner, "__dict__", {}).items()
          if isinstance(value, type)
      }
      known    = {
          **getattr(fn, "__globals__", {}),
          **enclosed_names(fn),
          **nested,
          **scope,
      }

**Trade-offs and behavior changes:**

It also accepts more on 3.12: a component's nested class named in a `__future__` annotation was refused and now resolves (checked with a plain class). Type checkers accept it already. In the fallback a nested class hides a module name of the same spelling, as class scope does. Each fix was applied alone to a full copy. It passed the whole `tests` folder on 3.14 (1603 passed, 1 skipped) and 3.12 (1601 passed, 3 skipped), `ruff check src` and mypy. No fix depends on another.

### Test

The declaration above in a module without the `__future__` import; the call is sent.

The hunt named no test file. `endpoint/tests/test_generics.py` is where tests of this code are now.

### Verified

confirmed -- reproduced on 3.14; fix and test pass, also together with binding.hints-02 (keep `unwrap(fn)` in the new `known`)

## binding.hints-05: Much of the fallback and the receiver check has no test

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/binding/hints.py:30-96`. `type_hints`, `names_member`, `declared_arguments`
- Files: `endpoint/tests/test_hints.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The suite stays green if: a bare hidden type (`ids: list`) is taken to be the operation; a function inside `Annotated` metadata is taken to be a member; a class's type parameter is lost when another annotation fails; a class-scope type is lost the same way; `"list["` raises a raw `SyntaxError`; `def f()` is not refused with "take self"; or a positional-only `self` is refused.

### Evidence

Mutations 26, 29, 31, 34, 35, 36, 39, 40, 42, 45 and 46 survived the full `tests` folder. The tests below pass on the unchanged source and fail under them.

**Shared by every finding in this report:**

The unchanged copy passed first. Line numbers are those of `src/endpoint/binding/hints.py`. Each fix was applied alone to a full copy. It passed the whole `tests` folder on 3.14 (1603 passed, 1 skipped) and 3.12 (1601 passed, 3 skipped), `ruff check src` and mypy. No fix depends on another.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 26 | 61 | `if not any(names_member(hint) for hint in hints.values()):` to `if True:` | related, then `tests` | survived | binding.hints-05 |
| 29 | 26 | `(NameError, TypeError, AttributeError, SyntaxError)` to `(NameError, TypeError, AttributeError)` | related, then `tests` | survived | binding.hints-05 |
| 31 | 67 | `, **scope}` to `}` | related, then `tests` | survived | binding.hints-05 |
| 34 | 75 | `(annotation, texts[name])` to `(annotation,)` | related, then `tests` | survived | binding.hints-05 |
| 35 | 75 | `(annotation, texts[name])` to `(texts[name],)` | related, then `tests` | survived | binding.hints-05 |
| 36 | 84 | `if not names_member(hint):` to `if True:` | related, then `tests` | survived | binding.hints-05 |
| 39 | 106 | `return True` to `return False` | related, then `tests` | survived | binding.hints-05 |
| 40 | 109 | `given = given[:1]` to `pass` | related, then `tests` | survived | binding.hints-05 |
| 42 | 123 | `format=Format.FORWARDREF` to `format=Format.STRING` | related, then `tests` | survived | binding.hints-05 |
| 45 | 162 | `first is None or first.kind not in` to `first is None and first.kind not in` | related, then `tests` | survived | binding.hints-05 |
| 46 | 163 | `first.POSITIONAL_ONLY,` to (removed) | related, then `tests` | survived | binding.hints-05 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/binding/hints.py:29-78`:

```python

def type_hints(
    fn:    Callable[..., Any],
    owner: type | None = None,
) -> Mapping[str, Any]:
    """Return `fn`'s annotations with `Annotated` metadata preserved.

    A return annotation that cannot be resolved is left out, since an
    operation naming its `response=` never reads it.

    Parameters
    ----------
    owner
        The class declaring `fn`. Its type parameters are in scope for an
        annotation, and `get_type_hints` alone does not see them.

    Raises
    ------
    `DefinitionError`
        If a parameter's annotation cannot be resolved, which usually
        means it names something imported only under ``TYPE_CHECKING``.
        Its marker would be lost, or its request options sent.
    """
    scope = {
        parameter.__name__: parameter
        for parameter in getattr(owner, "__type_params__", ())
    }
    try:
        hints = get_type_hints(fn, localns=scope or None, include_extras=True)
    except UNRESOLVED:
        pass
    else:
        if not any(names_member(hint) for hint in hints.values()):
            return hints

    # One at a time, so that one failure does not lose the others. Python 3.14
    # reads a name in the class's scope, where an operation called `list` hides
    # the type. The text is then read in the module's.
    known    = {**getattr(fn, "__globals__", {}), **enclosed_names(fn), **scope}
    texts    = written_annotations(fn)
    receiver = next(iter(signature_of(fn)), None)

    resolved: dict[str, Any] = {}
    for name, annotation in evaluated_annotations(fn).items():
        if name == receiver:
            continue
        for written in (annotation, texts[name]):
            try:
                hint = get_type_hints(
                    NamedAnnotation(written),
```

### Context

- **Callers:** `type_hints` is used at `endpoint/src/endpoint/binding/resolve.py:72`, `endpoint/src/endpoint/mounts/mount.py:96`, `endpoint/src/endpoint/operations/base.py:159`; `names_member` is used at `endpoint/src/endpoint/binding/hints.py:61`, `endpoint/src/endpoint/binding/hints.py:84`, `endpoint/src/endpoint/binding/hints.py:110`. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_generics.py`.

### Fix

**The verifier's correction. It wins over the first proposal below:**

In the new file there must be no `from __future__ import annotations`, and no module name `Missing`, or `test_a_class_parameter_survives_another_failure` resolves the return and fails.

**First proposal:**

Add the tests.

**Trade-offs and behavior changes:**

None: tests only. Checked that they pass on 3.12 and 3.14. The two 3.14 tests compile their source with `dont_inherit=True`, so no `__future__` import applies.

### Test

In a new `tests/test_hints.py`, importing `sys`, `pytest`, `Annotated`, `Any`, `DefinitionError`, `type_hints`, `plan_binding` and `PathTemplate`:

      @pytest.mark.parametrize("source", [
          "def go(): ...", "def go(*, self): ...",
      ])
      def test_a_declaration_without_a_receiver_is_refused(source):
          scope: dict[str, Any] = {}
          exec(source, scope)
          with pytest.raises(DefinitionError, match="take self"):
              plan_binding_for(scope["go"])


      def test_a_malformed_annotation_is_refused():
          def op(self, ids) -> None: ...

          op.__annotations__ = {"ids": "list["}
          with pytest.raises(DefinitionError, match="cannot be resolved"):
              plan_binding_for(op)


      class Holder[T]:
          def go(self, item: "T") -> "Missing": ...  # noqa: F821


      def test_a_class_parameter_survives_another_failure():
          assert set(type_hints(Holder.go, Holder)) == {"item"}


      @pytest.mark.skipif(sys.version_info < (3, 14), reason="evaluated at once")
      def test_a_bare_hidden_type_is_read_in_the_module():
          scope: dict[str, Any] = {"__name__": "late"}
          exec(compile(
              "class Books:\n"
              "    def list(self): ...\n"
              "    def search(self, ids: list): ...\n",
              "late", "exec", dont_inherit=True,
          ), scope)
          assert type_hints(scope["Books"].search) == {"ids": list}

      @pytest.mark.skipif(sys.version_info < (3, 14), reason="evaluated at once")
      def test_a_class_scope_name_survives_another_failure():
          scope: dict[str, Any] = {"__name__": "late"}
          exec(compile(
              "class Books:\n"
              "    class Filter: pass\n"
              "    def go(self, f: Filter) -> Missing: ...\n",
              "late", "exec", dont_inherit=True,
          ), scope)
          books = scope["Books"]
          assert type_hints(books.go) == {"f": books.Filter}


      def test_a_function_in_a_note_is_not_read_as_a_member():
          def op(self, ids) -> None: ...

          op.__annotations__ = {"ids": Annotated[str, lambda value: value]}
          assert list(type_hints(op)) == ["ids"]


      def test_a_receiver_may_be_positional_only():
          def op(self, /, ids: int) -> None: ...

          assert plan_binding_for(op).accepted == ("ids",)

      where `plan_binding_for(fn)` is `plan_binding(fn, PathTemplate.parse("/"))`.

### Verified

confirmed -- mutations 26, 29, 31, 34, 35, 36, 39, 40, 42, 45 and 46 pass the full `tests` folder and fail the tests

## Considered

- The fallback resolves each annotation twice, object then text. Both are needed: the text for a name the class scope hides, the object for class-scope and closure names (mutations 34 and 35).
- `names_member` treats anything with `__get__` as a member. It is how a bare `list` is told from the builtin. No typing construct has `__get__`.
- A nested class named in an operation under `from __future__ import annotations` is refused, with a clear error. binding.hints-04 would change it.
- `UNRESOLVED` leaves out rarer errors such as `ImportError`. No annotation was found that raises one.
- `NamedAnnotation` is a class for one attribute. `get_type_hints` needs an object with `__annotations__`.

Every mutation tried is in `../original/modules/binding.hints.md`.

## Minor

- none

## Unproven

Checked later. `../original/unproven.md` has the results, and `findings.md` what is left.

* `enclosed_names` may be needed less than it looks. It survived the suite and two tries at a case (`list[Local]` and `Local | list`), because a 3.14 `ForwardRef` carries its own closure cells. Finding an annotation that fails without it, or showing that none can, would settle it.
