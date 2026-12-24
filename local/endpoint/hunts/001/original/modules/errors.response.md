# errors.response
Verdict: minor changes
Verified: 2026-12-23, 1 confirmed, 0 revised, 0 rejected

## errors.response-01: `ResponseValidationError` docstring leaves out `unwrap` failures
- Verdict:   confirmed -- `unwrap` failing gives `ResponseValidationError` with a `KeyError` as its cause, on 3.12 and 3.14; only text changes
- Final severity: low
- Where:     `ResponseValidationError` docstring, lines 22 to 26
- Type:      contract
- Severity:  low
- Problem:   The docstring says the body "did not satisfy the operation's response model" and that the class wraps "whatever the model adapter raised". It is also raised when the operation's `unwrap` fails. Then `__cause__` is what `unwrap` raised, such as `KeyError` or `IndexError`, not an adapter error. A caller who reads the class docstring and inspects `__cause__` as a Pydantic or msgspec error is misled. Rated low, not medium, because `docs/operations.md` line 204 to 206 states the behaviour.
- Evidence:  `operations/base.py`, `BaseOperation.open_result`, raises `ResponseValidationError(...) from exc` around `self.unwrap(decoded)`. `tests/test_unwrap.py` line 167 to 169 asserts the cause is `IndexError`. The `unwrap` feature came in commit e764a0c; this docstring has not changed since the package split (859d4a7). Script, run on 3.12 and 3.14:

      from operator import itemgetter
      from endpoint import Client, Namespace, namespace, operation, ResponseValidationError
      from endpoint.testing import MockTransport, Route

      class Items(Namespace[dict]):
          PATH = "/items"
          @operation.get("/", response=dict, unwrap=itemgetter("data"))
          def one(self) -> dict: ...

      class Api(Client):
          HOST = "https://api.test"
          @namespace()
          def items(self) -> Items: ...

      api = Api(transport=MockTransport([Route.json("GET", "/items", {"other": 1})]))
      try:
          api.items.one()
      except ResponseValidationError as exc:
          print(exc)
          print("cause:", repr(exc.__cause__))

  Output:

      'Items.one' could not unwrap its response: KeyError
      cause: KeyError('data')

- Fix:       Docstring only. Keep the first line, so `docs/reference.md` needs no change.

      """A decoded body did not satisfy the operation's response model.

      Also raised when the operation's `unwrap` could not read the model.
      What the adapter or `unwrap` raised stays available as `__cause__`.
      """

  Tried in a scratch copy: `tests` gives 1603 passed, 1 skipped, and `ruff check src` passes.
- Trade-off: None. No behaviour or public signature changes.
- Test:      The behaviour is already covered by `tests/test_unwrap.py` line 167 to 169. No new test is needed for wording.

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| M1 | 13 | `ResponseError(Exception)` instead of `EndpointError` | full `tests` | caught (1 failed: `test_public_interface`) | |
| M2 | 17 | `ResponseDecodingError(EndpointError)` | full `tests` | caught (1 failed: `test_public_interface`) | |
| M3 | 21 | `ResponseValidationError(EndpointError)` | full `tests` | caught (1 failed: `test_public_interface`) | |
| M4 | 21 | `ResponseValidationError(ResponseDecodingError)` | full `tests` | caught (1 failed: `test_public_interface`) | |
| M5 | 17 | `ResponseDecodingError(ResponseError, ValueError)` | full `tests` | caught (1 failed: `test_public_interface`) | |
| M6 | 9 | Remove `"ResponseError"` from this module's `__all__` | full `tests` | survived (1603 passed, 1 skipped) | Does not matter. `errors/__init__.py` imports the name explicitly and has its own `__all__`, so no caller sees a difference |
| M7 | 26 | `ResponseValidationError.__init__` drops the message | full `tests` | caught (19 failed) | |

The unmutated copy passed first: 1603 passed, 1 skipped.

## Considered and kept
- `ResponseDecodingError` says "not valid for its declared media type", and is also raised for a wrong `Content-Type`, a bad or unknown charset, and a refused XML document type. Each is a body that cannot be read as what was declared. `docs/guides/errors.md` names both cases.
- `ResponseDecodingError` from a wrong `Content-Type`, a refused document type or extra CSV cells has no `__cause__`. Endpoint finds these itself, so there is nothing to wrap. The class docstring promises no cause.
- "Wraps whatever the model adapter raised": every `ResponseValidationError` raised by the three shipped adapters uses `from exc`, so the promise holds for them.
- Three classes in one module, against the one-class preference. The recorded decision is that errors stay grouped by what failed, because most are only a docstring.
- None of the classes defines `__init__` or `__reduce__`. They copy and pickle with their message, so I-009 does not apply here. The script above, with a `pickle` round trip and `copy.copy` added, showed this.
- No entry in `elsewhere.md` is about this module.

## Unproven
None.
