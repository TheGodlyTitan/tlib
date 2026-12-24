# params.base
Verdict: minor changes
Verified: 2026-12-23, 0 confirmed, 2 revised, 0 rejected

## params.base-01: A bare `Param` marker fails with an empty `NotImplementedError`
- Verdict:   revised -- reproduced on 3.12 and 3.14; low, not medium, since it fails loudly at the first call and no example or guide writes a bare `Param`
- Final severity: low
- Correction: Severity only; the fix passes the suite, mypy and pyright, and the script then gets `DefinitionError`. One issue with params.location-E1.
- Owner: params.base-01
- Where:     `Param.location`, lines 36-44
- Type:      bug
- Severity:  medium
- Problem:   `Param` is a public name. An SDK author may write `Annotated[int, Param(alias="per_page")]` (rename only, let the place be inferred) or `Annotated[int, Param]`. The binder accepts it as a marker (`binding/resolve.py` `member_marker`), then `location` raises `NotImplementedError` with no text. It names no marker, parameter or operation. The class and client are built fine; the error comes from the first call. `check_operations`, which documents `DefinitionError`, raises the same empty error.
- Evidence:  Script, same output on 3.12 and 3.14:

        from typing import Annotated
        from endpoint import Client, Namespace, namespace, operation, Param
        from endpoint.testing import MockTransport, Route, check_operations
        for label, marker in (("Param(alias)", Param(alias="per_page")), ("Param class", Param)):
            class A(Namespace[dict]):
                @operation.get("/a")
                def get(self, size: Annotated[int, marker] = 1) -> dict: ...
            class Api(Client):
                HOST = "https://api.test"
                @namespace()
                def a(self) -> A: ...
            for what in ("check_operations", "call"):
                api = Api(transport=MockTransport([Route.json("GET", "/a", {})]))
                try:
                    check_operations(api) if what == "check_operations" else api.a.get()
                except Exception as exc:
                    print(label, what, "->", type(exc).__name__, repr(str(exc)))

        Param(alias) check_operations -> NotImplementedError ''
        Param(alias) call -> NotImplementedError ''
        Param class check_operations -> NotImplementedError ''
        Param class call -> NotImplementedError ''

- Fix:       Raise the library's declaration error with a message (the params layer may import `errors`):

        from endpoint.errors import DefinitionError
        ...
            raise DefinitionError(
                f"{self!r} names no place in a request; mark the argument with "
                f"Path, Query, Header or Body",
            )

    Tried in a copy: `tests` pass on 3.12 and 3.14, `examples` pass, ruff, mypy and pyright (`src/endpoint/params`) are clean. The script then prints `DefinitionError "Param(alias='per_page', encoder=None) names no place in a request; ..."`.
- Trade-off: The exception class changes for anyone catching `NotImplementedError` (no caller in `src`, `tests` or `examples` does). No signature change. The message shows the marker, not the parameter name.
- Test:      In `tests/test_binding.py` (add `Param` and `operation` to the imports if missing):

        class BareClass(Namespace[dict]):
            @operation.get("/a")
            def get(self, size: Annotated[int, Param] = 1) -> dict: ...


        class BareInstance(Namespace[dict]):
            @operation.get("/a")
            def get(self, size: Annotated[int, Param(alias="per_page")] = 1) -> dict: ...


        @pytest.mark.parametrize("component", [BareClass, BareInstance])
        def test_a_bare_param_marker_is_refused(component):
            with pytest.raises(DefinitionError, match="names no place"):
                serve(component).c.get()

## params.base-02: `encoder` is documented as per item, but `Path` and `Header` pass it the whole value
- Verdict:   revised -- behaviour and docstring confirmed; low, since no caller passes a collection through a `Path` or `Header` encoder
- Final severity: low
- Correction: Severity only. One issue with params.path-E1. params.header-E1 edits another attribute of the same docstring.
- Owner: params.base-02
- Where:     `Param` docstring, `encoder`, lines 27-30; `docs/operations.md` lines 105-106
- Type:      contract
- Severity:  medium
- Problem:   The docstring says the encoder is "Applied to each item of a collection". That is true only for `Query`. `Path` (`operations/arguments.py` `encode_path`) and `Header` (`render_named(spec.wire, value, marker.render)`) call it once with the whole list. An SDK author who writes a per-item encoder such as `lambda v: f"s{v}"` on a list header sends the list's `repr` with an `s` in front, with no error. The guide says "a function from one value to its text", which has the same gap.
- Evidence:  An operation with `ids: Annotated[list[int], Path(encoder=enc)]`, `x_tags: Annotated[list[int], Header(encoder=enc)]` and `q: Annotated[list[int], Query(encoder=lambda v: seen.append(v) or f"q{v}")]`, where `enc` records its argument and returns `"-".join(map(str, v))`, called as `get(ids=[1, 2], x_tags=[3, 4], q=[5, 6])`:

        encoder received: [[1, 2], 5, 6, [3, 4]]
        sent: /x/1-2 {'x-tags': '3-4'} (('q', 'q5'), ('q', 'q6'))

    Taking the whole value is useful (it is how a list can be joined into one header), so the text is wrong, not the behaviour.
- Fix:       Docstring:

        Renders one value as text, where the default rendering is not
        what the API reads. `Query` applies it to each item of a
        collection or mapping; `Path` and `Header` give it the whole
        value. Ignored for a body, which a codec encodes.

    `docs/operations.md`:

        `Path`, `Query` and `Header` also take `encoder=`, a function from a value to
        its text, for an API that reads it differently. `Query` calls it once for each
        item of a list or mapping; `Path` and `Header` pass it the whole value:

    Applied in a copy; `tests` pass.
- Trade-off: Text only. No behaviour or public API change.
- Test:      A test that sends a list through `Header(encoder=",".join)` and `Query(encoder=...)` and checks both wire forms would pin what the text says.

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 0 | - | unmutated copy | `tests` | 1603 passed, 1 skipped | baseline |
| 1 | 48 | `wire_name` ignores `alias` | `tests` | caught (4 failed) | |
| 2 | 48 | alias used whenever not `None` (so `""` is kept) | `tests` | survived | An empty alias names no parameter, so no real declaration depends on either behaviour |
| 3 | 52 | `render` ignores `encoder` | `tests` | caught (1 failed) | |
| 4 | 54 | `render` uses `str` instead of `query_scalar` | `tests` | caught (12 failed) | |
| 5 | 53 | encoder gets `query_scalar(value)`, not the value | `tests` | caught (1 failed) | |
| 6 | 44 | bare `location` returns `Location.QUERY` | `tests` | survived | params.base-01; its test catches this (2 failed) |
| 7 | 18 | `frozen=False` | `tests` | does not import (`cannot inherit frozen dataclass from a non-frozen one`), not counted | the subclasses enforce it |
| 8 | 18 | `slots=False` | `tests` | survived | Memory only; no behaviour a caller relies on |
| 9 | 34 | `encoder` not keyword-only | `tests` | caught (public interface) | |
| 10 | 33 | `alias` default `""` | `tests` | caught (public interface) | |

## Considered and kept
- `location` is a property that raises, not an ABC or a class variable. It is a hook every subclass overrides, and the `style: ignore` says so. Only the error it raises is a problem (params.base-01).
- `self.alias or python_name` treats `""` as no alias. An empty wire name has no use.
- `render` passes `None` items of a `Query` collection to a custom encoder, while the default renderer refuses them. The encoder replaces the default rendering, and `Query` already drops a top-level `None` before calling it.
- An encoder's own exceptions are not wrapped. It is the SDK author's code, and its traceback is the useful one.
- `Path` does not call `render`: `encode_path` applies the encoder and `PathTemplate.render` then uses `query_scalar` through `encode_segment`, so the text matches.
- `encoder` on a `Body` marker does nothing. The docstring says so.

## Unproven
None.
