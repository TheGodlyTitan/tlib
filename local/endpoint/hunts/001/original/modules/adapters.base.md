# adapters.base
Verdict: sound
Verified: 2026-12-23, 1 confirmed, 1 revised, 0 rejected

None.

## Elsewhere
### adapters.base-E1: A NaN or infinite float is sent as invalid JSON, or silently as null
- Verdict:   revised -- reproduced for all adapters on 3.12 and 3.14; severity settled
- Final severity: low
- Correction: Low for every adapter (adapters.pydantic-05, adapters.msgspec-04, adapters.stdlib-01, adapters.dictionary-01, adapters.base-E1): brief.md gives medium or high only with a real caller, an example client or a named API, and no example sends a float in a JSON body; NaN also needs a caller whose own computation already failed. msgspec writing null is the only silent form and is still low. One policy for all: refuse, as `ResponseAdapter.encode` already documents.
- Owner: adapters.pydantic-05, adapters.msgspec-04, adapters.stdlib-01, adapters.dictionary-01
- Decision: Refuse NaN and infinity in every adapter? This breaks a server that accepts the bare words, and costs msgspec encode time (adapters.msgspec-04).
- Module:    adapters.stdlib (`adapters.dictionary`, `adapters.pydantic` and `adapters.msgspec` behave alike)
- Severity:  medium
- Problem:   `ResponseAdapter.encode` says it raises `RequestEncodingError` if the value holds something JSON cannot carry. JSON has no NaN or Infinity (RFC 8259, section 6). The stdlib, dictionary and Pydantic adapters write the bare words `NaN` and `Infinity`, so the server gets a body that is not JSON. The msgspec adapter writes `null`, so a computed value is changed with no error. Any caller who sends a computed float meets this. `AdapterRegistry` passes it through.
- Evidence:  run with `PYTHONPATH=snapshot/src`, same output on 3.12 and 3.14 for the adapter calls (the client script was run on 3.14):
  ```python
  from endpoint import Client, StdlibAdapter, MsgspecAdapter
  from endpoint.testing import MockTransport, Route

  class Api(Client):
      HOST = "https://api.example.com"

  for kind in (StdlibAdapter, MsgspecAdapter):
      t = MockTransport([Route.json("POST", "/x", {})])
      Api(transport=t, adapter=kind()).request("POST", "/x", dict, body={"price": float("nan")})
      print(kind.__name__, t.last.content)
  ```
  ```
  StdlibAdapter b'{"price": NaN}'
  MsgspecAdapter b'{"price":null}'
  ```
  `DictAdapter().encode({"x": float("inf")})`, `PydanticAdapter()` and `AdapterRegistry()` give `b'{"x": Infinity}'`. A likely fix for the three `json.dumps` calls is `allow_nan=False`, since their `except ValueError` already raises `RequestEncodingError` (not tested here). msgspec needs its own check or a documented exception.

### adapters.base-E2: A very deeply nested request body raises a bare `RecursionError`
- Verdict:   confirmed -- reproduced on 3.12 and 3.14 for stdlib, dictionary and Pydantic; msgspec already maps it
- Final severity: low
- Owner: adapters.pydantic-06, adapters.stdlib-02, adapters.dictionary-02
- Module:    adapters.stdlib (`adapters.dictionary` and `adapters.pydantic` catch the same pair)
- Severity:  low
- Problem:   `encode` in these three adapters catches `TypeError` and `ValueError` only. A deeply nested value raises `RecursionError`, not `RequestEncodingError`. `MsgspecAdapter.encode` already catches it. This is the request side; errors.request-E2 is the response side.
- Evidence:  run on 3.12 and 3.14:
  ```python
  from endpoint import StdlibAdapter
  deep = []
  for _ in range(100000): deep = [deep]
  StdlibAdapter().encode(deep)   # RecursionError
  ```
  `Client.request(..., body=deep)` also ends in `RecursionError` (3.14). `DictAdapter`, `PydanticAdapter` and `AdapterRegistry` do the same; `MsgspecAdapter` raises `RequestEncodingError`.

## Mutations
Each was applied alone to `adapters/base.py` in a full copy, then the whole `tests` folder was run on 3.14. Unmutated copy: 1603 passed, 1 skipped.

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 8 | Control: `raise RuntimeError` on import | tests | run failed to import | Proves the copy is the code under test |
| 2 | 13 | Remove `@runtime_checkable` | tests | survived | No code, doc or example calls `isinstance` with `ResponseAdapter`; `check_adapter` uses `callable(getattr(...))`. Nothing promised depends on it |
| 3 | 14 | Drop the `Protocol` base only | tests | does not import (`TypeError` from the decorator) | Not counted; see 4 |
| 4 | 13-14 | Drop both the decorator and the `Protocol` base | tests | caught (`test_public_interface`) | |
| 5 | 17-27 | Remove `decode` | tests | caught (`test_public_interface`) | |
| 6 | 29-37 | Remove `encode` | tests | caught (`test_public_interface`) | |
| 7 | 17 | Rename parameter `content` to `body` | tests | caught (`test_public_interface`) | |
| 8 | 29 | `encode` returns `str` | tests | caught (`test_public_interface`) | |
| 9 | 37 | Add a required `convert` method | tests | caught (`test_public_interface`) | |
| 10 | 8-10 | Empty `__all__` | tests | survived | Nothing does `import *` from this module; `adapters/__init__.py` imports the name directly |

## Considered and kept
- `@runtime_checkable` is not used by the package. It is kept: `ModelConverter` needs it for `isinstance`, and the other protocols in the package carry it too. Removing it would break a user's `isinstance` check for no gain.
- `convert` is not part of this protocol. `ModelConverter` holds it on purpose, because only a non-JSON body needs it (`converter.py` docstring; `test_an_adapter_without_convert_is_named`).
- `docs/guides/extending.md` says `encode` returns `bytes` unchanged, and this docstring does not. The engine never passes `bytes` to `adapter.encode` (`encode_body` returns them first), so an adapter written from the docstring works.
- The docstrings do not say what `decode` does with empty content or a `None` target. The engine returns early for both (`decode_body`), so an adapter author never receives them from it.
- `Any` for `target` and `value`: a target can be any type form, and `list[X]` or a union is not a `type`.
- errors.configuration-E1 is about `adapters.registry`, not this module. No entry in `elsewhere.md` is about `adapters.base`.

## Unproven
None.
