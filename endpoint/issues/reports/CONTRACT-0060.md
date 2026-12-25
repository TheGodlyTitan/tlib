---
id: CONTRACT-0060
title: "Pages reached through a next link are sent without the client's query parameters"
type: contract
severity: medium
status: fixed
where: "src/endpoint/operations/pages.py:74"
symbol: "url_call"
files:
  - "docs/guides/clients.md"
depends: []
after: []
known_as:
  - "HUNT-002/operations.pages-02"
question: "Today a page reached through a next link (and `client.follow`) goes without `QUERY_PARAMS` and client `params=`, so an API key kept there is missing from page 2 and that page fails unless the link repeats it. Choose: (A) correct the clients guide only, so such a key must move to `ApiKeyAuth(..., \"query\")`, which is still added; (B) add the missing ones to same-origin links, which changes links that work today, may break a signed link and makes a walk differ from `follow`; (C) a client setting for it, a new public name. Recommended: A, a link is sent as the API wrote it, and `ApiKeyAuth` already covers a key."
answer: "recommended"
note: ""
commits:
  - "7c4bdd6e1a250083b0e30e0ce64f1244e90e74e0"
duplicate_of: ""
---

## Problem

Known as U-45, the owner's decision. A client declares `QUERY_PARAMS`, and a listing walks by the API's next link. Page 2 goes without them unless the link repeats them, though the clients guide says they are sent with every request.

- **Actual:** Page 1 sends `lang` and `units`; page 2 and `client.follow` send neither. A credential from `ApiKeyAuth(..., "query")` is still added.
- **Expected:** `endpoint/docs/guides/clients.md:22` ("Sent with every request"). `endpoint/docs/guides/pagination.md` "What every page shares" and the `url_call` docstring say the opposite.
- **Who meets it:** A client with a format, language or units parameter whose API does not echo it into its links: pages 2+ come back in another format (visible) or language (silent). `examples/congress` is safe, its links carry `format=json`.

## Evidence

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

## Cause

`url_call` sets `params=()` (`pages.py:74`), and `build_call` built the client's defaults into `params`. `follow_call` passes `defaults=False` for the same reason (`engine/requests.py`, "a URL an API supplied is sent exactly as given"). The guide row was written for calls Endpoint addresses itself.

## Context

- **Callers:** `page_calls` (`base.py:376`) only. `client.follow` and `client.request` to another origin also leave the defaults out.
- **Same fault elsewhere:** The same with `.items` and in async mode (checked). A mapping from `next_page` keeps the parameters, since the call is rebuilt.
- **Must keep working:** `test_a_next_url_is_resolved_and_keeps_the_calls_settings` and `test_page_identity.py`. A foreign origin must never get them: `params=` often holds an API key.
- **Useful:** Choices:
  - **A. Guide only.** No behavior change. Cost: a user whose API drops the parameter must read it in `next_page` and return a mapping, or a URL with it added.
  - **B. Send the missing ones to same-origin links.** Tried: about 12 lines in `page_calls`, the suite passes. Cost: a signed or pre-signed link on the client's origin gets extra parameters and may be refused; `follow` then differs from a walk; links that work today change.
  - **C. A client setting.** Cost: a new public name for both clients, its docs and `public_interface.txt`, with no user asking for it.

  operations.pages-01 of hunt 001 already chose A for `options.params`.

Legacy HUNT-002/operations.pages-02 · local/endpoint/hunts/002/findings.md:76 · local/endpoint/hunts/002/modules/operations.pages.md:155

`endpoint/src/endpoint/operations/pages.py:74`, `url_call`; `endpoint/docs/guides/clients.md:22`

Baseline 6d97b68b0d02. Recorded outcome fixed. Legacy commits 7c4bdd6.

HUNT-001/U-45 · remaining.md:262 · **U-45**, `operations.pages`: `QUERY_PARAMS` is not sent on pages reached through a link, though `docs/guides/clients.md` says it is sent with every request; the pagination guide and the `url_call` docstring now describe the present behaviour (operations.pages-01), so either those or the clients guide must change. From operations.pages-01.

## Fix

For A, split the guide's row: `HEADERS` is sent on link pages and keeps its words. For B, in `page_calls` after `url_call`, only where `same_origin(first.request.url, target)`: set `params` to the `runtime.query_params` pairs whose name the link's query lacks; that also changes `operations/base.py`, the pagination guide and the `url_call` docstring.

```python
| `HEADERS` | empty | Sent with every request |
| `QUERY_PARAMS` | empty | Sent with every request Endpoint addresses; a URL an API gave, such as a next link, is sent as written. Keep an API key in `ApiKeyAuth` |
```

- **Tried:** A: words only. B: yes in a scratch copy; a key in `QUERY_PARAMS` then reaches page 2, the full suite passes on 3.14.
- **Behavior changes:** A: none. B: same-origin link pages carry more parameters, a link with its own signature included.
- **Trade-offs:** A: the parameters stay absent from link pages.
- **Rejected:** Sending them to every link: it would give an API key in `params=` to any host a response names.

## Test

A: none, words only; `test_a_next_url_is_resolved_and_keeps_the_calls_settings` can assert the absence with a client `params=`. B: in `endpoint/tests/test_pages.py`, a link walk asserts the parameter is on a same-origin page 2, is not doubled when the link names it, and is absent on a foreign one.

## Verified

Ran the script on 3.12 and 3.14. Ran a key in `QUERY_PARAMS` over `HTTPXTransport`: page 2 raises `AuthenticationError`; with `ApiKeyAuth` in the query it succeeds. **Changed the question** to state today's behavior, the three choices and the key; the guide row now keeps `HEADERS` apart.
