---
id: CONTRACT-0053
title: "`encoder` is documented as per item, but `Path` and `Header` pass it the whole value"
type: contract
severity: low
status: fixed
where: "src/endpoint/params/base.py:27-30"
symbol: "Param"
files:
  - "src/endpoint/params/base.py"
  - "docs/operations.md"
depends: []
after: []
known_as:
  - "HUNT-001/params.base-02"
question: ""
answer: ""
note: ""
commits:
  - "3d83d098d06b12b6c84e633d767c55f5f3a401df"
duplicate_of: ""
---

## Problem

The docstring says the encoder is "Applied to each item of a collection". That is true only for `Query`. `Path` (`operations/arguments.py` `encode_path`) and `Header` (`render_named(spec.wire, value, marker.render)`) call it once with the whole list. An SDK author who writes a per-item encoder such as `lambda v: f"s{v}"` on a list header sends the list's `repr` with an `s` in front, with no error. The guide says "a function from one value to its text", which has the same gap.

## Evidence

An operation with `ids: Annotated[list[int], Path(encoder=enc)]`, `x_tags: Annotated[list[int], Header(encoder=enc)]` and `q: Annotated[list[int], Query(encoder=lambda v: seen.append(v) or f"q{v}")]`, where `enc` records its argument and returns `"-".join(map(str, v))`, called as `get(ids=[1, 2], x_tags=[3, 4], q=[5, 6])`:

      encoder received: [[1, 2], 5, 6, [3, 4]]
      sent: /x/1-2 {'x-tags': '3-4'} (('q', 'q5'), ('q', 'q6'))

  Taking the whole value is useful (it is how a list can be joined into one header), so the text is wrong, not the behaviour.

## Cause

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

## Context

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

Legacy HUNT-001/params.base-02 · local/endpoint/hunts/001/findings.md:337 · local/endpoint/hunts/001/modules/params.base.md:158

`endpoint/src/endpoint/params/base.py:27-30`, `endpoint/docs/operations.md:105-106`. `Param` docstring, `encoder`, lines 27-30; `docs/operations.md` lines 105-106

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/params.base.md:67, trace.md:256. Raised medium, verdict revised, first check passed, changes src+test+docs, side effect -. Converted scope is historical. Legacy commits 3d83d09.

## Fix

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

## Test

A test that sends a list through `Header(encoder=",".join)` and `Query(encoder=...)` and checks both wire forms would pin what the text says.

## Verified

revised -- behaviour and docstring confirmed; low, since no caller passes a collection through a `Path` or `Header` encoder Severity was medium when first reported.
