# engine.responses
Verdict: sound
Verified: 2026-12-23, 1 confirmed, 0 revised, 0 rejected

## engine.responses-01: No test covers an optional `type` alias, `Optional` on 3.12, or a `null` body for a model that allows it
- Verdict:   confirmed -- all three mutants pass the full suite, the `Optional` one on 3.12 as well as 3.14, and the tests fail on each; the `Optional` case catches its mutant on 3.12 only, as stated
- Final severity: low
- Where:     `plain_model`, lines 54 and 57; `decode_body`, line 147
- Type:      test
- Severity:  low
- Problem:   Three changes pass the whole suite. `Alias | None` could stop being read as its alias. On 3.12, `Optional[bytes]` could stop being read as `bytes`. The adapter could be given the type without `None`, so a `null` body would raise.
- Evidence:  Mutations 2, 3 and 14 below survived the full `tests` folder (mutation 3 also on 3.12).
- Fix:       Add the tests. No source change.
- Trade-off: None: tests only. All pass on the unchanged source on 3.12 and 3.14.
- Test:      With `client` as in engine.bodies-03. The `Optional` case fails under mutation 3 on 3.12 only:

        type Raw = bytes

        @pytest.mark.parametrize("model", [Raw | None, Optional[bytes]])
        def test_an_optional_body_type_is_opened(model):
            api, _ = client(Route("GET", "/api/x", 200, b"abc"))
            assert api.request("GET", "/x", model) == b"abc"

        def test_the_adapter_sees_the_whole_declared_type():
            api, _ = client(Route("GET", "/api/x", 200, b"null"))
            assert api.request("GET", "/x", dict | None) is None

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 44 | `return plain is Stream or plain is AsyncStream` to `return plain is Stream` | full `tests` | caught |  |
| 2 | 57 | `return open_alias(members[0]) if len(members) == 1 else opened` to `return members[0] if len(members) == 1 else opened` | full `tests` | survived | engine.responses-01 |
| 3 | 54 | `if get_origin(opened) not in (Union, UnionType):` to `if get_origin(opened) is not UnionType:` | full `tests` | survived (3.14 and 3.12) | engine.responses-01 |
| 4 | 70 | `if plain is Result:` to `if False:` | full `tests` | caught |  |
| 5 | 75 | `if get_origin(plain) is Result and is_stream(get_args(plain)[0]):` to `if False:` | full `tests` | caught |  |
| 6 | 98 | `if not isinstance(reply, Response): /         return reply` to `if False: /         return reply` | full `tests` | caught |  |
| 7 | 100 | `if not accepts_any_2xx(reply.status_code):` to `if reply.status_code >= 400:` | full `tests` | caught |  |
| 8 | 131 | `if plain is None or plain is NoneType:` to `if plain is None:` | full `tests` | caught |  |
| 9 | 133 | `if plain is Response:` to `if False:` | full `tests` | caught |  |
| 10 | 137 | `return Result(decode_body(runtime, response, inner), response)` to `return decode_body(runtime, response, inner)` | full `tests` | caught |  |
| 11 | 140 | `response.is_empty and not (is_text and plain is open_alias(model))` to `response.is_empty and not is_text` | full `tests` | caught |  |
| 12 | 140 | `response.is_empty and not (is_text and plain is open_alias(model))` to `response.is_empty` | full `tests` | caught |  |
| 13 | 143 | `return response.content if plain is bytes else response.text()` to `return response.content` | full `tests` | caught |  |
| 14 | 147 | `return runtime.adapter.decode(response.content, model)` to `return runtime.adapter.decode(response.content, plain)` | full `tests` | survived | engine.responses-01 |
| 15 | 149 | `codec.decode(response.content, response.charset)` to `codec.decode(response.content)` | full `tests` | caught |  |
| 16 | 150 | `if not isinstance(runtime.adapter, ModelConverter):` to `if False:` | full `tests` | caught |  |
| 17 | 155 | `return runtime.adapter.convert(value, model)` to `return value` | full `tests` | caught |  |

## Considered and kept
- An empty body gives `None` even where the model does not allow it. The docstring says so.
- A stream is returned without a status check in `decode_result`. `open_attempts` reads a rejected stream, so it arrives as a `Response`.
- `(Union, UnionType)` looks redundant on 3.14, where they are one type. It is needed on 3.12, which is supported.
- `check_response` does not look inside `Result[Result]`. Nobody writes it.

## Unproven
None.
