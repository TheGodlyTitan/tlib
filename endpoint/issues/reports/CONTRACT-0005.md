---
id: CONTRACT-0005
title: "`Body(FORM_MEDIA)` silently sends JSON"
type: contract
severity: medium
status: fixed
where: "src/endpoint/params/body.py:16"
symbol: "Body"
files:
  - "src/endpoint/params/body.py"
  - "tests/test_binding.py"
depends: []
after: []
known_as:
  - "HUNT-001/params.body-01"
question: "May `Body` refuse a wire name, so that `Body(\"application/json\")` is an error? Recommended: Yes. The alternative makes the first argument the media type, which changes the signature."
answer: "recommended"
note: ""
commits:
  - "422fc166bc15cd27ec0f63b22c4460079c791bb5"
duplicate_of: ""
---

## Problem

`Body` inherits `Param`'s fields, so its signature is `Body(alias=None, media_type='application/json', *, encoder=None)`. The first positional argument is `alias`, and a body never reads `alias`. So `Body(FORM_MEDIA)` or `Body("multipart/form-data")` type-checks, raises nothing, and sends JSON. `Body(alias="wrapper")` is ignored too. `Query("q")` and `Header("X-Name")` are normal positional uses, so writing `Body(FORM_MEDIA)` is a plausible mistake. The Stripe example declares three form bodies (`examples/stripe/client.py:110,118,137`), and written that way they would post JSON to Stripe.

## Evidence

Script, run on the snapshot:

    from __future__ import annotations
    from typing import Annotated
    from endpoint import Body, Client, Namespace, namespace, operation, FORM_MEDIA
    from endpoint.testing import MockTransport, Route

    class Items(Namespace):
        @operation.post("/a")
        def positional(self, data: Annotated[dict, Body(FORM_MEDIA)]) -> None: ...

        @operation.post("/b")
        def aliased(self, data: Annotated[dict, Body(alias="wrapper")]) -> None: ...

    class C(Client):
        HOST = "https://api.example.com"

        @namespace("/i")
        def items(self) -> Items: ...

    t = MockTransport([Route.json("POST", p, {}) for p in ("/i/a", "/i/b")])
    c = C(transport=t)
    for name in ("positional", "aliased"):
        getattr(c.items, name)({"a": 1})
        print(name, dict(t.last.headers), t.last.content)

Output:

    positional {'Content-Type': 'application/json'} b'{"a": 1}'
    aliased {'Content-Type': 'application/json'} b'{"a": 1}'

`check_wire_names` (`binding/resolve.py:252`) skips body specs, and `operations/arguments.py:94-96` reads only `media_type` from a body marker.

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/params/body.py:15-17`:

```python
@dataclass(frozen=True, slots=True)
class Body(Param):
    """Marks an argument as the request body.
```

`endpoint/src/endpoint/params/body.py:27-29`:

```python

    media_type: str = JSON_MEDIA

```

## Context

- **Callers:** `Body` is used at `endpoint/src/endpoint/binding/resolve.py:173`; `Response` is used at `endpoint/src/endpoint/auth/renewable.py:37`, `endpoint/src/endpoint/engine/attempts.py:110`, `endpoint/src/endpoint/engine/entries.py:15`, `endpoint/src/endpoint/engine/entries.py:27`, `endpoint/src/endpoint/engine/entries.py:37`, `endpoint/src/endpoint/engine/failures.py:32`, `endpoint/src/endpoint/engine/failures.py:53`, `endpoint/src/endpoint/engine/failures.py:58` and 45 more places. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_core.py`, `endpoint/tests/test_messages.py`, `endpoint/tests/test_execution.py`, `endpoint/tests/test_reliability.py`.

Legacy HUNT-001/params.body-01 · local/endpoint/hunts/001/findings.md:106 · local/endpoint/hunts/001/modules/params.body.md:6

`endpoint/src/endpoint/params/body.py:16`, `endpoint/src/endpoint/params/body.py:28`. `Body`, line 16 (the inherited `alias` field), line 28 (`media_type`)

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/params.body.md:5, trace.md:258. Raised medium, verdict confirmed, first check passed, changes src+test, side effect -. Converted scope is historical. Legacy commits 422fc16.

## Fix

Refuse a wire name on a body.

    from endpoint.errors import DefinitionError
    ...
        media_type: str = JSON_MEDIA

        def __post_init__(self) -> None:
            if self.alias is not None:
                raise DefinitionError(
                    f"a body has no wire name, but Body was given {self.alias!r}; "
                    f"pass the format as Body(media_type=...)",
                )

Tested alone: full `tests` 1603 passed, 1 skipped; `ruff check src` clean; `mypy src` clean; `check_style` and `check_typing` clean on the file. The script above then raises `DefinitionError` with that message on 3.12 and 3.14.

**Trade-offs and behavior changes:**

Code that passes an alias to `Body` now fails, including code that works today by accident (`Body(alias="x")` or `Body("application/json")`, which send JSON). Nothing in `src`, `tests` or `examples` does this (grep for `Body(`). The signature and `tests/public_interface.txt` do not change. With late annotations the error appears on the first call (or in `check_operations`); without them it appears when the class is defined. It runs only when a marker is built, not on each request. Making the positional argument mean `media_type` instead was not chosen: it would reorder an inherited field and change the public signature.

## Test

In `tests/test_binding.py`:

    def test_a_body_refuses_a_wire_name():
        with pytest.raises(DefinitionError, match="no wire name"):
            Body(FORM_MEDIA)

## Verified

confirmed -- `Body(FORM_MEDIA)` sends JSON on 3.12 and 3.14; the Stripe example declares form bodies; the fix raises and the suite passes
