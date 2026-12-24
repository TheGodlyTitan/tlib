# engine.failures
Verdict: minor changes
Verified: 2026-12-23, 2 confirmed, 0 revised, 0 rejected

## engine.failures-01: A rejected response can no longer be copied or pickled
- Verdict:   confirmed -- `deepcopy` and `pickle` of `error.response` raise on 3.12 and 3.14, for both transports. I-009 is not undone: it covers the exception, which still copies and pickles. The `dict(...)` copy is optional, since a client's codec map is already a plain dictionary; without it `tests` and `examples` pass too
- Final severity: low
- Where:     `with_decoder`, line 49
- Type:      bug
- Severity:  low
- Problem:   `error.response` holds `partial(decode_error, runtime)`, and the runtime now holds the renewal lock. `copy.deepcopy` and `pickle.dumps` of it raise, on a mock transport since commit b8d7a13, and on `HTTPXTransport` before that too. The exception itself still pickles. The response also carries the whole runtime, credentials included.
- Evidence:
  ```python
  import copy
  from endpoint import Client, NotFoundError
  from endpoint.testing import MockTransport, Route

  class Api(Client): HOST = "https://api.test"
  try: Api(transport=MockTransport([Route("GET", "/x", 404)])).request("GET", "/x", dict)
  except NotFoundError as e: copy.deepcopy(e.response)
  ```
  ```
  TypeError: cannot pickle '_thread.lock' object
  ```
  The same script on `b8d7a13~1` succeeds.
- Fix:       Bind only what decoding needs.
  ```python
  def with_decoder(runtime: Runtime, response: Response) -> Response:
      return replace(response, _decode=partial(decode_error, dict(runtime.codecs)))


  def decode_error(
      codecs:   Mapping[str, Codec],
      response: Response,
  ) -> Any:
      ...
      codec = find_codec(codecs, response.media_type)
  ```
  `Codec` is imported under `TYPE_CHECKING` from `endpoint.codecs`. Tested: full suite, ruff, mypy pass; copy and pickle work on both the mock and `HTTPXTransport`.
- Trade-off: `decode_error` changes its first parameter (not exported from `endpoint`, one caller). A custom codec that cannot be pickled still stops pickling. One small dict copy per rejected response.
- Test:      `copy.deepcopy(error.response).error_body` for a 404.

## engine.failures-02: Error bodies read by a codec are only half tested
- Verdict:   confirmed -- all three mutants pass the full suite on 3.14, and the proposed tests fail on each
- Final severity: low
- Where:     `decode_error` lines 65, 71; `read_message` lines 86-87
- Type:      test
- Severity:  low
- Problem:   Three behaviours can break with no test failing: an empty body reaching a codec (CSV gives `[]`, not `None`), the response's charset not reaching the codec, and `error_message` being called with `None`.
- Evidence:  Mutations 5, 6 and 8 below pass all 1603 tests.
- Fix:
  ```python
  @pytest.mark.parametrize("media, content, body", [
      ("text/csv", b"", None),
      ("text/csv; charset=latin-1", "a\n\xe9\n".encode("latin-1"), [{"a": "\xe9"}]),
  ])
  def test_an_error_body_read_by_a_codec(mode, media, content, body):
      route   = Route("GET", "/x", 404, content, {"Content-Type": media})
      library = mode.library(mode.mock(route), {})
      with pytest.raises(NotFoundError) as caught:
          mode.run(lambda: library.request("GET", "/x", dict))
      assert caught.value.body == body

  def test_an_empty_error_body_is_not_explained(mode):
      seen    = []
      library = mode.library(
          mode.mock(Route("GET", "/x", 404)), {},
          error_message=staticmethod(seen.append),
      )
      with pytest.raises(NotFoundError) as caught:
          mode.run(lambda: library.request("GET", "/x", dict))
      assert str(caught.value) and seen == []
  ```
  Pass on the snapshot; each mutant fails.
- Trade-off: None: new tests only; full suite and ruff pass with them.
- Test:      The ones above.

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 49 | no `_explain` | tests (all) | caught | - |
| 2 | 48 | rules get the undecoded response | tests (all) | caught | - |
| 3 | 48 | drop `expected` | tests (all) | caught | - |
| 4 | 47 | drop `error_base` | tests (all) | caught | - |
| 5 | 65 | an empty body goes to the codec | tests (all) | survived | failures-02 |
| 6 | 71 | codec gets no charset | tests (all) | survived | failures-02 |
| 7 | 72 | a codec error escapes | tests (all) | caught | - |
| 8 | 86 | `error_message` called with `None` | tests (all) | survived | failures-02 |
| 9 | 90 | a hook error escapes | tests (all) | caught | - |
| 10 | 93 | return any message value | tests (all) | caught | - |

## Considered and kept
- `error._explain` sets a private attribute of another package. It is the one place that builds the error.
- `status_failure` and `open_attempts` both attach the decoder. Both need it (recorded under "Watch out").

## Unproven
None.
