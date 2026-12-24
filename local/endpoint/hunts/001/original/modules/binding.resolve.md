# binding.resolve
Verdict: minor changes
Verified: 2026-12-23, 4 confirmed, 1 revised, 0 rejected

The unchanged copy passed first. Line numbers are those of `src/endpoint/binding/resolve.py`. Each fix was applied alone to a full copy. It passed the whole `tests` folder on 3.14 (1603 passed, 1 skipped) and 3.12 (1601 passed, 3 skipped), `ruff check src` and mypy. No fix depends on another.

## binding.resolve-01: A default for request options is accepted and then ignored
- Verdict:   revised -- reproduced on 3.12 and 3.14 and the fix passes; severity only: no example, doc or test declares such a default, and both guides write `= None`
- Final severity: low
- Where:     `plan_binding`, lines 86-91
- Type:      bug
- Severity:  medium
- Problem:   Only a missing default is refused. `options: RequestOptions = RequestOptions(timeout=60)` is the obvious way to give one operation a longer timeout. It is accepted, and the timeout is never applied: `options` is not a spec, so `BindingPlan.arguments` never fills its default. The message itself says "request options must default to None".
- Evidence:  Same on 3.12 and 3.14:

        class A(Namespace[dict]):
            @operation.get("/")
            def go(self, options: RequestOptions = RequestOptions(timeout=60)) -> dict: ...

        api.c.go(); print(api.transport.last.timeout)     # None
- Fix:       Refuse every default but `None`. `Parameter.empty` is not `None`, so one test covers both:

        if parameter.default is not None:
- Trade-off: A declaration with another default now raises `DefinitionError` at its first call. Its default never had an effect. No example, doc page or README declares one (grep for `options: RequestOptions` without `= None`). Each fix was applied alone to a full copy. It passed the whole `tests` folder on 3.14 (1603 passed, 1 skipped) and 3.12 (1601 passed, 3 skipped), `ruff check src` and mypy. No fix depends on another.
- Test:      Declare `options: RequestOptions = RequestOptions(timeout=3)` and expect `DefinitionError` with "must default to None", beside `test_options_a_caller_must_pass_are_a_definition_error` in `tests/test_client.py`.

## binding.resolve-02: A second request-options parameter silently replaces the first
- Verdict:   confirmed -- reproduced on 3.12 and 3.14; fix and test pass
- Final severity: low
- Where:     `plan_binding`, line 92
- Type:      bug
- Severity:  low
- Problem:   With two parameters typed `RequestOptions`, `options` is set to the last one. The first is still accepted from the caller, then dropped: not applied and not sent. A second body is refused; a second options parameter is not.
- Evidence:  Same on 3.12 and 3.14:

        @operation.get("/")
        def go(self, first: RequestOptions | None = None,
               second: RequestOptions | None = None) -> dict: ...

        api.c.go(first=RequestOptions(timeout=7))
        print(api.transport.last.timeout, api.transport.last.query)   # None ()
- Fix:       Before `options = name`:

        if options is not None:
            raise DefinitionError(
                f"operation {fn.__qualname__!r} declares request options "
                f"twice, as {options!r} and {name!r}",
            )
- Trade-off: A declaration with two now raises `DefinitionError`. Calls that passed only the last one worked before and now fail. Each fix was applied alone to a full copy. It passed the whole `tests` folder on 3.14 (1603 passed, 1 skipped) and 3.12 (1601 passed, 3 skipped), `ruff check src` and mypy. No fix depends on another.
- Test:      The declaration above; expect `DefinitionError` matching "twice".

## binding.resolve-03: The two-marker error does not name the operation or parameter
- Verdict:   confirmed -- reproduced on 3.12 and 3.14; fix and test pass
- Final severity: low
- Where:     `resolve_marker`, lines 149-155; `annotated_marker`, line 218
- Type:      contract
- Severity:  low
- Problem:   Every other error from this module names the operation. This one prints only the annotation, with every marker field, so an SDK author cannot tell which of many operations is broken.
- Evidence:  Output on 3.14 for `size: Annotated[int, Query("a")] | Annotated[str, Query("b")]`:

        DefinitionError typing.Annotated[int, Query(alias='a', encoder=None,
        style=<QueryStyle.REPEAT: 'repeat'>, send_none=False, spread=False)] |
        typing.Annotated[str, Query(alias='b', ...)] holds two parameter markers;
        write one around the whole union
- Fix:       In `resolve_marker`, add a clause before `except UNRESOLVED`:

        except DefinitionError as exc:
            raise DefinitionError(f"{qualname!r} annotates {name!r}: {exc}") from exc
- Trade-off: The message gains a prefix. The class is unchanged and the existing `match="two parameter markers"` still passes. Each fix was applied alone to a full copy. It passed the whole `tests` folder on 3.14 (1603 passed, 1 skipped) and 3.12 (1601 passed, 3 skipped), `ruff check src` and mypy. No fix depends on another.
- Test:      In `test_a_union_of_two_markers_is_refused`, match `"list' annotates 'size'.*two parameter markers"`.

## binding.resolve-04: The inference rule is pointed to in the wrong place and misstated
- Verdict:   confirmed -- `resolve.py` has no module docstring, and `binding/__init__.py` rule 2 says "unannotated"; text only, suite passes
- Final severity: low
- Where:     `resolve_marker` docstring, line 138; `binding/__init__.py`, lines 7-13
- Type:      contract
- Severity:  low
- Problem:   `resolve_marker` says the rule is stated in "this module's docstring". `resolve.py` has no module docstring. The text it means is in the package's `__init__.py`, and that says an **unannotated** parameter is inferred. In fact any parameter without a marker is: `server_id: str` becomes a path parameter. `docs/operations.md` states it correctly.
- Evidence:  `resolve.py` begins with `from __future__ import annotations`. `tests/test_core.py::test_a_name_matching_a_placeholder_becomes_a_path_parameter` passes `server_id: str`, which is annotated, and expects a path parameter.
- Fix:       Text only. In `resolve_marker`: "Anything else is inferred by the rule the `endpoint.binding` docstring states." In `binding/__init__.py`, rule 2: "A parameter with no marker whose name matches ...".
- Trade-off: None: two docstrings. Checked that no test or script reads them (`tests/test_docs.py` and `tests/test_samples.py` read `docs/` and `README.md`).
- Test:      None. Prose.

## binding.resolve-05: Several refusals and marker forms have no test
- Verdict:   confirmed -- mutations 58, 69, 74, 75, 76 and 80 pass the full `tests` folder on 3.14 and fail the tests
- Final severity: low
- Where:     `plan_binding` line 78; `annotated_marker`, `member_marker`, `names_options`, `check_wire_names`
- Type:      test
- Severity:  low
- Problem:   The suite stays green if: `**kwargs` is accepted (it would be sent as a query parameter named `kwargs`); `Annotated[str, Header]` with the marker class is ignored; a note around a marker alias or around `RequestOptions` hides it; the last marker wins, not the first as documented; or query names `q` and `Q` are called one name.
- Evidence:  Mutations 58, 69, 74, 75, 76 and 80 survived the full `tests` folder. The tests below pass on the unchanged source and fail under each.
- Fix:       Add the tests.
- Trade-off: None: tests only. Checked that they pass on 3.12 and 3.14.
- Test:      In `tests/test_binding.py` (with `plan_binding` and `PathTemplate` imported):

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

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 58 | 78 | `(Parameter.VAR_POSITIONAL, Parameter.VAR_KEYWORD)` to `(Parameter.VAR_POSITIONAL,)` | related, then `tests` | survived | binding.resolve-05 |
| 59 | 84 | `if parameter.kind is not Parameter.KEYWORD_ONLY:` to `if True:` | related | caught | - |
| 60 | 87 | `if parameter.default is Parameter.empty:` to `if False:` | related, then `tests` | caught (`test_client`) | - |
| 61 | 109 | `len(bodies) > 1` to `len(bodies) > 2` | related | caught | - |
| 62 | 115 | `check_wire_names(specs, fn.__qualname__)` to `pass` | related | caught | - |
| 63 | 151 | `except UNRESOLVED as exc:` to `except KeyError as exc:` | related | caught | - |
| 64 | 160 | `if wire not in path.params:` to `if False:` | related | caught | - |
| 65 | 159 | `wire = explicit.wire_name(name)` to `wire = name` | related | caught | - |
| 66 | 169 | `if name in path.params:` to `if False:` | related | caught | - |
| 67 | 172 | `if name == BODY_PARAM_NAME:` to `if False:` | related | caught | - |
| 68 | 182 | `except UNRESOLVED:` to `except KeyError:` | related | caught | - |
| 69 | 185 | `names_options(get_args(member)[0]) if get_origin(member) is Annotated else member is RequestOptions` to `member is RequestOptions` | related, then `tests` | survived | binding.resolve-05 |
| 70 | 194 | `(Union, UnionType)` to `(Union,)` | related, `tests` on 3.14 and 3.12 | survived on 3.14, caught on 3.12 | Equivalent on 3.14, where `Union` is `UnionType`. The 3.12 full suite catches it (`test_samples`). |
| 71 | 194 | `(Union, UnionType)` to `(UnionType,)` | related, `tests` on 3.14 and 3.12 | survived on 3.14, caught on 3.12 | Equivalent on 3.14. The 3.12 full suite catches it (`test_binding`). |
| 72 | 196 | `yield from open_members(member)` to `yield member` | related | caught | - |
| 73 | 217 | `len(found) > 1` to `len(found) > 2` | related | caught | - |
| 74 | 230 | `for meta in metadata:` to `for meta in reversed(metadata):` | related, then `tests` | survived | binding.resolve-05 |
| 75 | 233 | `isinstance(meta, type) and issubclass(meta, Param)` to `False` | related, then `tests` | survived | binding.resolve-05 |
| 76 | 235 | `return annotated_marker(inner)` to `return None` | related, then `tests` | survived | binding.resolve-05 |
| 77 | 252 | `spec.location is Location.BODY or (` to `False or (` | related, then `tests` | survived | Equivalent: only one body spec reaches this point, so it cannot clash. |
| 78 | 253 | `isinstance(marker, Query) and marker.spread` to `False` | related, then `tests` | survived | Needs two spreading parameters with one alias, or a spread and a plain parameter. Too rare to test. |
| 79 | 257 | `spec.wire.lower() if is_header else spec.wire` to `spec.wire` | related | caught | - |
| 80 | 257 | `spec.wire.lower() if is_header else spec.wire` to `spec.wire.lower()` | related, then `tests` | survived | binding.resolve-05 |
| 81 | 259 | `if other != spec.name:` to `if False:` | related | caught | - |

## Considered and kept
- With an assignment alias `Size = Annotated[int, Query("pageSize")]`, `Annotated[Size, Query("x")]` keeps `pageSize`, because Python flattens the two and only the first marker counts. The docstring says so. A `type` alias lets the outer one win.
- A marker inside a collection, `list[Annotated[str, Query(...)]]`, is not read. The docstring names only aliases and unions.
- `names_options` returns `False` for an alias it cannot open. `resolve_marker` reports it next, and `test_an_alias_that_cannot_be_resolved_is_refused` pins that.
- A bare `Param()` marker reaches `spec.location` and fails: known as params.location-E1.

## Unproven
- A subclass of `RequestOptions` as the annotation is not seen as options, because the test is `is`. No caller subclasses it. Whether it should be allowed is a design choice.
