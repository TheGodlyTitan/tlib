# messages.media
Verdict: minor changes
Verified: 2026-12-23, 2 confirmed, 0 revised, 0 rejected

## messages.media-01: Space before `;` in a media type is not tested
- Verdict:   confirmed -- mutations 3 and 12 pass the full `tests` folder and fail the proposed test
- Final severity: low
- Where:     `bare_media`, line 17; `read_charset`, line 25
- Type:      test
- Severity:  low
- Problem:   HTTP allows space before a `;`, as in `text/plain ; charset="latin-1" ; a=1`. The code handles it, but no test does. Two `strip()` calls can be removed and the suite still passes. Without the first, the media type keeps a trailing space, so codecs and a declared `media_type` stop matching it. Without the second, the charset comes back as `latin-1" `.
- Evidence:  Mutations 3 and 12 below: each passes the full `tests` folder (1603 passed, 1 skipped).
- Fix:       Add to `tests/test_messages.py`. No source change.
  ```python
  def test_space_before_a_parameter_is_not_part_of_the_value():
      kind     = 'text/plain ; charset="latin-1" ; a=1'
      response = Response(200, {"content-type": kind})
      assert (response.media_type, response.charset) == ("text/plain", "latin-1")
  ```
- Trade-off: One more test. Checked in a copy: full `tests` passes unchanged (1604 passed, 1 skipped), ruff and mypy pass.
- Test:      The test above. It fails under mutation 3 and under mutation 12, each run against the full `tests` folder.

## Elsewhere
### messages.media-E1: An empty `Content-Type` is not treated as unlabelled
- Verdict:   confirmed -- output rerun on 3.12 and 3.14; no messages.response finding covers it; `or None` passes the suite
- Final severity: low
- Correction: The entry has no test. Add:

      ```python
      def test_an_empty_content_type_is_unlabelled():
          assert Response(200, {"content-type": ""}).media_type is None
      ```
- Owner: messages.media-E1 (`Response.media_type` in `messages/response.py`)
- Module:    messages.response
- Severity:  low
- Problem:   `Response.media_type` (`messages/response.py`, lines 102-107) returns `""`, not `None`, when the header is present but empty. `check_media_type` says "An unlabelled body passes", but `""` is not in its list. So an operation with a declared `media_type` raises `ResponseDecodingError` ("... but the response is " with nothing after it) for a body it accepts when the header is missing. `httpx2` delivers an empty header as `""`. A server that sends one is rare.
- Evidence:  Script:
  ```python
  from typing import Any
  from endpoint import Client, Namespace, namespace, operation
  from endpoint.testing import MockTransport, Route

  class Items(Namespace):
      @operation.get("/", media_type="application/json")
      def get(self) -> Any: ...

  class Api(Client):
      HOST = "https://x.test"
      @namespace("/items")
      def items(self) -> Items: ...

  for h in [None, "", "application/octet-stream"]:
      route = Route("GET", "/items", 200, b"{}", {} if h is None else {"content-type": h})
      try:
          print(repr(h), "->", Api(transport=MockTransport([route])).items.get())
      except Exception as e:
          print(repr(h), type(e).__name__, e)
  ```
  Output, the same on Python 3.12 and 3.14:
  ```
  None -> {}
  '' ResponseDecodingError GET https://x.test/items was declared to return application/json, but the response is 
  'application/octet-stream' -> {}
  ```
  Fix tried in a copy: `return bare_media(header) or None` in `Response.media_type`. The script then prints `'' -> {}`. Full `tests` passes (1603 passed, 1 skipped), ruff and mypy pass. Difference in behaviour: `media_type` is also `None` for a header that is blank or only parameters (`"  "`, `"; charset=utf-8"`). `charset` is unchanged. `find_codec` gives no codec for both `""` and `None`.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 11 | `JSON_MEDIA` -> `"application/problem+json"` | full `tests` (`-x`) | caught | - |
| 2 | 17 | drop `.lower()` | full `tests` (`-x`) | caught | - |
| 3 | 17 | drop `.strip()` | full `tests` | survived | messages.media-01 |
| 4 | 17 | drop `.split(";")[0]` | full `tests` (`-x`) | caught | - |
| 5 | 17 | `[0]` -> `[-1]` | full `tests` (`-x`) | caught | - |
| 6 | 22 | `[1:]` -> `[1:2]` | full `tests` (`-x`) | caught | - |
| 7 | 22 | `[1:]` -> all parts | full `tests` | survived | Differs only for a header with no media type, such as `charset=x`. Not a valid `Content-Type` |
| 8 | 23 | `partition` -> `rpartition` | full `tests` | survived | Differs only for a value holding `=`. No charset name does |
| 9 | 24 | drop `.strip()` on the name | full `tests` (`-x`) | caught | - |
| 10 | 24 | drop `.lower()` on the name | full `tests` (`-x`) | caught | - |
| 11 | 24 | `==` -> `!=` | full `tests` (`-x`) | caught | - |
| 12 | 25 | drop `value.strip()` | full `tests` | survived | messages.media-01 |
| 13 | 25 | drop `.strip('"')` | full `tests` (`-x`) | caught | - |
| 14 | 25 | drop `or None` | full `tests` (`-x`) | caught | - |
| 15 | 25 | lowercase the charset | full `tests` | survived | Charset names ignore case, and the docstring promises none |
| 16 | 26 | `return None` -> `return "utf-8"` | full `tests` (`-x`) | caught | - |

The unmutated copy passed first: 1603 passed, 1 skipped.

## Considered and kept
- **Splitting on every `;`.** A quoted parameter may hold one: `boundary="a;charset=x"` reads as charset `x`. That needs a contrived header. A full parameter parser is not worth it.
- **Single quotes stay in the charset.** `charset='utf-8'` gives `'utf-8'` with its quotes. Single quotes are not HTTP quoting, and Python's codec lookup still finds UTF-8.
- **A repeated `Content-Type` is not split.** `application/json, application/json` is returned whole. The header allows one value, so this is a server fault.
- **Own parser instead of `email.message.Message`.** The two functions are a few lines, have clear `None` results and are tested.
- **`JSON_MEDIA` lives here.** Params, requests, clients and components all use it as the default body type. `"application/json"` literals in `testing/manifest.py` and `testing/route.py` mean a response or fixture type, not that default.
- **Names.** `bare_media` and `read_charset` say what they return, and their callers read correctly.

## Unproven
None.
