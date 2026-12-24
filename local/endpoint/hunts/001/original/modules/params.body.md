# params.body
Verdict: minor changes
Verified: 2026-12-23, 2 confirmed, 0 revised, 0 rejected

## params.body-01: `Body(FORM_MEDIA)` silently sends JSON
- Verdict:   confirmed -- `Body(FORM_MEDIA)` sends JSON on 3.12 and 3.14; the Stripe example declares form bodies; the fix raises and the suite passes
- Final severity: medium
- Decision: Refuse a wire name on `Body` (breaks `Body(alias=...)` and `Body("application/json")`, which send JSON today), or make the first positional argument the media type (changes the public signature)?
- Where:     `Body`, line 16 (the inherited `alias` field), line 28 (`media_type`)
- Type:      contract
- Severity:  medium
- Problem:   `Body` inherits `Param`'s fields, so its signature is `Body(alias=None, media_type='application/json', *, encoder=None)`. The first positional argument is `alias`, and a body never reads `alias`. So `Body(FORM_MEDIA)` or `Body("multipart/form-data")` type-checks, raises nothing, and sends JSON. `Body(alias="wrapper")` is ignored too. `Query("q")` and `Header("X-Name")` are normal positional uses, so writing `Body(FORM_MEDIA)` is a plausible mistake. The Stripe example declares three form bodies (`examples/stripe/client.py:110,118,137`), and written that way they would post JSON to Stripe.
- Evidence:  Script, run on the snapshot:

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
- Fix:       Refuse a wire name on a body.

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
- Trade-off: Code that passes an alias to `Body` now fails, including code that works today by accident (`Body(alias="x")` or `Body("application/json")`, which send JSON). Nothing in `src`, `tests` or `examples` does this (grep for `Body(`). The signature and `tests/public_interface.txt` do not change. With late annotations the error appears on the first call (or in `check_operations`); without them it appears when the class is defined. It runs only when a marker is built, not on each request. Making the positional argument mean `media_type` instead was not chosen: it would reorder an inherited field and change the public signature.
- Test:      In `tests/test_binding.py`:

      def test_a_body_refuses_a_wire_name():
          with pytest.raises(DefinitionError, match="no wire name"):
              Body(FORM_MEDIA)

## params.body-02: Docstring says multipart sends the value "as files"
- Verdict:   confirmed -- a text field and a number go as parts with no filename, so `as files` is wrong
- Final severity: low
- Where:     `Body` docstring, line 23
- Type:      contract
- Severity:  low
- Problem:   `multipart/form-data` does not send everything as files. Text and numbers go as plain fields (`engine/parts.py:23-26`). `docs/operations.md:103` says "files and fields". A reader of the docstring could expect a text value to arrive as an upload.
- Evidence:  A `Body(media_type="multipart/form-data")` given `{"name": "x", "n": 2, "f": b"z"}` produced these parts:

      (('name', (None, 'x')), ('n', (None, '2')), ('f', b'z'))

  `(None, ...)` is a part with no filename, which is a plain field.
- Fix:       Replace lines 22-25 of the docstring text:

          The ``Content-Type`` to send. The default encodes the value as
          JSON; ``multipart/form-data`` sends it as parts, which are files
          or plain fields; any type with a registered codec goes through
          that. A `bytes` value is sent as it is under every type but
          multipart.

  Tested alone: full `tests` 1603 passed, 1 skipped; ruff and mypy clean; `lint_docs` clean.
- Trade-off: None. It is docstring text only; checked with the full suite, including the public interface test.
- Test:      None needed; the behaviour is already tested.

## Elsewhere
None.

## Mutations
Unmutated copy: 1603 passed, 1 skipped. Each row ran the full `tests` folder with `-x` against a copy.

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 28 | default `media_type` = `application/problem+json` | tests | caught (`test_public_interface`) | |
| 2 | 28 | default `media_type` = `application/octet-stream` | tests | caught (`test_execution`) | |
| 3 | 28 | default `media_type` = form-urlencoded | tests | caught (`test_pages`) | |
| 4 | 28 | `media_type` made keyword-only | tests | caught (`test_public_interface`) | |
| 5 | 32 | `location` returns `QUERY` | tests | caught (`test_binding`) | |
| 6 | 32 | `location` returns `HEADER` | tests | caught (`test_reliability`) | |
| 7 | 32 | `location` returns `PATH` | tests | caught (`test_formats`) | |
| 8 | 15 | `frozen=False` | tests | did not import (pytest exit 4); does not count | Python refuses a non-frozen dataclass under a frozen one |
| 9 | 15 | `slots=False` | tests | survived | Does not matter: it only gives the marker a `__dict__`. Frozen still blocks assignment |

## Considered and kept
- `encoder` is also inherited and ignored by a body. `Param`'s docstring (`params/base.py`) says so, and it is keyword-only, so it cannot be passed by accident.
- "A `bytes` value is sent as it is" does not cover `bytearray` or `memoryview`. With the default type they raise `RequestEncodingError: cannot serialise bytearray as JSON`. The docstring and `docs/operations.md` name `bytes` only, and the failure is loud.
- `operations/arguments.py:96` reads `getattr(marker, "media_type", media)` instead of relying on the type. A marker with location `BODY` that is not a `Body` is not a public path, and the default is harmless.
- `media_type` is not validated. A type no codec writes raises `RequestEncodingError` that names it (`engine/bodies.py`).
- `elsewhere.md` had no entry for `params.body`.

## Unproven
None.
