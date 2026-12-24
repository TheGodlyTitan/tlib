# Module: operations.pages

- Stage: verified
- File: endpoint/src/endpoint/operations/pages.py

## operations.pages-01: A walk can drop, or wrongly repeat, a header built from a one-shot iterator

- Severity: medium
- Type: bug
- Where: `endpoint/src/endpoint/operations/pages.py:135-179`, `open_generators`, `used_headers`, `restore_headers`; `endpoint/src/endpoint/operations/base.py:357-387`, `page_calls`
- Files: `endpoint/src/endpoint/operations/pages.py`, `endpoint/src/endpoint/operations/base.py`, `endpoint/tests/test_binding.py`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

Known as U-50 and U-51. A caller passes `map(...)` or `iter(...)` for a header with an `encoder=` and walks the pages. Page 2 onward sends the header empty, with no error. An idempotency key given this way as a generator is instead repeated on every page.

- **Actual:** `map`, `iter(list)` and custom iterators send `''` from page 2, and so does a generator when `next_page` returns new `options`. A generator's `Idempotency-Key` goes out on every page.
- **With messages.options-01:** Once an empty key is refused and this is not fixed, a `POST` walk whose key header is a `map`, an `iter` or a plain generator raises `RequestValidationError` on page 2. The generator walk works today.
- **Expected:** Every page is sent the argument, as the comment at `base.py:349` says and a generator already gets. `endpoint/docs/guides/pagination.md`: "An idempotency key covers the first page only, however it was given."
- **Who meets it:** A caller whose header lists several values (`fields=map(str, ids)`). The API answers pages 2+ as if the header were absent, so the items differ with no error. The key half needs a key built from a generator, which is contrived.

### Evidence

```python
from typing import Annotated, Any
from endpoint import Client, Header, RequestOptions, Resource, Response, mount, operation
from endpoint.testing import MockTransport

def two(page, sent): return {"n": 2} if sent["n"] == 1 else None
def opts(page, sent): return {"n": 2, "options": RequestOptions(timeout=1)} if sent["n"] == 1 else None
Fields = Annotated[Any, Header("X-F", encoder=",".join)]
Key    = Annotated[Any, Header("Idempotency-Key", encoder="".join)]

class Items(Resource[dict]):
    @operation.get("/", next_page=two)
    def walk(self, f: Fields, n: int = 1) -> dict: ...
    @operation.get("/", next_page=opts)
    def opted(self, f: Fields, n: int = 1, options: RequestOptions | None = None) -> dict: ...
    @operation.post("/", next_page=two)
    def post(self, key: Key, n: int = 1) -> dict: ...

class Api(Client):
    HOST = "https://a.test"
    IDEMPOTENCY_HEADER = "Idempotency-Key"
    @mount(path="/i")
    def items(self) -> Items: ...

def sent(name, value, header="X-F"):
    t = MockTransport(fallback=lambda r: Response(200, {"Content-Type": "application/json"}, b"{}", r))
    list(getattr(Api(transport=t).items, name).pages(value))
    return [call.headers.get(header) for call in t.calls]

print("map         ", sent("walk", map(str, [1, 2])))
print("iter(list)  ", sent("walk", iter(["a", "b"])))
print("generator   ", sent("walk", (c for c in "ab")))
print("new options ", sent("opted", (c for c in "ab")))
print("key, gen    ", sent("post", (c for c in "k1"), "Idempotency-Key"))
print("key, iter   ", sent("post", iter("k1"), "Idempotency-Key"))
```

```text
map          ['1,2', '']
iter(list)   ['a,b', '']
generator    ['a,b', 'a,b']
new options  ['a,b', '']
key, gen     ['k1', 'k1']
key, iter    ['k1', '']
```

Run on Python 3.12.10 and 3.14.3 with httpx2 2.18.1; the output is the same on both.

### Cause

One cause: a one-shot header argument is encoded again on each later page, and only some spent ones are noticed.

- `open_generators` (`pages.py:143`) keeps `GeneratorType` values only, because only a generator says whether it ended. Any other iterator is encoded again when spent, giving `''`.
- `page_calls` restores the first page's text only while `next_page` returns the same `options` object (`base.py:386`), so new options lose it even for a generator.
- `used_headers` (`pages.py:148`) does not leave out the idempotency header, so `restore_headers` copies page 1's key over page 2's. `renew_key` then does nothing, since `request.idempotency_key` is `''` and not page 1's.

### Context

- **Callers:** `BaseOperation.page_calls` only, used by `.pages` and `.items` of both callers (`blocking.py:74`, `awaited.py:74`).
- **Same fault elsewhere:** Blocking and async, `.pages` and `.items` are all affected (same generator). A walk that follows links is not: `url_call` keeps page 1's headers and drops the key. Query arguments are not: they are read into a list (`base.py:351-354`).
- **Must keep working:** `test_every_page_of_a_walk_is_sent_an_iterator_header`, `test_a_header_encoder_taking_one_item_a_page_goes_on_through_a_walk` (`encoder=next` on `iter("ab")`) and `test_a_header_encoder_taking_part_of_a_generator_a_page_does_not_start_over` in `endpoint/tests/test_binding.py`. So a header argument must not be read into a list up front. An options header must still win over the restored one.
- **Useful:** messages.options-01 (in this run) makes an empty key raise `RequestValidationError`. With it and without this fix, a `POST` walk whose key header is a `map` or `iter` would fail on page 2; this fix gives a fresh key there. The two touch no common file.

### Fix

In `page_calls`:

1. Walk a built-in or `itertools` iterator (`map`, `zip`, `list_iterator`, `chain`) through a generator, so the existing generator logic sees it end. Partial reading (`next`, `islice`) still works.
2. A spent idempotency header is not restored: set its argument to `None`, so the later page gets a new key as any other does.
3. Restore under new options too, leaving out only the headers either options object sets.

```python
# pages.py: `Iterator` and `RequestOptions` become runtime imports, `tracked` joins `__all__`
def tracked(value: object) -> object:
    """Return an iterator of the standard library as a generator.

    A generator tells whether it has ended. Any other value is left as it
    is, since an encoder may call its methods.
    """
    if (isinstance(value, Iterator) and not isinstance(value, GeneratorType)
            and type(value).__module__ in ("builtins", "itertools")):
        return (item for item in value)
    return value

def restore_headers(call, used, sent, options):
    named = {
        name.lower() for each in options if isinstance(each, RequestOptions)
        for name in each.headers
    }
    kept = {
        wire: text for name, value, wire, text in used
        if sent[name] is value and wire.lower() not in named
    }
    return replace(call, request=call.request.with_headers(kept))

# base.py, page_calls, before open_generators
for spec in binding.headers:
    if spec.marker.encoder is not None:
        sent[spec.name] = tracked(sent[spec.name])
...
header = runtime.idempotency_header
# A key covers the first page, so a spent one is not sent again.
for spent in [
    each for each in used
    if header is not None and each[2].lower() == header.lower()
]:
    used.remove(spent)
    sent[spent[0]] = None
...
current = sent.get(binding.options or "")
call    = restore_headers(call, used, sent, (options, current))
```

- **Tried:** Yes, with messages.options-01 applied too, 3.12 and 3.14, `.pages` and `.items`, blocking and async, with and without new `options`: `map`, `iter`, generator and `chain` send the value on all three pages, and as a `POST` key send a new key on pages 2 and 3. Without this fix each of those keys raises on page 2. Full suite, ruff, mypy and pyright clean with all this area's fixes.
- **Behavior changes:** In a walk, such a header encoder and `next_page` receive a generator in place of the `map` or `list_iterator`. A spent key argument reads `None` in `sent`. Single calls and other types are unchanged.
- **Trade-offs:** A file or a custom iterator class still sends `''` from page 2, and as a `POST` key raises on page 2 once messages.options-01 is in: whether it has ended cannot be asked without risking what its encoder reads.
- **Rejected:** Wrapping any iterator with no public names, the first version of this fix: a class with `__str__` or `__len__` then changes on page 1 (`encoder=str` sent `<generator object ...>`, `len` raised `TypeError`), and `itertools.chain` was missed for its `from_iterable`. `sent[name] = [*value]`, as for query arguments: it breaks `encoder=next` and `islice`, which two tests hold. Refusing iterators on a walk: `encoder=next` works today.

### Test

In `endpoint/tests/test_binding.py`, beside `test_every_page_of_a_walk_is_sent_an_iterator_header`: parametrize it over a generator, `map`, `iter(list)` and `itertools.chain`, both modes; add a walk whose `next_page` returns new `options`; add a `POST` walk with each as the key and assert a different key on each page.

### Verified

Ran the script on 3.12 and 3.14: the output is as shown. Also `chain` and a custom class: `''` from page 2. **Changed the fix**: it wraps by the type's module, since the first one altered page 1 for a custom iterator and missed `itertools.chain`. Added the plain generator key failing under messages.options-01, which therefore depends on this finding.

## operations.pages-02: Pages reached through a next link are sent without the client's query parameters

- Severity: medium
- Type: contract
- Where: `endpoint/src/endpoint/operations/pages.py:74`, `url_call`; `endpoint/docs/guides/clients.md:22`
- Files: `endpoint/docs/guides/clients.md`
- Depends: none
- After: none
- Question: Today a page reached through a next link (and `client.follow`) goes without `QUERY_PARAMS` and client `params=`, so an API key kept there is missing from page 2 and that page fails unless the link repeats it. Choose: (A) correct the clients guide only, so such a key must move to `ApiKeyAuth(..., "query")`, which is still added; (B) add the missing ones to same-origin links, which changes links that work today, may break a signed link and makes a walk differ from `follow`; (C) a client setting for it, a new public name. Recommended: A, a link is sent as the API wrote it, and `ApiKeyAuth` already covers a key.
- Note: none
- Verdict: confirmed

### Problem

Known as U-45, the owner's decision. A client declares `QUERY_PARAMS`, and a listing walks by the API's next link. Page 2 goes without them unless the link repeats them, though the clients guide says they are sent with every request.

- **Actual:** Page 1 sends `lang` and `units`; page 2 and `client.follow` send neither. A credential from `ApiKeyAuth(..., "query")` is still added.
- **Expected:** `endpoint/docs/guides/clients.md:22` ("Sent with every request"). `endpoint/docs/guides/pagination.md` "What every page shares" and the `url_call` docstring say the opposite.
- **Who meets it:** A client with a format, language or units parameter whose API does not echo it into its links: pages 2+ come back in another format (visible) or language (silent). `examples/congress` is safe, its links carry `format=json`.

### Evidence

```python
from endpoint import Client, Resource, Response, mount, operation
from endpoint.testing import MockTransport

class Items(Resource[dict]):
    @operation.get("/", next_page=lambda page, sent: page.get("next"))
    def list(self) -> dict: ...

class Api(Client):
    HOST = "https://a.test"
    QUERY_PARAMS = {"lang": "fr"}
    @mount(path="/i")
    def items(self) -> Items: ...

def page(r):
    body = b"{}" if "p=2" in r.url else b'{"next": "?p=2"}'
    return Response(200, {"Content-Type": "application/json"}, body, r)

t = MockTransport(fallback=page)
api = Api(transport=t, params={"units": "si"})
list(api.items.list.pages())
api.follow("/i?p=2", dict)
for call in t.calls:
    print(call.url[14:], dict(call.query_map))
```

```text
/i {'lang': ['fr'], 'units': ['si']}
/i?p=2 {'p': ['2']}
/i?p=2 {'p': ['2']}
```

Run on Python 3.12.10 and 3.14.3 with httpx2 2.18.1; the output is the same on both.

### Cause

`url_call` sets `params=()` (`pages.py:74`), and `build_call` built the client's defaults into `params`. `follow_call` passes `defaults=False` for the same reason (`engine/requests.py`, "a URL an API supplied is sent exactly as given"). The guide row was written for calls Endpoint addresses itself.

### Context

- **Callers:** `page_calls` (`base.py:376`) only. `client.follow` and `client.request` to another origin also leave the defaults out.
- **Same fault elsewhere:** The same with `.items` and in async mode (checked). A mapping from `next_page` keeps the parameters, since the call is rebuilt.
- **Must keep working:** `test_a_next_url_is_resolved_and_keeps_the_calls_settings` and `test_page_identity.py`. A foreign origin must never get them: `params=` often holds an API key.
- **Useful:** Choices:
  - **A. Guide only.** No behavior change. Cost: a user whose API drops the parameter must read it in `next_page` and return a mapping, or a URL with it added.
  - **B. Send the missing ones to same-origin links.** Tried: about 12 lines in `page_calls`, the suite passes. Cost: a signed or pre-signed link on the client's origin gets extra parameters and may be refused; `follow` then differs from a walk; links that work today change.
  - **C. A client setting.** Cost: a new public name for both clients, its docs and `public_interface.txt`, with no user asking for it.

  operations.pages-01 of hunt 001 already chose A for `options.params`.

### Fix

For A, split the guide's row: `HEADERS` is sent on link pages and keeps its words. For B, in `page_calls` after `url_call`, only where `same_origin(first.request.url, target)`: set `params` to the `runtime.query_params` pairs whose name the link's query lacks; that also changes `operations/base.py`, the pagination guide and the `url_call` docstring.

```python
| `HEADERS` | empty | Sent with every request |
| `QUERY_PARAMS` | empty | Sent with every request Endpoint addresses; a URL an API gave, such as a next link, is sent as written. Keep an API key in `ApiKeyAuth` |
```

- **Tried:** A: words only. B: yes in a scratch copy; a key in `QUERY_PARAMS` then reaches page 2, the full suite passes on 3.14.
- **Behavior changes:** A: none. B: same-origin link pages carry more parameters, a link with its own signature included.
- **Trade-offs:** A: the parameters stay absent from link pages.
- **Rejected:** Sending them to every link: it would give an API key in `params=` to any host a response names.

### Test

A: none, words only; `test_a_next_url_is_resolved_and_keeps_the_calls_settings` can assert the absence with a client `params=`. B: in `endpoint/tests/test_pages.py`, a link walk asserts the parameter is on a same-origin page 2, is not doubled when the link names it, and is absent on a foreign one.

### Verified

Ran the script on 3.12 and 3.14. Ran a key in `QUERY_PARAMS` over `HTTPXTransport`: page 2 raises `AuthenticationError`; with `ApiKeyAuth` in the query it succeeds. **Changed the question** to state today's behavior, the three choices and the key; the guide row now keeps `HEADERS` apart.

## operations.pages-03: Nothing tests that a later page's own header wins over the first page's

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/operations/base.py:386`, `page_calls`; `endpoint/src/endpoint/operations/pages.py:176`, `restore_headers`
- Files: `endpoint/tests/test_binding.py`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

Known as U-52. A walk copies the first page's generator header onto later pages, except where `next_page` replaced the argument or the options. Removing either exception passes the whole suite.

- **Actual:** Both mutants: 3023 passed on 3.12, 3031 on 3.14. The script prints `['a,b', 'a,b']` for `opted` without the first guard, and for `swapped` without the second.
- **Expected:** A test fails if a header `next_page` chose is overwritten by a stale one.
- **Who meets it:** An SDK author whose `next_page` changes a header argument or option; a change here would send the old value with no error.

### Evidence

```python
from typing import Annotated, Any
from endpoint import Client, Header, RequestOptions, Resource, mount, operation
from endpoint.testing import MockTransport, Route

def opts(page, sent):
    if sent["n"] == 1:
        return {"n": 2, "options": RequestOptions(headers={"X-F": "new"})}

def swap(page, sent):
    return {"n": 2, "f": ["z"]} if sent["n"] == 1 else None

Fields = Annotated[Any, Header("X-F", encoder=",".join)]

class Items(Resource[dict]):
    @operation.get("/", next_page=opts)
    def opted(self, f: Fields, n: int = 1, options: RequestOptions | None = None) -> dict: ...
    @operation.get("/", next_page=swap)
    def swapped(self, f: Fields, n: int = 1) -> dict: ...

class Api(Client):
    HOST = "https://a.test"
    @mount(path="/i")
    def items(self) -> Items: ...

for name in ("opted", "swapped"):
    t = MockTransport([Route.json("GET", "/i", {})])
    list(getattr(Api(transport=t).items, name).pages(f=(c for c in "ab")))
    print(name, [call.headers["X-F"] for call in t.calls])
```

```text
opted ['a,b', 'new']
swapped ['a,b', 'z']
```

Run on Python 3.12.10 and 3.14.3 with httpx2 2.18.1; the output is the same on both.

### Cause

No test walks a generator header with a `next_page` that returns new `options` or a new value for that argument.

### Context

- **Callers:** `restore_headers` is called from `page_calls` only.
- **Same fault elsewhere:** Blocking and async share `page_calls`; one test in one mode covers the guard.
- **Must keep working:** operations.pages-01 rewrites the first guard (`is options`) as a check of header names; these two tests hold before and after it, as run on both.
- **Useful:** The existing walk tests at `test_binding.py:844-898`.

### Fix

Add the two walks above as one test.

- **Tried:** Yes: the script prints the expected output on the snapshot and on the operations.pages-01 fix, and differs under each mutant.
- **Behavior changes:** none
- **Trade-offs:** none
- **Rejected:** none

### Test

The script above as a test, asserting `['a,b', 'new']` and `['a,b', 'z']`.

### Verified

Removed each guard in turn: the full suite passes on 3.12 and 3.14 without the new test, and the matching case of the test fails with the guard gone and passes with it. It still passes on the operations.pages-01 fix and still fails there with the header-name check removed.

## Checked

- Every problem looked at here became a finding or proved wrong.
