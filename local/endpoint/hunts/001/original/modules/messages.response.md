# messages.response
Verdict: minor changes

All fixes below were applied together to one copy. The full suite (`tests` and
`examples`) passes there on Python 3.14 and 3.12, and ruff and mypy pass on the
module. Each script ran with `PYTHONPATH` set to the snapshot's `src`.

## messages.response-01: `links` misreads valid `Link` headers, so a page walk can stop early or go to the wrong page
- Verdict:   revised -- all four misreadings reproduced and the RFC 8288 quotes are right; the first pattern breaks a URL that works today
- Correction: The proposed `<([^<>]*)>` misreads a URL holding an unescaped `<`. `<https://a.test/2?q=<x>; rel="next"` gives `https://a.test/2?q=<x` today and would give `x`, a wrong page with no error. RFC 8288 appendix B.2 reads the URL up to the first `>`. This pattern does so, and stays linear because an entry with no `>` takes the rest of the header:
  ```python
  LINK_PATTERN = re.compile(
      r'<([^>]*)(?:>((?:"(?:[^"\\]|\\.)*"?|[^<"])*)|$)',
  )
  ```
  In `links`, use `LINK_PARAMETER.findall(parameters or "")`. The rest of the fix stands. Add the case `(f'<{URL}?q=<x>; rel="next"', {"next": URL + "?q=<x"})` to the test. One more trade-off: `title="bad; rel="next"`, with an unclosed quote, gives `next` today and nothing after; the RFC's own algorithm does the same. The `REL="Next"` case already fails on the snapshot, so it covers the `re.IGNORECASE` mutation only once the fix is in. This finding owns the change for messages.response-02.
- Where:     `LINK_PATTERN`, line 40; `Response.links`, line 141
- Type:      bug
- Severity:  medium
- Problem:   One regular expression looks for `rel=` anywhere after the URL. It does not know about quoted values or spaces around `=`, and it keeps the relation's case. Four kinds of valid header go wrong:
  - `rel = "next"` is not found.
  - A title holding `<` hides the relation after it.
  - A title holding `; rel=next` is read as the relation.
  - `rel="Next"` is stored as `Next`, so `links.get("next")` gives `None`.

  A walk using `page.response.links.get("next")`, the form the pagination guide recommends, then ends without an error and loses the remaining pages, or fetches another page. GitHub's usual form works, so this affects APIs that write the header differently.
- Evidence:  RFC 8288 (https://www.rfc-editor.org/rfc/rfc8288.txt), section 3: `link-param = token BWS [ "=" BWS ( token / quoted-string ) ]`. Section 2.1.1: registered relation types "MUST be compared character by character in a case-insensitive fashion"; 2.1.2 says the same of extension types. Section 3.3: later `rel` parameters "MUST be ignored".

  ```python
  from endpoint import Client, Namespace, Result, namespace, operation
  from endpoint.testing import MockTransport, Route

  class Items(Namespace):
      @operation.get("/p", next_page=lambda page, sent: page.response.links.get("next"))
      def p(self) -> Result[list[int]]: ...

  class Api(Client):
      HOST = "https://api.test"
      @namespace()
      def items(self) -> Items: ...

  for link in (
      '<https://api.test/p2>; rel="next"',
      '<https://api.test/p2>; rel = "next"',
      '<https://api.test/p2>; title="a<b"; rel="next"',
      '<https://api.test/p2>; rel="Next"',
      '<https://api.test/old>; title="not; rel=next"; rel="prev", <https://api.test/p2>; rel="next"',
  ):
      t = MockTransport([
          Route.json("GET", "/p", [1], headers={"Link": link}),
          Route.json("GET", "/p2", [2]),
          Route.json("GET", "/old", [99]),
      ])
      print(link, "->", [i for page in Api(transport=t).items.p.pages() for i in page.value])
  ```

  Output, the same on 3.12 and 3.14. Every line should be `[1, 2]`:

  ```
  <https://api.test/p2>; rel="next" -> [1, 2]
  <https://api.test/p2>; rel = "next" -> [1]
  <https://api.test/p2>; title="a<b"; rel="next" -> [1]
  <https://api.test/p2>; rel="Next" -> [1]
  <https://api.test/old>; title="not; rel=next"; rel="prev", <https://api.test/p2>; rel="next" -> [1, 99]
  ```
- Fix:       Split an entry from its parameters, then read the parameters one at a time. This also fixes messages.response-02.

  ```python
  LINK_PATTERN = re.compile(r'<([^<>]*)>((?:"(?:[^"\\]|\\.)*"?|[^<"])*)')
  """Matches one entry of a ``Link`` header: its URL, then its parameters."""

  LINK_PARAMETER = re.compile(
      r';\s*([^\s=;,"]+)\s*=\s*(?:"((?:[^"\\]|\\.)*)"?|([^\s;,"]*))',
  )
  """Matches one ``; name=value`` of an entry, its value quoted or bare."""
  ```

  In `links`, with "Relations are in lowercase." added to its docstring, and `LINK_PARAMETER` added to `__all__`:

  ```python
  for match in LINK_PATTERN.finditer(self.headers.get("link", "")):
      url, parameters = match.groups()
      try:
          resolved = urljoin(base, url)
      except ValueError:
          continue
      for name, quoted, bare in LINK_PARAMETER.findall(parameters):
          if name.lower() == "rel":
              for relation in (quoted or bare).lower().split():
                  found.setdefault(relation, resolved)
              break
  ```
- Trade-off: `Response.links` is public. A caller looking up a relation by its original capitals would have to use lowercase. An unclosed quote now takes the rest of the header with it. The patterns are not part of the public interface.
- Test:      Mutating the module also shows that no test checks a relation's or `REL`'s case, or that the first of two equal relations wins (`re.IGNORECASE` -> `0`, and `setdefault` -> plain assignment, each left 1603 tests passing).

  ```python
  URL = "https://a.test/2"

  @pytest.mark.parametrize("header, links", [
      (f'<{URL}>; rel = "next"', {"next": URL}),
      (f'<{URL}>; REL="Next"', {"next": URL}),
      (f'<{URL}>; title="a<b"; rel="next"', {"next": URL}),
      (f'<{URL}>; title="x; rel=prev"; rel="next"', {"next": URL}),
      (f'<{URL}>; rel="next"; rel="prev"', {"next": URL}),
      (f'<{URL}>; rel=next, </3>; rel=next', {"next": URL}),
  ])
  def test_links_follow_the_header_grammar(header, links):
      assert Response(200, {"Link": header}).links == links
  ```

  The first four fail on the snapshot. All six pass with the fix.

## messages.response-02: A hostile `Link` header makes `links` take seconds
- Verdict:   revised -- reproduced (0.9 s at 16,000 characters, growing with the square), but it needs no change of its own
- Correction: Fixed by messages.response-01, with the corrected pattern given there. Do not use `[^<>]*`: its trade-off is not "None", since it breaks a URL holding `<`. With the corrected pattern, the slowest of twelve hostile shapes of about 64,000 characters took 0.03 s. Merge this finding into messages.response-01 and keep its test.
- Where:     `LINK_PATTERN`, line 40
- Type:      performance
- Severity:  low
- Problem:   The URL part, `<([^>]*)>`, may itself contain `<`. For a header of many `<` and no `>`, every `<` scans to the end, so the time grows with the square of the length. It holds up the caller, or the whole event loop of an async client. Only a server the client already talks to can do it, and only where `links` is read.
- Evidence:  The header also passes through the real HTTPX transport. A loopback server sending `"<" * 32000` as its `Link` header made one `pages()` walk with `links.get("next")` take 4.0 s, against 0.02 s with the fix.

  ```python
  import time
  from endpoint import Response
  for n in (16000, 64000):
      start = time.perf_counter()
      Response(200, {"link": "<" * n}).links
      print(n, round(time.perf_counter() - start, 4))
  ```

  ```
  snapshot:  16000 0.9467    64000 15.2827
  fixed:     16000 0.0004    64000 0.0015
  ```

  Five other repeated shapes (`<a>\"`, spaces, a long name, `;a`, `;a="`) stay under 0.02 s at 64000 characters with the fix.
- Fix:       The patterns in messages.response-01. Alone, changing `[^>]*` to `[^<>]*` in the first group is the part that matters.
- Trade-off: None. `<` is not allowed in a URL.
- Test:      `Response(200, {"Link": "<" * 100_000}).links == {}`. It would take over half a minute without the fix. No time limit is needed in the test.

## messages.response-03: An oversized number in a date header raises `OverflowError`
- Verdict:   confirmed -- both dates raise `OverflowError` on 3.12 and 3.14; the fix gives the retry and then the status error, and the tests pass
- Where:     `read_http_date`, line 227; reached by `Response.retry_after`, line 120
- Type:      bug
- Severity:  low
- Problem:   The docstring promises `None` for a value that is not a date. `parsedate_to_datetime` raises `OverflowError`, not `ValueError`, when a number in it does not fit a C integer. A bad `Retry-After`, or a bad `Date` beside a dated one, then breaks the retry policy: the caller gets a raw `OverflowError` instead of a retry or a status error. `RateLimitReset` reads `Date` with the same function. Servers rarely send this.
- Evidence:  With `Items.x` declared as `@operation.get("/x") def x(self) -> dict: ...` on the client above:

  ```python
  bad = "Mon, 01 Jan 99999999999 00:00:00 GMT"
  t = MockTransport([Route.json("GET", "/x", {"e": 1}, status=503, headers={"Retry-After": bad})])
  try:
      Api(transport=t, retry=RetryPolicy(2, base_delay=0)).items.x()
  except Exception as e:
      print(type(e).__name__, e, "sent", len(t.calls))
  ```

  ```
  snapshot:  OverflowError Python int too large to convert to C long   sent 1
  fixed:     InternalServerError GET https://api.test/x returned 503   sent 2
  ```

  Same on 3.12 and 3.14. `test_no_header_text_breaks_reading_a_response` states the intended rule, but its random text never forms such a date.
- Fix:

  ```python
      except (ValueError, OverflowError):
          return None
  ```
- Trade-off: None.
- Test:

  ```python
  @pytest.mark.parametrize("value", [
      "Mon, 01 Jan 99999999999 00:00:00 GMT",
      "Mon, 01 Jan 2024 00:00:00 +9999999999999999",
  ])
  def test_a_date_too_large_reads_as_absent(value):
      assert Response(429, {"retry-after": value}).retry_after is None
  ```

## messages.response-04: `text()` lets a raw error out for some charsets
- Verdict:   revised -- real, but the change is in another module and has another owner
- Correction: Fixed by messages.text-01. No code change belongs to this finding. Its test stays useful and goes with that entry.
- Where:     `Response.text`, line 159. The cause is in `decode_text`, `messages/text.py` line 26
- Type:      bug
- Severity:  low
- Problem:   `text()` promises `ResponseDecodingError` for a body it cannot read. Python's `undefined` codec raises plain `UnicodeError`, and a charset name holding a NUL raises `ValueError`. `decode_text` catches neither. A `str` operation on a response labelled `charset=undefined` therefore fails with an error that is not one of Endpoint's own. Such a label is rare.
- Evidence:

  ```python
  from endpoint import Response
  for charset in ("undefined", "a\0b"):
      try:
          Response(200, {"content-type": f"text/plain; charset={charset}"}, b"x").text()
      except Exception as e:
          print(type(e).__name__, e)
  ```

  ```
  UnicodeError undefined encoding
  ValueError embedded null character
  ```

  With the fix, a `str` operation gives `ResponseDecodingError response body is not valid undefined`.
- Fix:       In `messages/text.py`. `UnicodeDecodeError` and `UnicodeError` are both `ValueError`:

  ```python
      except (ValueError, LookupError) as exc:
  ```
- Trade-off: None. If the review of `messages.text` reports this too, merge the two.
- Test:

  ```python
  @pytest.mark.parametrize("charset", ["undefined", "a\0b"])
  def test_an_unusable_charset_is_a_decoding_error(charset):
      with pytest.raises(ResponseDecodingError):
          Response(200, {}, b"x").text(charset)
  ```

## messages.response-05: No test covers a date without a time zone
- Verdict:   confirmed -- the mutant passes the full suite on 3.14, and both cases of the proposed test fail on it
- Where:     `read_http_date`, line 233
- Type:      test
- Severity:  low
- Problem:   `parsedate_to_datetime` returns a date with no zone for text with none, or with `-0000`. The last line makes it UTC. If that were lost, `retry_after` would raise `TypeError` when it compares the two dates. Nothing would notice.
- Evidence:  In a copy, `return moment if moment.tzinfo else moment.replace(tzinfo=UTC)` was changed to `return moment`. `pytest tests` still gave `1603 passed, 1 skipped`, the same as the unmutated copy. The test below fails on that change with `TypeError`.
- Fix:       Add the test. The code is right.
- Trade-off: None.
- Test:

  ```python
  @pytest.mark.parametrize("zone", ["", " -0000"])
  def test_a_date_without_a_zone_is_utc(zone):
      response = Response(429, {
          "retry-after": f"Wed, 21 Oct 2026 07:28:00{zone}",
          "date":        "Wed, 21 Oct 2026 07:27:30 GMT",
      })
      assert response.retry_after == 30
  ```

## Elsewhere
### messages.response-E1: `decode_text` lets a raw error out for some charsets
- Verdict:   revised -- reproduced, but a duplicate
- Correction: Fixed by messages.text-01, which owns the `decode_text` change and now includes the NUL case shown here.
- Module:    messages.text
- Severity:  low
- Problem:   `decode_text` (`messages/text.py`, line 26) promises `ResponseDecodingError` for text it cannot read or a charset it does not know. It catches only `UnicodeDecodeError` and `LookupError`. Python's `undefined` codec raises plain `UnicodeError`, and a charset name holding a NUL raises `ValueError`. Both escape, also through `Response.text()`, which makes the same promise. A `str` operation on a response labelled `charset=undefined` fails with an error that is not one of Endpoint's own. Such a label is rare. This is the cause behind messages.response-04. The change `except (ValueError, LookupError) as exc:` was tried in a copy: both errors became `ResponseDecodingError`, and the full suite passed on 3.12 and 3.14.
- Evidence:

  ```python
  from endpoint.messages import decode_text
  for charset in ("undefined", "a\0b"):
      try:
          decode_text(b"x", charset)
      except Exception as e:
          print(type(e).__name__, e)
  ```

  Output, the same on 3.12 and 3.14:

  ```
  UnicodeError undefined encoding
  ValueError embedded null character
  ```

## Mutations
Every run was `pytest -q -x tests` on Python 3.14, against a mutated copy. The unmutated copy passed first: 1603 passed, 1 skipped. A survivor gave that same result. 18 mutations: 11 caught, 7 survived.

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 37 | `{204, 205, 304}` -> `{204, 304}` | full `tests` | survived | Matters only if a server sends a body with a 205, against HTTP's rules. An empty body is still empty |
| 2 | 37 | `{204, 205, 304}` -> `{204, 205}` | full `tests` | survived | As 1, for a 304 |
| 3 | 99 | `or not self.content` removed | full `tests` | caught | |
| 4 | 89 | `Headers(...)` not applied in `__post_init__` | full `tests` | caught | |
| 5 | 137 | `max(0.0, wait.total_seconds())` -> `wait.total_seconds()` | full `tests` | caught | |
| 6 | 138 | `isfinite(seconds) and` removed | full `tests` | caught | |
| 7 | 138 | `seconds >= 0` -> `seconds > 0` | full `tests` | caught | |
| 8 | 195 | `(ValueError, RecursionError)` -> `ValueError` | full `tests` | caught | |
| 9 | 156 | `found.setdefault(relation, resolved)` -> `found[relation] = resolved` | full `tests` | survived | messages.response-01 (its test covers this) |
| 10 | 42 | `re.IGNORECASE` -> `0` | full `tests` | survived | messages.response-01 (its test covers this) |
| 11 | 233 | `moment if moment.tzinfo else moment.replace(tzinfo=UTC)` -> `moment` | full `tests` | survived | messages.response-05 |
| 12 | 75 | `repr=False` removed from `content` | full `tests` | caught | |
| 13 | 74 | `repr=False` removed from `headers` | full `tests` | caught | |
| 14 | 85 | `compare = False` removed from `_decode` | full `tests` | survived | No caller compares a rejected response with another |
| 15 | 136 | `sent or datetime.now(UTC)` -> `datetime.now(UTC)` | full `tests` | caught | |
| 16 | 155 | `(quoted or bare or "")` -> `(quoted or "")` | full `tests` | caught | |
| 17 | 84 | `repr = False` removed from `_decode` | full `tests` | survived | Missing from the first report. The `repr` of a rejected response then also prints the client's `Runtime`. That is long, but a check with a `BearerAuth` token and a secret default header showed neither |
| 18 | 153 | `except ValueError` -> `except KeyError` around `urljoin` | full `tests` | caught | |

## Considered and kept
- **`json()` ignores the charset in `Content-Type`.** JSON between systems is UTF-8, and `json.loads` also detects UTF-16, UTF-32 and a byte order mark. A Latin-1 body gives a clear `ResponseDecodingError`.
- **`json()` returns `None` for an empty body.** Documented, and `decode_body` treats an empty body the same way.
- **`retry_after` accepts `1.5`, `1e3` or `+5`.** More than HTTP allows, but the meaning is clear and the policy caps the wait.
- **`error_body` decodes again on each read.** It runs only on errors, and the frozen class has nowhere to keep the value.
- **`_decode` on the response.** An error rule takes one response, by a recorded decision, so the response must carry its decoder. A copied or pickled error drops it.
- **`cacheable` on the response.** Only the transport knows which cookie was sent. The extending guide tells transport authors to set it.
- **`Response` is frozen but cannot be hashed.** Its headers are a mapping. No caller hashes one.
- **`raw` appears in the `repr`.** HTTPX's own `repr` shows only the status.
- **`anchor` in a `Link` entry is ignored.** No caller needs it.
- **Mutations of `EMPTY_STATUSES` and of `compare=False` also pass the tests.** Removing 205 or 304 matters only if a server sends a body with one, against HTTP's rules. No caller compares a rejected response with another. Neither is important enough to report.

## Unproven
- How many real APIs send the header forms in messages.response-01. The RFC allows them, but no real service was called. Captured headers from more APIs would settle whether the severity should be higher or lower.
  - Verifier: not settled; no real service was called. The severity stays medium, because the result is lost pages with no error.
