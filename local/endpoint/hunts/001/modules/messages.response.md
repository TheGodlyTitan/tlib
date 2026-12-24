# Module: messages.response

- Stage: verified
- File: endpoint/src/endpoint/messages/response.py

## messages.response-01: `links` misreads valid `Link` headers, so a page walk can stop early or go to the wrong page

- Severity: medium
- Type: bug
- Where: `endpoint/src/endpoint/messages/response.py:40`, `endpoint/src/endpoint/messages/response.py:141`. `LINK_PATTERN`, line 40; `Response.links`, line 141
- Files: `endpoint/src/endpoint/messages/response.py`, `endpoint/tests/test_messages.py`
- Depends: none
- Status: open
- Question: Give link relations in lower case? Recommended: Yes. They are compared without case in the RFC.
- Note: none

### Problem

One regular expression looks for `rel=` anywhere after the URL. It does not know about quoted values or spaces around `=`, and it keeps the relation's case. Four kinds of valid header go wrong:
- `rel = "next"` is not found.
- A title holding `<` hides the relation after it.
- A title holding `; rel=next` is read as the relation.
- `rel="Next"` is stored as `Next`, so `links.get("next")` gives `None`.

A walk using `page.response.links.get("next")`, the form the pagination guide recommends, then ends without an error and loses the remaining pages, or fetches another page. GitHub's usual form works, so this affects APIs that write the header differently.

### Evidence

RFC 8288 (https://www.rfc-editor.org/rfc/rfc8288.txt), section 3: `link-param = token BWS [ "=" BWS ( token / quoted-string ) ]`. Section 2.1.1: registered relation types "MUST be compared character by character in a case-insensitive fashion"; 2.1.2 says the same of extension types. Section 3.3: later `rel` parameters "MUST be ignored".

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

**Shared by every finding in this report:**

All fixes below were applied together to one copy. The full suite (`tests` and
`examples`) passes there on Python 3.14 and 3.12, and ruff and mypy pass on the
module. Each script ran with `PYTHONPATH` set to the snapshot's `src`.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 9 | 156 | `found.setdefault(relation, resolved)` -> `found[relation] = resolved` | full `tests` | survived | messages.response-01 (its test covers this) |
| 10 | 42 | `re.IGNORECASE` -> `0` | full `tests` | survived | messages.response-01 (its test covers this) |

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/response.py:39-41`:

```python

LINK_PATTERN = re.compile(
    r"<([^>]*)>[^<]*?;\s*rel=(?:\"([^\"]*)\"|([^\s;,\"]+))",
```

`endpoint/src/endpoint/messages/response.py:140-142`:

```python
    @property
    def links(self) -> dict[str, str]:
        """Return the ``Link`` header's URLs, keyed by relation.
```

### Context

- **Callers:** `LINK_PATTERN` is not used elsewhere in the package by name; `Response` is used at `endpoint/src/endpoint/auth/renewable.py:37`, `endpoint/src/endpoint/engine/attempts.py:110`, `endpoint/src/endpoint/engine/entries.py:15`, `endpoint/src/endpoint/engine/entries.py:27`, `endpoint/src/endpoint/engine/entries.py:37`, `endpoint/src/endpoint/engine/failures.py:32`, `endpoint/src/endpoint/engine/failures.py:53`, `endpoint/src/endpoint/engine/failures.py:58` and 45 more places. Found by searching for the name.
- **Related findings:** messages.response-02.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_messages.py`, `endpoint/tests/test_core.py`, `endpoint/tests/test_reliability.py`, `endpoint/tests/test_sessions.py`.

### Fix

**Decided when all findings were combined. This wins over the rest:**

- messages.response-01 and -02. Chosen: The corrected pattern of -01. Why: The pattern in -02 breaks a URL that holds `<`.

**The verifier's correction. It wins over the first proposal below:**

The proposed `<([^<>]*)>` misreads a URL holding an unescaped `<`. `<https://a.test/2?q=<x>; rel="next"` gives `https://a.test/2?q=<x` today and would give `x`, a wrong page with no error. RFC 8288 appendix B.2 reads the URL up to the first `>`. This pattern does so, and stays linear because an entry with no `>` takes the rest of the header:
```python
LINK_PATTERN = re.compile(
    r'<([^>]*)(?:>((?:"(?:[^"\\]|\\.)*"?|[^<"])*)|$)',
)
```
In `links`, use `LINK_PARAMETER.findall(parameters or "")`. The rest of the fix stands. Add the case `(f'<{URL}?q=<x>; rel="next"', {"next": URL + "?q=<x"})` to the test. One more trade-off: `title="bad; rel="next"`, with an unclosed quote, gives `next` today and nothing after; the RFC's own algorithm does the same. The `REL="Next"` case already fails on the snapshot, so it covers the `re.IGNORECASE` mutation only once the fix is in. This finding owns the change for messages.response-02.

**First proposal:**

Split an entry from its parameters, then read the parameters one at a time. This also fixes messages.response-02.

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

**Trade-offs and behavior changes:**

`Response.links` is public. A caller looking up a relation by its original capitals would have to use lowercase. An unclosed quote now takes the rest of the header with it. The patterns are not part of the public interface.

### Test

Mutating the module also shows that no test checks a relation's or `REL`'s case, or that the first of two equal relations wins (`re.IGNORECASE` -> `0`, and `setdefault` -> plain assignment, each left 1603 tests passing).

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

The hunt named no test file. `endpoint/tests/test_messages.py` is where tests of this code are now.

### Verified

revised -- all four misreadings reproduced and the RFC 8288 quotes are right; the first pattern breaks a URL that works today

## messages.response-02: A hostile `Link` header makes `links` take seconds

- Severity: low
- Type: performance
- Where: `endpoint/src/endpoint/messages/response.py:40`. `LINK_PATTERN`, line 40
- Files: `endpoint/src/endpoint/messages/response.py`, `endpoint/tests/test_messages.py`
- Depends: messages.response-01
- Status: open
- Question: none
- Note: none

### Problem

The URL part, `<([^>]*)>`, may itself contain `<`. For a header of many `<` and no `>`, every `<` scans to the end, so the time grows with the square of the length. It holds up the caller, or the whole event loop of an async client. Only a server the client already talks to can do it, and only where `links` is read.

### Evidence

The header also passes through the real HTTPX transport. A loopback server sending `"<" * 32000` as its `Link` header made one `pages()` walk with `links.get("next")` take 4.0 s, against 0.02 s with the fix.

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

**Shared by every finding in this report:**

All fixes below were applied together to one copy. The full suite (`tests` and
`examples`) passes there on Python 3.14 and 3.12, and ruff and mypy pass on the
module. Each script ran with `PYTHONPATH` set to the snapshot's `src`.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/response.py:39-41`:

```python

LINK_PATTERN = re.compile(
    r"<([^>]*)>[^<]*?;\s*rel=(?:\"([^\"]*)\"|([^\s;,\"]+))",
```

### Context

- **Callers:** `LINK_PATTERN` is not used elsewhere in the package by name. Found by searching for the name.

### Fix

**Decided when all findings were combined. This wins over the rest:**

- messages.response-01 and -02. Chosen: The corrected pattern of -01. Why: The pattern in -02 breaks a URL that holds `<`.

**The verifier's correction. It wins over the first proposal below:**

Fixed by messages.response-01, with the corrected pattern given there. Do not use `[^<>]*`: its trade-off is not "None", since it breaks a URL holding `<`. With the corrected pattern, the slowest of twelve hostile shapes of about 64,000 characters took 0.03 s. Merge this finding into messages.response-01 and keep its test.

**First proposal:**

The patterns in messages.response-01. Alone, changing `[^>]*` to `[^<>]*` in the first group is the part that matters.

**Trade-offs and behavior changes:**

None. `<` is not allowed in a URL.

### Test

`Response(200, {"Link": "<" * 100_000}).links == {}`. It would take over half a minute without the fix. No time limit is needed in the test.

The hunt named no test file. `endpoint/tests/test_messages.py` is where tests of this code are now.

### Verified

revised -- reproduced (0.9 s at 16,000 characters, growing with the square), but it needs no change of its own

## messages.response-03: An oversized number in a date header raises `OverflowError`

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/messages/response.py:227`, `endpoint/src/endpoint/messages/response.py:120`. `read_http_date`, line 227; reached by `Response.retry_after`, line 120
- Files: `endpoint/src/endpoint/messages/response.py`, `endpoint/tests/test_messages.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The docstring promises `None` for a value that is not a date. `parsedate_to_datetime` raises `OverflowError`, not `ValueError`, when a number in it does not fit a C integer. A bad `Retry-After`, or a bad `Date` beside a dated one, then breaks the retry policy: the caller gets a raw `OverflowError` instead of a retry or a status error. `RateLimitReset` reads `Date` with the same function. Servers rarely send this.

### Evidence

With `Items.x` declared as `@operation.get("/x") def x(self) -> dict: ...` on the client above:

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

**Shared by every finding in this report:**

All fixes below were applied together to one copy. The full suite (`tests` and
`examples`) passes there on Python 3.14 and 3.12, and ruff and mypy pass on the
module. Each script ran with `PYTHONPATH` set to the snapshot's `src`.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/response.py:119-121`:

```python
    @property
    def retry_after(self) -> float | None:
        """Return the ``Retry-After`` delay in seconds, or `None`.
```

`endpoint/src/endpoint/messages/response.py:226-228`:

```python

def read_http_date(value: str) -> datetime | None:
    """Return an HTTP date header's moment, or `None` if it is not one."""
```

### Context

- **Callers:** `read_http_date` is used at `endpoint/src/endpoint/messages/response.py:132`; `Response` is used at `endpoint/src/endpoint/auth/renewable.py:37`, `endpoint/src/endpoint/engine/attempts.py:110`, `endpoint/src/endpoint/engine/entries.py:15`, `endpoint/src/endpoint/engine/entries.py:27`, `endpoint/src/endpoint/engine/entries.py:37`, `endpoint/src/endpoint/engine/failures.py:32`, `endpoint/src/endpoint/engine/failures.py:53`, `endpoint/src/endpoint/engine/failures.py:58` and 45 more places. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_messages.py`, `endpoint/tests/test_core.py`, `endpoint/tests/test_reliability.py`, `endpoint/tests/test_sessions.py`.

### Fix

```python
    except (ValueError, OverflowError):
        return None
```

**Trade-offs and behavior changes:**

None.

### Test

```python
@pytest.mark.parametrize("value", [
    "Mon, 01 Jan 99999999999 00:00:00 GMT",
    "Mon, 01 Jan 2024 00:00:00 +9999999999999999",
])
def test_a_date_too_large_reads_as_absent(value):
    assert Response(429, {"retry-after": value}).retry_after is None
```

The hunt named no test file. `endpoint/tests/test_messages.py` is where tests of this code are now.

### Verified

confirmed -- both dates raise `OverflowError` on 3.12 and 3.14; the fix gives the retry and then the status error, and the tests pass

## messages.response-04: `text()` lets a raw error out for some charsets

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/messages/response.py:159`, `endpoint/src/endpoint/messages/text.py:26`. `Response.text`, line 159. The cause is in `decode_text`, `messages/text.py` line 26
- Files: `endpoint/src/endpoint/messages/response.py`, `endpoint/src/endpoint/messages/text.py`, `endpoint/tests/test_messages.py`
- Depends: messages.text-01
- Status: open
- Question: none
- Note: none

### Problem

`text()` promises `ResponseDecodingError` for a body it cannot read. Python's `undefined` codec raises plain `UnicodeError`, and a charset name holding a NUL raises `ValueError`. `decode_text` catches neither. A `str` operation on a response labelled `charset=undefined` therefore fails with an error that is not one of Endpoint's own. Such a label is rare.

### Evidence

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

**Shared by every finding in this report:**

All fixes below were applied together to one copy. The full suite (`tests` and
`examples`) passes there on Python 3.14 and 3.12, and ruff and mypy pass on the
module. Each script ran with `PYTHONPATH` set to the snapshot's `src`.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/response.py:158-160`:

```python

    def text(self, encoding: str | None = None) -> str:
        """Return the body decoded as text.
```

`endpoint/src/endpoint/messages/text.py:25-27`:

```python
        return content.decode("utf-8-sig" if is_utf8 else named)
    except (UnicodeDecodeError, LookupError) as exc:
        raise ResponseDecodingError(
```

### Context

- **Callers:** `Response` is used at `endpoint/src/endpoint/auth/renewable.py:37`, `endpoint/src/endpoint/engine/attempts.py:110`, `endpoint/src/endpoint/engine/entries.py:15`, `endpoint/src/endpoint/engine/entries.py:27`, `endpoint/src/endpoint/engine/entries.py:37`, `endpoint/src/endpoint/engine/failures.py:32`, `endpoint/src/endpoint/engine/failures.py:53`, `endpoint/src/endpoint/engine/failures.py:58` and 45 more places; `decode_text` is used at `endpoint/src/endpoint/codecs/csv_codec.py:33`, `endpoint/src/endpoint/codecs/form_codec.py:37`, `endpoint/src/endpoint/messages/response.py:174`. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_messages.py`, `endpoint/tests/test_core.py`, `endpoint/tests/test_reliability.py`, `endpoint/tests/test_sessions.py`.

### Fix

**Decided when all findings were combined. This wins over the rest:**

- engine.exchange-01 also fixes engine.hops-01, and messages.text-01 fixes messages.response-04. Keep the tests of all four.
- messages.lines-E1 (now messages.text-01), messages.response-04 and messages.text-01. Chosen: messages.text-01, catching `ValueError`. Why: The narrower forms still let one error out.

**The verifier's correction. It wins over the first proposal below:**

Fixed by messages.text-01. No code change belongs to this finding. Its test stays useful and goes with that entry.

**First proposal:**

In `messages/text.py`. `UnicodeDecodeError` and `UnicodeError` are both `ValueError`:

```python
    except (ValueError, LookupError) as exc:
```

**Trade-offs and behavior changes:**

None. If the review of `messages.text` reports this too, merge the two.

### Test

```python
@pytest.mark.parametrize("charset", ["undefined", "a\0b"])
def test_an_unusable_charset_is_a_decoding_error(charset):
    with pytest.raises(ResponseDecodingError):
        Response(200, {}, b"x").text(charset)
```

The hunt named no test file. `endpoint/tests/test_messages.py` is where tests of this code are now.

### Verified

revised -- real, but the change is in another module and has another owner

## messages.response-05: No test covers a date without a time zone

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/messages/response.py:233`. `read_http_date`, line 233
- Files: `endpoint/tests/test_messages.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`parsedate_to_datetime` returns a date with no zone for text with none, or with `-0000`. The last line makes it UTC. If that were lost, `retry_after` would raise `TypeError` when it compares the two dates. Nothing would notice.

### Evidence

In a copy, `return moment if moment.tzinfo else moment.replace(tzinfo=UTC)` was changed to `return moment`. `pytest tests` still gave `1603 passed, 1 skipped`, the same as the unmutated copy. The test below fails on that change with `TypeError`.

**Shared by every finding in this report:**

All fixes below were applied together to one copy. The full suite (`tests` and
`examples`) passes there on Python 3.14 and 3.12, and ruff and mypy pass on the
module. Each script ran with `PYTHONPATH` set to the snapshot's `src`.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 11 | 233 | `moment if moment.tzinfo else moment.replace(tzinfo=UTC)` -> `moment` | full `tests` | survived | messages.response-05 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/messages/response.py:232-233`:

```python
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)
```

### Context

- **Callers:** `read_http_date` is used at `endpoint/src/endpoint/messages/response.py:132`. Found by searching for the name.

### Fix

Add the test. The code is right.

**Trade-offs and behavior changes:**

None.

### Test

```python
@pytest.mark.parametrize("zone", ["", " -0000"])
def test_a_date_without_a_zone_is_utc(zone):
    response = Response(429, {
        "retry-after": f"Wed, 21 Oct 2026 07:28:00{zone}",
        "date":        "Wed, 21 Oct 2026 07:27:30 GMT",
    })
    assert response.retry_after == 30
```

The hunt named no test file. `endpoint/tests/test_messages.py` is where tests of this code are now.

### Verified

confirmed -- the mutant passes the full suite on 3.14, and both cases of the proposed test fail on it

## messages.response-06: An empty `Content-Type` is not treated as unlabelled

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/messages/response.py:102-107`. `Response.media_type`, lines 102-107
- Files: `endpoint/src/endpoint/messages/response.py`, `endpoint/tests/test_messages.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`Response.media_type` (`messages/response.py`, lines 102-107) returns `""`, not `None`, when the header is present but empty. `check_media_type` says "An unlabelled body passes", but `""` is not in its list. So an operation with a declared `media_type` raises `ResponseDecodingError` ("... but the response is " with nothing after it) for a body it accepts when the header is missing. `httpx2` delivers an empty header as `""`. A server that sends one is rare.

### Evidence

Script:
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

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/response.py:101-108`:

```python
    @property
    def media_type(self) -> str | None:
        """Return the ``Content-Type`` without its parameters, or `None`."""
        header = self.headers.get("content-type")
        if header is None:
            return None
        return bare_media(header)

```

### Context

- **Callers:** `Response` is used at `endpoint/src/endpoint/auth/renewable.py:37`, `endpoint/src/endpoint/engine/attempts.py:110`, `endpoint/src/endpoint/engine/entries.py:15`, `endpoint/src/endpoint/engine/entries.py:27`, `endpoint/src/endpoint/engine/entries.py:37`, `endpoint/src/endpoint/engine/failures.py:32`, `endpoint/src/endpoint/engine/failures.py:53`, `endpoint/src/endpoint/engine/failures.py:58` and 45 more places. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_messages.py`, `endpoint/tests/test_core.py`, `endpoint/tests/test_reliability.py`, `endpoint/tests/test_sessions.py`.

### Fix

**The verifier's correction. It wins over the first proposal:**

The entry has no test. Add:

```python
def test_an_empty_content_type_is_unlabelled():
    assert Response(200, {"content-type": ""}).media_type is None
```

### Test

See the correction or evidence above for the test, if one was written.

The hunt named no test file. `endpoint/tests/test_messages.py` is where tests of this code are now.

### Verified

confirmed -- output rerun on 3.12 and 3.14; no messages.response finding covers it; `or None` passes the suite

First reported as messages.media-E1, from `messages.media`.

## Considered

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

Every mutation tried is in `../original/modules/messages.response.md`.

## Minor

- none

## Unproven

Checked later. `../original/unproven.md` has the results, and `findings.md` what is left.

* How many real APIs send the header forms in messages.response-01. The RFC allows them, but no real service was called. Captured headers from more APIs would settle whether the severity should be higher or lower.
  - Verifier: not settled; no real service was called. The severity stays medium, because the result is lost pages with no error.
