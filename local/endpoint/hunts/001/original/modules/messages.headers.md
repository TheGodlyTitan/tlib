# messages.headers
Verdict: sound
Verified: 2026-12-23, 1 confirmed, 0 revised, 0 rejected

None.

## Elsewhere
### messages.headers-E1: A recorded call's headers are case-sensitive, so a "not sent" assertion can pass wrongly
- Verdict:   confirmed -- output rerun on 3.12 and 3.14; testing.router-02 covers it with the same evidence
- Final severity: low
- Owner: testing.router-02
- Module:    testing.router
- Severity:  low
- Problem:   `MockRouter.record` stores `dict(request.headers)`, which keeps whatever spelling the sender used. `Response.headers` ignores case, but `transport.last.headers` does not. A test that asserts `"Authorization" not in transport.last.headers` passes even though `authorization` was sent. `examples/github/tests/test_github.py` works around this by lowercasing the names itself (lines 186, 299, 312, 315). `examples/minecraft/tests/test_minecraft.py` uses the bare `not in` form (lines 356, 366). Note for the fix: `headers = Headers(request.headers)` alone is not enough. `Headers` yields lowercase names and compares case-sensitively with a plain dict. That one-line change failed 30 tests in `tests` and `examples`. The fix needs a mapping that ignores case for lookup and keeps (or also ignores, in `==`) the sent spelling.
- Evidence:  Script, run on 3.12 and 3.14 with `PYTHONPATH=snapshot/src`:
  ```python
  from endpoint import Client
  from endpoint.testing import MockTransport, Route

  t = MockTransport([Route.json("GET", "/x", {})])
  api = Client(host="https://a.test", transport=t, headers={"authorization": "Bearer SECRET"})
  api.request("GET", "/x", dict)
  print("recorded:", t.last.headers)
  print('"Authorization" not in last.headers ->', "Authorization" not in t.last.headers)
  ```
  Output:
  ```
  recorded: {'authorization': 'Bearer SECRET'}
  "Authorization" not in last.headers -> True
  ```

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| M0 | - | Unmutated copy | `tests` | 1603 passed, 1 skipped | Baseline |
| M1 | 27 | `__init__` does not lowercase names | `tests -x` | caught (`test_a_response_header_is_found_in_any_case`) | - |
| M2 | 30 | `__getitem__` does not lowercase the key | `tests -x` | caught (`test_a_callers_own_idempotency_key_is_kept`) | - |
| M3 | 27 | First of two case variants wins in `Headers` | `tests -x` | caught (`test_headers_are_one_lowercase_mapping`) | - |
| M4 | 33 | Iteration yields title-case names | `tests -x` | caught (`test_an_entry_gives_back_the_response_without_its_cookies`) | - |
| M5 | 36 | `__len__` returns 0 | `tests -x` | caught (`test_headers_are_one_lowercase_mapping`) | - |
| M6 | 39 | `__repr__` returns a fixed string | `tests -x` | caught (`test_headers_are_one_lowercase_mapping`) | - |
| M7 | 22 | `__slots__` removed | `tests` | survived (1603 passed, 1 skipped) | Only saves memory. No caller can rely on it, so no test is needed. |
| M8 | 50 | `merge_headers` compares names with case | `tests -x` | caught (`test_an_operation_sends_its_own_headers`) | - |
| M9 | 50 | Merged names are lowercased | `tests -x` | caught (`test_a_marker_is_found_in_a_union_an_alias_and_both`) | - |
| M10 | 49 | `base` wins over `extra` | `tests -x` | caught (`test_an_operation_sends_its_own_headers`) | - |
| M11 | 52 | `None` values are kept | `tests -x` | caught (`test_none_turns_a_client_default_off_for_one_call`) | - |
| M12 | 52 | Empty strings are dropped as well as `None` | `tests -x` | caught (`test_merged_headers_name_each_header_once`) | - |
| M13 | 50 | First spelling is kept instead of the last | `tests -x` | caught (`test_header_names_merge_without_regard_to_case`) | - |
| M14 | 49 | A `None` in `extra` no longer removes a `base` header | `tests -x` | caught (`test_none_turns_a_client_default_off_for_one_call`) | - |

## Considered and kept
- `Headers` compares case-sensitively with a plain dict: `Response(200, {"Content-Type": "a"}).headers == {"Content-Type": "a"}` is `False`. This is the normal `Mapping.__eq__`, and the docstring says iteration yields lowercase names. No caller in `src` or `examples` compares a `Headers` with a dict that has capitals. It would matter if `Headers` were reused for recorded calls (see messages.headers-E1).
- `None in headers` and `headers.get(None)` raise `AttributeError`. The key is typed `str`, and no caller passes anything else.
- A `KeyError` names the lowercased key. Cosmetic.
- `Headers` holds one value per name, so repeated `Set-Cookie` headers arrive joined. The transports join them before this class sees them, and `Response.raw` keeps the original.
- `Headers` has `__slots__` and no `__reduce__`. `copy`, `deepcopy` and `pickle` of a `Response` work on 3.12 and 3.14.
- The transports and `MockRouter.resolve` lowercase names before building a `Response`, which `Headers` does again. Harmless repetition.
- `strip_credentials`, `headers_without` and the redirect code each filter headers by lowercased name instead of calling `merge_headers` with `None` values. Each is three clear lines. `merge_headers` would also drop case duplicates, which those do not ask for.
- `merge_headers` runs several times per request. One merge of five headers with one took 1.9 µs on 3.14, which is nothing next to a network call.
- A mapping class and a function share this module. Both are the one job of treating header names without regard to case.
- Removing a header with `None` (I-045) works through `RequestOptions` and `headers=`, and is covered by tests (M11, M14).
- No entry in `elsewhere.md` is about this module.

## Unproven
None.
