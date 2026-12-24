# Module: params.base

- Stage: verified
- File: endpoint/src/endpoint/params/base.py

## params.base-01: A bare `Param` marker fails with an empty `NotImplementedError`

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/params/base.py:36-44`. `Param.location`, lines 36-44
- Files: `endpoint/src/endpoint/params/base.py`, `endpoint/tests/test_binding.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`Param` is a public name. An SDK author may write `Annotated[int, Param(alias="per_page")]` (rename only, let the place be inferred) or `Annotated[int, Param]`. The binder accepts it as a marker (`binding/resolve.py` `member_marker`), then `location` raises `NotImplementedError` with no text. It names no marker, parameter or operation. The class and client are built fine; the error comes from the first call. `check_operations`, which documents `DefinitionError`, raises the same empty error.

### Evidence

Script, same output on 3.12 and 3.14:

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

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 6 | 44 | bare `location` returns `Location.QUERY` | `tests` | survived | params.base-01; its test catches this (2 failed) |

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/params/base.py:35-45`:

```python

    @property
    def location(self) -> Location:
        """Return the request component this marker targets.

        Every concrete marker overrides this; the base raises because a
        bare `Param` names no destination.
        """
        # style: ignore[property-io] -- an abstract hook, not I/O
        raise NotImplementedError

```

### Context

- **Callers:** `Param` is used at `endpoint/src/endpoint/binding/argument.py:40`, `endpoint/src/endpoint/binding/resolve.py:134`, `endpoint/src/endpoint/binding/resolve.py:201`, `endpoint/src/endpoint/binding/resolve.py:225`, `endpoint/src/endpoint/binding/resolve.py:231`, `endpoint/src/endpoint/binding/resolve.py:233`, `endpoint/src/endpoint/params/body.py:16`, `endpoint/src/endpoint/params/header.py:14` and 2 more places. Found by searching for the name.
- **Same fault elsewhere:** also reported as params.location-E1, below.

**params.location-E1, seen from `params.location`: A bare `Param()` marker raises an empty `NotImplementedError`**

`Param` is public and documented as "Base marker describing where one argument goes and under what name". An SDK author who writes `Annotated[str, Param()]`, for example to set only `alias`, gets a `NotImplementedError` with no message from `Param.location`. It is not an Endpoint error, and it names neither the operation nor the argument. The class is defined without complaint. The error appears at `check_operations` or at the first call.

Verdict: confirmed -- reproduced; the same issue as params.base-01

Script, same output on Python 3.12 and 3.14:
```python
from typing import Annotated
from endpoint import Client, Namespace, Param, namespace, operation
from endpoint.testing import MockTransport, check_operations

class N(Namespace):
    @operation.get("/a")
    def a(self, q: Annotated[str, Param()]) -> dict: ...

class C(Client):
    HOST = "https://api.test"
    @namespace(path="/n")
    def n(self) -> N: ...

c = C(transport=MockTransport([]))
for label, fn in (("check_operations", lambda: check_operations(c)), ("call", lambda: c.n.a("x"))):
    try:
        print(label, "->", fn())
    except BaseException as e:
        print(label, "->", type(e).__name__, repr(e))
```
```
check_operations -> NotImplementedError NotImplementedError()
call -> NotImplementedError NotImplementedError()
```

### Fix

**The verifier's correction. It wins over the first proposal below:**

Severity only; the fix passes the suite, mypy and pyright, and the script then gets `DefinitionError`. One issue with params.location-E1 (this fault).

**First proposal:**

Raise the library's declaration error with a message (the params layer may import `errors`):

      from endpoint.errors import DefinitionError
      ...
          raise DefinitionError(
              f"{self!r} names no place in a request; mark the argument with "
              f"Path, Query, Header or Body",
          )

  Tried in a copy: `tests` pass on 3.12 and 3.14, `examples` pass, ruff, mypy and pyright (`src/endpoint/params`) are clean. The script then prints `DefinitionError "Param(alias='per_page', encoder=None) names no place in a request; ..."`.

**Trade-offs and behavior changes:**

The exception class changes for anyone catching `NotImplementedError` (no caller in `src`, `tests` or `examples` does). No signature change. The message shows the marker, not the parameter name.

### Test

In `tests/test_binding.py` (add `Param` and `operation` to the imports if missing):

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

### Verified

revised -- reproduced on 3.12 and 3.14; low, not medium, since it fails loudly at the first call and no example or guide writes a bare `Param` Severity was medium when first reported.

## params.base-02: `encoder` is documented as per item, but `Path` and `Header` pass it the whole value

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/params/base.py:27-30`, `endpoint/docs/operations.md:105-106`. `Param` docstring, `encoder`, lines 27-30; `docs/operations.md` lines 105-106
- Files: `endpoint/src/endpoint/params/base.py`, `endpoint/docs/operations.md`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The docstring says the encoder is "Applied to each item of a collection". That is true only for `Query`. `Path` (`operations/arguments.py` `encode_path`) and `Header` (`render_named(spec.wire, value, marker.render)`) call it once with the whole list. An SDK author who writes a per-item encoder such as `lambda v: f"s{v}"` on a list header sends the list's `repr` with an `s` in front, with no error. The guide says "a function from one value to its text", which has the same gap.

### Evidence

An operation with `ids: Annotated[list[int], Path(encoder=enc)]`, `x_tags: Annotated[list[int], Header(encoder=enc)]` and `q: Annotated[list[int], Query(encoder=lambda v: seen.append(v) or f"q{v}")]`, where `enc` records its argument and returns `"-".join(map(str, v))`, called as `get(ids=[1, 2], x_tags=[3, 4], q=[5, 6])`:

      encoder received: [[1, 2], 5, 6, [3, 4]]
      sent: /x/1-2 {'x-tags': '3-4'} (('q', 'q5'), ('q', 'q6'))

  Taking the whole value is useful (it is how a list can be joined into one header), so the text is wrong, not the behaviour.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/params/base.py:26-31`:

```python
        `None` uses the parameter name unchanged.
    encoder : `Callable[[Any], str]` | `None`
        Renders one value as text, where the default rendering is not
        what the API reads. Applied to each item of a collection.
        Ignored for a body, which a codec encodes.
    """
```

### Context

- **Callers:** `Param` is used at `endpoint/src/endpoint/binding/argument.py:40`, `endpoint/src/endpoint/binding/resolve.py:134`, `endpoint/src/endpoint/binding/resolve.py:201`, `endpoint/src/endpoint/binding/resolve.py:225`, `endpoint/src/endpoint/binding/resolve.py:231`, `endpoint/src/endpoint/binding/resolve.py:233`, `endpoint/src/endpoint/params/body.py:16`, `endpoint/src/endpoint/params/header.py:14` and 2 more places. Found by searching for the name.
- **Same fault elsewhere:** also reported as params.path-E1, below.
- **Related findings:** params.base-03.

**params.path-E1, seen from `params.path`: `Param.encoder` docstring says it applies to each item, but a path or header encoder gets the whole collection**

`Param` says of `encoder`: "Applied to each item of a collection." This is true for `Query` only. A `Path` or `Header` encoder receives the list itself. An SDK author who trusts the docstring writes a per-item function, and it gets a list. With `f"{v:.4f}"` that raises `TypeError`; with `f"<{v}>"` the list's Python text is sent. The behaviour may be useful (an encoder can join a list), so fix the docstring, not the code.

Verdict: confirmed -- encoder calls rerun on 3.12 and 3.14; the same issue as params.base-02

`operations/arguments.py` `encode_path` calls `spec.marker.encoder(value)` once on the whole value. Headers call `render_named(spec.wire, value, marker.render)` once. Script, run with `PYTHONPATH=snapshot/src`:
```python
from typing import Annotated, Any
from endpoint import Client, Header, Namespace, Path, Query, Response, namespace, operation
from endpoint.testing import MockTransport

seen = []
def enc(v):
    seen.append(v)
    return f"<{v}>"

class Items(Namespace[dict]):
    @operation.get("/{p}")
    def get(self, p: Annotated[Any, Path(encoder=enc)],
            q: Annotated[Any, Query(encoder=enc)] = None,
            h: Annotated[Any, Header(encoder=enc)] = None) -> dict: ...

class Api(Client):
    HOST = "https://x.test"
    @namespace("/i")
    def c(self) -> Items: ...

api = Api(transport=MockTransport(fallback=lambda request: Response(
    200, {"content-type": "application/json"}, b"{}", request)))
for kw in ({"p": [1, 2]}, {"p": 1, "q": [1, 2]}, {"p": 1, "h": [1, 2]}):
    seen.clear()
    api.c.get(**kw)
    print(kw, "encoder saw", seen)
```
Output:
```
{'p': [1, 2]} encoder saw [[1, 2]]
{'p': 1, 'q': [1, 2]} encoder saw [1, 1, 2]
{'p': 1, 'h': [1, 2]} encoder saw [1, [1, 2]]
```
(In the second and third lines the first `1` is the path value.) The fix is one sentence in `params/base.py`: "Applied to each item of a query collection; a path or header encoder receives the whole value."

### Fix

**The verifier's correction. It wins over the first proposal below:**

Severity only. One issue with params.path-E1 (this fault). params.base-03 edits another attribute of the same docstring.

**First proposal:**

Docstring:

      Renders one value as text, where the default rendering is not
      what the API reads. `Query` applies it to each item of a
      collection or mapping; `Path` and `Header` give it the whole
      value. Ignored for a body, which a codec encodes.

  `docs/operations.md`:

      `Path`, `Query` and `Header` also take `encoder=`, a function from a value to
      its text, for an API that reads it differently. `Query` calls it once for each
      item of a list or mapping; `Path` and `Header` pass it the whole value:

  Applied in a copy; `tests` pass.

**Trade-offs and behavior changes:**

Text only. No behaviour or public API change.

### Test

A test that sends a list through `Header(encoder=",".join)` and `Query(encoder=...)` and checks both wire forms would pin what the text says.

### Verified

revised -- behaviour and docstring confirmed; low, since no caller passes a collection through a `Path` or `Header` encoder Severity was medium when first reported.

## params.base-03: `Param.alias` docstring is false for `Header`

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/params/base.py:19-54`. `Param` docstring
- Files: `endpoint/src/endpoint/params/base.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`Param` documents `alias` as "`None` uses the parameter name unchanged." `Header` inherits the attribute but changes underscores to hyphens. `Header`'s own docstring ("Marks an argument as a request header.") does not say so. A reader of `help(Header)` and its base would expect `if_match` to be sent as `if_match`. Only the `wire_name` method docstring and `docs/operations.md` give the real rule.

### Evidence

Script run against the snapshot:
```python
from endpoint import Header, Param
print(Param.__doc__.split("alias : ")[1].split("encoder")[0].strip())
print("Header().wire_name('if_match') ->", Header().wire_name("if_match"))
print("Header.__doc__ ->", Header.__doc__)
```
```
`str` | `None`
    The wire name, where it differs from the Python parameter name.
    `None` uses the parameter name unchanged.
Header().wire_name('if_match') -> if-match
Header.__doc__ -> Marks an argument as a request header.
```
One possible wording in `params/base.py`: "`None` uses the parameter name; `Header` sends its underscores as hyphens."

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/params/base.py:18-54`:

```python
@dataclass(frozen=True, slots=True)
class Param:
    """Base marker describing where one argument goes and under what name.

    Attributes
    ----------
    alias : `str` | `None`
        The wire name, where it differs from the Python parameter name.
        `None` uses the parameter name unchanged.
    encoder : `Callable[[Any], str]` | `None`
        Renders one value as text, where the default rendering is not
        what the API reads. Applied to each item of a collection.
        Ignored for a body, which a codec encodes.
    """

    alias:   str | None                  = None
    encoder: Callable[[Any], str] | None = field(default=None, kw_only=True)

    @property
    def location(self) -> Location:
        """Return the request component this marker targets.

        Every concrete marker overrides this; the base raises because a
        bare `Param` names no destination.
        """
        # style: ignore[property-io] -- an abstract hook, not I/O
        raise NotImplementedError

    def wire_name(self, python_name: str) -> str:
        """Return the name to send `python_name` under."""
        return self.alias or python_name

    def render(self, value: object) -> str:
        """Return one scalar as the text this marker sends."""
        if self.encoder is not None:
            return self.encoder(value)
        return query_scalar(value)
```

### Context

- **Callers:** `Param` is used at `endpoint/src/endpoint/binding/argument.py:40`, `endpoint/src/endpoint/binding/resolve.py:134`, `endpoint/src/endpoint/binding/resolve.py:201`, `endpoint/src/endpoint/binding/resolve.py:225`, `endpoint/src/endpoint/binding/resolve.py:231`, `endpoint/src/endpoint/binding/resolve.py:233`, `endpoint/src/endpoint/params/body.py:16`, `endpoint/src/endpoint/params/header.py:14` and 2 more places. Found by searching for the name.

### Fix

**The verifier's correction. It wins over the first proposal:**

In `params/base.py`, under `alias`: "`None` uses the parameter name; `Header` sends its underscores as hyphens." Applied with the batch; the suite passes.

### Test

See the correction or evidence above for the test, if one was written.

### Verified

confirmed -- `help(Param)` says the name is unchanged and `Header` changes it; no params.base finding covers this

First reported as params.header-E1, from `params.header`.

## Considered

- `location` is a property that raises, not an ABC or a class variable. It is a hook every subclass overrides, and the `style: ignore` says so. Only the error it raises is a problem (params.base-01).
- `self.alias or python_name` treats `""` as no alias. An empty wire name has no use.
- `render` passes `None` items of a `Query` collection to a custom encoder, while the default renderer refuses them. The encoder replaces the default rendering, and `Query` already drops a top-level `None` before calling it.
- An encoder's own exceptions are not wrapped. It is the SDK author's code, and its traceback is the useful one.
- `Path` does not call `render`: `encode_path` applies the encoder and `PathTemplate.render` then uses `query_scalar` through `encode_segment`, so the text matches.
- `encoder` on a `Body` marker does nothing. The docstring says so.

Every mutation tried is in `../original/modules/params.base.md`.

## Minor

- none

## Unproven

- none
