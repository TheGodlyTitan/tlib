# Module: params.body

- Stage: verified
- File: endpoint/src/endpoint/params/body.py

## params.body-01: `Body(FORM_MEDIA)` silently sends JSON

- Severity: medium
- Type: contract
- Where: `endpoint/src/endpoint/params/body.py:16`, `endpoint/src/endpoint/params/body.py:28`. `Body`, line 16 (the inherited `alias` field), line 28 (`media_type`)
- Files: `endpoint/src/endpoint/params/body.py`, `endpoint/tests/test_binding.py`
- Depends: none
- Status: open
- Question: May `Body` refuse a wire name, so that `Body("application/json")` is an error? Recommended: Yes. The alternative makes the first argument the media type, which changes the signature.
- Note: none

### Problem

`Body` inherits `Param`'s fields, so its signature is `Body(alias=None, media_type='application/json', *, encoder=None)`. The first positional argument is `alias`, and a body never reads `alias`. So `Body(FORM_MEDIA)` or `Body("multipart/form-data")` type-checks, raises nothing, and sends JSON. `Body(alias="wrapper")` is ignored too. `Query("q")` and `Header("X-Name")` are normal positional uses, so writing `Body(FORM_MEDIA)` is a plausible mistake. The Stripe example declares three form bodies (`examples/stripe/client.py:110,118,137`), and written that way they would post JSON to Stripe.

### Evidence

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

### Cause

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

### Context

- **Callers:** `Body` is used at `endpoint/src/endpoint/binding/resolve.py:173`; `Response` is used at `endpoint/src/endpoint/auth/renewable.py:37`, `endpoint/src/endpoint/engine/attempts.py:110`, `endpoint/src/endpoint/engine/entries.py:15`, `endpoint/src/endpoint/engine/entries.py:27`, `endpoint/src/endpoint/engine/entries.py:37`, `endpoint/src/endpoint/engine/failures.py:32`, `endpoint/src/endpoint/engine/failures.py:53`, `endpoint/src/endpoint/engine/failures.py:58` and 45 more places. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_core.py`, `endpoint/tests/test_messages.py`, `endpoint/tests/test_execution.py`, `endpoint/tests/test_reliability.py`.

### Fix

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

### Test

In `tests/test_binding.py`:

    def test_a_body_refuses_a_wire_name():
        with pytest.raises(DefinitionError, match="no wire name"):
            Body(FORM_MEDIA)

### Verified

confirmed -- `Body(FORM_MEDIA)` sends JSON on 3.12 and 3.14; the Stripe example declares form bodies; the fix raises and the suite passes

## params.body-02: Docstring says multipart sends the value "as files"

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/params/body.py:23`. `Body` docstring, line 23
- Files: `endpoint/src/endpoint/params/body.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`multipart/form-data` does not send everything as files. Text and numbers go as plain fields (`engine/parts.py:23-26`). `docs/operations.md:103` says "files and fields". A reader of the docstring could expect a text value to arrive as an upload.

### Evidence

A `Body(media_type="multipart/form-data")` given `{"name": "x", "n": 2, "f": b"z"}` produced these parts:

    (('name', (None, 'x')), ('n', (None, '2')), ('f', b'z'))

`(None, ...)` is a part with no filename, which is a plain field.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/params/body.py:22-24`:

```python
        The ``Content-Type`` to send. The default encodes the value as
        JSON; ``multipart/form-data`` sends it as files; any type with a
        registered codec goes through that. A `bytes` value is sent as
```

### Context

- **Callers:** `Body` is used at `endpoint/src/endpoint/binding/resolve.py:173`. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_generics.py`, `endpoint/tests/test_binding.py`, `endpoint/tests/test_core.py`, `endpoint/tests/test_client.py`.

### Fix

Replace lines 22-25 of the docstring text:

        The ``Content-Type`` to send. The default encodes the value as
        JSON; ``multipart/form-data`` sends it as parts, which are files
        or plain fields; any type with a registered codec goes through
        that. A `bytes` value is sent as it is under every type but
        multipart.

Tested alone: full `tests` 1603 passed, 1 skipped; ruff and mypy clean; `lint_docs` clean.

**Trade-offs and behavior changes:**

None. It is docstring text only; checked with the full suite, including the public interface test.

### Test

None needed; the behaviour is already tested.

### Verified

confirmed -- a text field and a number go as parts with no filename, so `as files` is wrong

## Considered

- `encoder` is also inherited and ignored by a body. `Param`'s docstring (`params/base.py`) says so, and it is keyword-only, so it cannot be passed by accident.
- "A `bytes` value is sent as it is" does not cover `bytearray` or `memoryview`. With the default type they raise `RequestEncodingError: cannot serialise bytearray as JSON`. The docstring and `docs/operations.md` name `bytes` only, and the failure is loud.
- `operations/arguments.py:96` reads `getattr(marker, "media_type", media)` instead of relying on the type. A marker with location `BODY` that is not a `Body` is not a public path, and the default is harmless.
- `media_type` is not validated. A type no codec writes raises `RequestEncodingError` that names it (`engine/bodies.py`).
- `elsewhere.md` had no entry for `params.body`.

Every mutation tried is in `../original/modules/params.body.md`.

## Minor

- none

## Unproven

- none
