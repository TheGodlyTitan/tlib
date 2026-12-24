# Module: binding.resolve

- Stage: verified
- File: endpoint/src/endpoint/binding/resolve.py

## binding.resolve-01: A default for request options is accepted and then ignored

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/binding/resolve.py:86-91`. `plan_binding`, lines 86-91
- Files: `endpoint/src/endpoint/binding/resolve.py`, `endpoint/tests/test_client.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Only a missing default is refused. `options: RequestOptions = RequestOptions(timeout=60)` is the obvious way to give one operation a longer timeout. It is accepted, and the timeout is never applied: `options` is not a spec, so `BindingPlan.arguments` never fills its default. The message itself says "request options must default to None".

### Evidence

Same on 3.12 and 3.14:

      class A(Namespace[dict]):
          @operation.get("/")
          def go(self, options: RequestOptions = RequestOptions(timeout=60)) -> dict: ...

      api.c.go(); print(api.transport.last.timeout)     # None

**Shared by every finding in this report:**

The unchanged copy passed first. Line numbers are those of `src/endpoint/binding/resolve.py`. Each fix was applied alone to a full copy. It passed the whole `tests` folder on 3.14 (1603 passed, 1 skipped) and 3.12 (1601 passed, 3 skipped), `ruff check src` and mypy. No fix depends on another.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/binding/resolve.py:85-92`:

```python
            positional.append(name)
        if names_options(hints.get(name)):
            if parameter.default is Parameter.empty:
                raise DefinitionError(
                    f"operation {fn.__qualname__!r} requires {name!r}; "
                    f"request options must default to None",
                )
            options = name
```

### Context

- **Callers:** `plan_binding` is used at `endpoint/src/endpoint/operations/base.py:280`. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_core.py`.

### Fix

Refuse every default but `None`. `Parameter.empty` is not `None`, so one test covers both:

      if parameter.default is not None:

**Trade-offs and behavior changes:**

A declaration with another default now raises `DefinitionError` at its first call. Its default never had an effect. No example, doc page or README declares one (grep for `options: RequestOptions` without `= None`). Each fix was applied alone to a full copy. It passed the whole `tests` folder on 3.14 (1603 passed, 1 skipped) and 3.12 (1601 passed, 3 skipped), `ruff check src` and mypy. No fix depends on another.

### Test

Declare `options: RequestOptions = RequestOptions(timeout=3)` and expect `DefinitionError` with "must default to None", beside `test_options_a_caller_must_pass_are_a_definition_error` in `tests/test_client.py`.

### Verified

revised -- reproduced on 3.12 and 3.14 and the fix passes; severity only: no example, doc or test declares such a default, and both guides write `= None` Severity was medium when first reported.

## binding.resolve-02: A second request-options parameter silently replaces the first

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/binding/resolve.py:92`. `plan_binding`, line 92
- Files: `endpoint/src/endpoint/binding/resolve.py`, `endpoint/tests/test_core.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

With two parameters typed `RequestOptions`, `options` is set to the last one. The first is still accepted from the caller, then dropped: not applied and not sent. A second body is refused; a second options parameter is not.

### Evidence

Same on 3.12 and 3.14:

      @operation.get("/")
      def go(self, first: RequestOptions | None = None,
             second: RequestOptions | None = None) -> dict: ...

      api.c.go(first=RequestOptions(timeout=7))
      print(api.transport.last.timeout, api.transport.last.query)   # None ()

**Shared by every finding in this report:**

The unchanged copy passed first. Line numbers are those of `src/endpoint/binding/resolve.py`. Each fix was applied alone to a full copy. It passed the whole `tests` folder on 3.14 (1603 passed, 1 skipped) and 3.12 (1601 passed, 3 skipped), `ruff check src` and mypy. No fix depends on another.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/binding/resolve.py:91-93`:

```python
                )
            options = name
            continue
```

### Context

- **Callers:** `plan_binding` is used at `endpoint/src/endpoint/operations/base.py:280`. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_core.py`.

### Fix

Before `options = name`:

      if options is not None:
          raise DefinitionError(
              f"operation {fn.__qualname__!r} declares request options "
              f"twice, as {options!r} and {name!r}",
          )

**Trade-offs and behavior changes:**

A declaration with two now raises `DefinitionError`. Calls that passed only the last one worked before and now fail. Each fix was applied alone to a full copy. It passed the whole `tests` folder on 3.14 (1603 passed, 1 skipped) and 3.12 (1601 passed, 3 skipped), `ruff check src` and mypy. No fix depends on another.

### Test

The declaration above; expect `DefinitionError` matching "twice".

The hunt named no test file. `endpoint/tests/test_core.py` is where tests of this code are now.

### Verified

confirmed -- reproduced on 3.12 and 3.14; fix and test pass

## binding.resolve-03: The two-marker error does not name the operation or parameter

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/binding/resolve.py:149-155`, `endpoint/src/endpoint/binding/resolve.py:218`. `resolve_marker`, lines 149-155; `annotated_marker`, line 218
- Files: `endpoint/src/endpoint/binding/resolve.py`, `endpoint/tests/test_binding.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Every other error from this module names the operation. This one prints only the annotation, with every marker field, so an SDK author cannot tell which of many operations is broken.

### Evidence

Output on 3.14 for `size: Annotated[int, Query("a")] | Annotated[str, Query("b")]`:

      DefinitionError typing.Annotated[int, Query(alias='a', encoder=None,
      style=<QueryStyle.REPEAT: 'repeat'>, send_none=False, spread=False)] |
      typing.Annotated[str, Query(alias='b', ...)] holds two parameter markers;
      write one around the whole union

**Shared by every finding in this report:**

The unchanged copy passed first. Line numbers are those of `src/endpoint/binding/resolve.py`. Each fix was applied alone to a full copy. It passed the whole `tests` folder on 3.14 (1603 passed, 1 skipped) and 3.12 (1601 passed, 3 skipped), `ruff check src` and mypy. No fix depends on another.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/binding/resolve.py:148-156`:

```python
    """
    try:
        explicit = annotated_marker(annotation)
    except UNRESOLVED as exc:
        raise DefinitionError(
            f"{qualname!r} annotates {name!r} with a type alias that cannot "
            f"be resolved at runtime: {exc}",
        ) from exc

```

`endpoint/src/endpoint/binding/resolve.py:217-219`:

```python
    if len(found) > 1:
        raise DefinitionError(
            f"{annotation!r} holds two parameter markers; write one around "
```

### Context

- **Callers:** `resolve_marker` is used at `endpoint/src/endpoint/binding/resolve.py:95`; `annotated_marker` is used at `endpoint/src/endpoint/binding/resolve.py:150`, `endpoint/src/endpoint/binding/resolve.py:235`. Found by searching for the name.

### Fix

In `resolve_marker`, add a clause before `except UNRESOLVED`:

      except DefinitionError as exc:
          raise DefinitionError(f"{qualname!r} annotates {name!r}: {exc}") from exc

**Trade-offs and behavior changes:**

The message gains a prefix. The class is unchanged and the existing `match="two parameter markers"` still passes. Each fix was applied alone to a full copy. It passed the whole `tests` folder on 3.14 (1603 passed, 1 skipped) and 3.12 (1601 passed, 3 skipped), `ruff check src` and mypy. No fix depends on another.

### Test

In `test_a_union_of_two_markers_is_refused`, match `"list' annotates 'size'.*two parameter markers"`.

The hunt named no test file. `endpoint/tests/test_binding.py` is where tests of this code are now.

### Verified

confirmed -- reproduced on 3.12 and 3.14; fix and test pass

## binding.resolve-04: The inference rule is pointed to in the wrong place and misstated

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/binding/resolve.py:138`, `endpoint/src/endpoint/binding/__init__.py:7-13`. `resolve_marker` docstring, line 138; `binding/__init__.py`, lines 7-13
- Files: `endpoint/src/endpoint/binding/resolve.py`, `endpoint/src/endpoint/binding/__init__.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`resolve_marker` says the rule is stated in "this module's docstring". `resolve.py` has no module docstring. The text it means is in the package's `__init__.py`, and that says an **unannotated** parameter is inferred. In fact any parameter without a marker is: `server_id: str` becomes a path parameter. `docs/operations.md` states it correctly.

### Evidence

`resolve.py` begins with `from __future__ import annotations`. `tests/test_core.py::test_a_name_matching_a_placeholder_becomes_a_path_parameter` passes `server_id: str`, which is annotated, and expects a path parameter.

**Shared by every finding in this report:**

The unchanged copy passed first. Line numbers are those of `src/endpoint/binding/resolve.py`. Each fix was applied alone to a full copy. It passed the whole `tests` folder on 3.14 (1603 passed, 1 skipped) and 3.12 (1601 passed, 3 skipped), `ruff check src` and mypy. No fix depends on another.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/binding/resolve.py:137-139`:

```python
    An explicit marker inside `Annotated` is returned unchanged, wherever a
    ``type`` alias or a union with `None` puts it. Anything
    else is inferred by the rule this module's docstring states.
```

`endpoint/src/endpoint/binding/__init__.py:6-14`:

```python

The rule has two halves, and the explicit half always wins:

1. A parameter annotated `Annotated[T, Query()]` -- or `Path`, `Header`,
   `Body` -- goes where its marker says.
2. An unannotated parameter whose name matches a ``{placeholder}``
   anywhere in the resolved path is a path parameter. One named ``body``
   is the body. Everything else is a query parameter.

```

### Context

- **Callers:** `resolve_marker` is used at `endpoint/src/endpoint/binding/resolve.py:95`. Found by searching for the name.

### Fix

Text only. In `resolve_marker`: "Anything else is inferred by the rule the `endpoint.binding` docstring states." In `binding/__init__.py`, rule 2: "A parameter with no marker whose name matches ...".

**Trade-offs and behavior changes:**

None: two docstrings. Checked that no test or script reads them (`tests/test_docs.py` and `tests/test_samples.py` read `docs/` and `README.md`).

### Test

None. Prose.

### Verified

confirmed -- `resolve.py` has no module docstring, and `binding/__init__.py` rule 2 says "unannotated"; text only, suite passes

## binding.resolve-05: Several refusals and marker forms have no test

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/binding/resolve.py:78`. `plan_binding` line 78; `annotated_marker`, `member_marker`, `names_options`, `check_wire_names`
- Files: `endpoint/tests/test_binding.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The suite stays green if: `**kwargs` is accepted (it would be sent as a query parameter named `kwargs`); `Annotated[str, Header]` with the marker class is ignored; a note around a marker alias or around `RequestOptions` hides it; the last marker wins, not the first as documented; or query names `q` and `Q` are called one name.

### Evidence

Mutations 58, 69, 74, 75, 76 and 80 survived the full `tests` folder. The tests below pass on the unchanged source and fail under each.

**Shared by every finding in this report:**

The unchanged copy passed first. Line numbers are those of `src/endpoint/binding/resolve.py`. Each fix was applied alone to a full copy. It passed the whole `tests` folder on 3.14 (1603 passed, 1 skipped) and 3.12 (1601 passed, 3 skipped), `ruff check src` and mypy. No fix depends on another.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 58 | 78 | `(Parameter.VAR_POSITIONAL, Parameter.VAR_KEYWORD)` to `(Parameter.VAR_POSITIONAL,)` | related, then `tests` | survived | binding.resolve-05 |
| 69 | 185 | `names_options(get_args(member)[0]) if get_origin(member) is Annotated else member is RequestOptions` to `member is RequestOptions` | related, then `tests` | survived | binding.resolve-05 |
| 74 | 230 | `for meta in metadata:` to `for meta in reversed(metadata):` | related, then `tests` | survived | binding.resolve-05 |
| 75 | 233 | `isinstance(meta, type) and issubclass(meta, Param)` to `False` | related, then `tests` | survived | binding.resolve-05 |
| 76 | 235 | `return annotated_marker(inner)` to `return None` | related, then `tests` | survived | binding.resolve-05 |
| 80 | 257 | `spec.wire.lower() if is_header else spec.wire` to `spec.wire.lower()` | related, then `tests` | survived | binding.resolve-05 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/binding/resolve.py:77-79`:

```python
    for name, parameter in parameters.items():
        if parameter.kind in (Parameter.VAR_POSITIONAL, Parameter.VAR_KEYWORD):
            raise DefinitionError(
```

### Context

- **Callers:** `plan_binding` is used at `endpoint/src/endpoint/operations/base.py:280`; `annotated_marker` is used at `endpoint/src/endpoint/binding/resolve.py:150`, `endpoint/src/endpoint/binding/resolve.py:235`. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_core.py`.

### Fix

Add the tests.

**Trade-offs and behavior changes:**

None: tests only. Checked that they pass on 3.12 and 3.14.

### Test

In `tests/test_binding.py` (with `plan_binding` and `PathTemplate` imported):

      def plan_for(fn, path="/"):
          return plan_binding(fn, PathTemplate.parse(path))


      def test_var_keyword_is_refused():
          def op(self, **extra: str) -> None: ...

          with pytest.raises(DefinitionError, match="must each be named"):
              plan_for(op)


      def test_query_names_differ_by_case():
          def op(self, q: str, Q: str) -> None: ...

          assert [spec.wire for spec in plan_for(op).query] == ["q", "Q"]


      def test_a_marker_class_and_a_note_around_an_alias_count():
          def op(
              self,
              a: Annotated[str, Header],
              c: Annotated[str, Query("x"), Query("y")],
              b: Annotated[Annotated[str, Query("bee")] | None, "note"] = None,
              options: Annotated[RequestOptions | None, "note"] = None,
          ) -> None: ...

          plan = plan_for(op)
          assert [spec.wire for spec in (*plan.query, *plan.headers)] == ["x", "bee", "a"]
          assert plan.options == "options"

### Verified

confirmed -- mutations 58, 69, 74, 75, 76 and 80 pass the full `tests` folder on 3.14 and fail the tests

## Considered

- With an assignment alias `Size = Annotated[int, Query("pageSize")]`, `Annotated[Size, Query("x")]` keeps `pageSize`, because Python flattens the two and only the first marker counts. The docstring says so. A `type` alias lets the outer one win.
- A marker inside a collection, `list[Annotated[str, Query(...)]]`, is not read. The docstring names only aliases and unions.
- `names_options` returns `False` for an alias it cannot open. `resolve_marker` reports it next, and `test_an_alias_that_cannot_be_resolved_is_refused` pins that.
- A bare `Param()` marker reaches `spec.location` and fails: known as params.location-E1 (now params.base-01).

Every mutation tried is in `../original/modules/binding.resolve.md`.

## Minor

- none

## Unproven

Checked later. `../original/unproven.md` has the results, and `findings.md` what is left.

* A subclass of `RequestOptions` as the annotation is not seen as options, because the test is `is`. No caller subclasses it. Whether it should be allowed is a design choice.
