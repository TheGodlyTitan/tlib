---
id: SECURITY-0002
title: "With an auth that picks between several keys, one user's page can be cached as another's"
type: security
severity: serious
status: fixed
where: "src/endpoint/engine/exchange.py:142"
symbol: "answers_key"
files:
  - "src/endpoint/engine/exchange.py"
  - "tests/test_execution.py"
  - "docs/guides/reliability.md"
depends: []
after: []
known_as:
  - "HUNT-002/engine.exchange-02"
question: "Revalidation signs a request again to save traffic for an auth whose signature covers `If-None-Match`, and that lets an auth that varies its key store one user's page as another's. Should Endpoint (a) drop that, so the cache no longer helps such signatures, (b) keep it but compare the known credential headers and the query first, which leaves the leak for a key in another header, or (c) keep it and document that `apply` must give one credential per call? Recommended: (a), because results stay right, it removes code, and a signature with a time or random number in it was never reused anyway."
answer: "recommended"
note: "Answer (a) goes against learning l-048d512e, which kept this branch to save a request; replace the learning with the fix"
commits:
  - "b9fc1f0c6182dc4631c052542d190e6f2eceec22"
  - "0b56149377e5a171e126ce0f42c3d220ed1571c8"
duplicate_of: ""
---

## Problem

An auth picks one of several API keys for each request, to spread the load. Its client shares a cache with a client that uses only one of those keys. A page fetched with one key can be stored under the other, and the second client is then given it.

- **Actual:** ada, who uses only her own key, reads bob's page.
- **Expected:** "A response is stored, or a stored body used, only where the request it answers is the one the key was made from" (docstring of `exchange`).
- **Who meets it:** A custom `Auth`, which the authentication guide invites, whose `apply` can return different credentials for one call, such as `random.choice(keys)`. It also needs a shared store, users with different pages, and ETags that repeat between them. Rare, but reachable, silent, and it gives away private data, which the scale calls serious. An auth that takes its keys in turn did not trigger it with two or three different keys, but did with a weighted turn such as ada, bob, bob.

## Evidence

```python
import asyncio, random, httpx2
from endpoint import AsyncClient, Client
from endpoint.cache import MemoryCache
from endpoint.transports import AsyncHTTPXTransport, HTTPXTransport

HOST    = "https://api.test"
version = "1"

def server(request):
    """Its ETag is the page's version, the same for every user."""
    if request.headers.get("If-None-Match") == version:
        return httpx2.Response(304, headers={"ETag": version})
    return httpx2.Response(200, headers={"ETag": version}, text=request.headers["Authorization"])

class Pool:
    """Spreads calls over several keys."""
    def __init__(self, *keys): self.keys = keys
    def apply(self, request):
        return request.with_headers({"Authorization": random.choice(self.keys)})

def read(auth, cache):
    wire = HTTPXTransport(transport=httpx2.MockTransport(server))
    return Client(HOST, transport=wire, auth=auth, cache=cache).request("GET", "/me", str)

def read_async(auth, cache):
    wire = AsyncHTTPXTransport(transport=httpx2.MockTransport(server))
    return asyncio.run(AsyncClient(HOST, transport=wire, auth=auth, cache=cache).request("GET", "/me", str))

random.seed(1)
for ask, runs in ((read, 2000), (read_async, 500)):
    wrong = 0
    for _ in range(runs):
        cache, version = MemoryCache(), "1"
        ask(Pool("ada"), cache)         # ada's page is stored
        version = "2"
        ask(Pool("ada", "bob"), cache)  # another client, with both keys, shares the store
        wrong += ask(Pool("ada"), cache) == "bob"
    print(f"{ask.__name__}: ada, using only her own key, read bob's page {wrong} times in {runs}")
```

```text
read: ada, using only her own key, read bob's page 135 times in 2000
read_async: ada, using only her own key, read bob's page 30 times in 500
```

The choice is random with a fixed seed. Python 3.14 and 3.12 with httpx2 2.18.1 print the same. The expected rate is 1 in 16.

## Cause

One revalidation calls `apply` four times:

- 1: `exchange` makes the key. Gives ada.
- 2: `follow_hops` signs the request that is sent. Gives bob, so the answer is bob's.
- 3 and 4: `answers_key` signs both requests again (line 142 on) to see whether a signature covers the validator. If 3 gives bob and 4 gives ada, both comparisons hold, and it returns True.

`exchange` then stores bob's body under ada's key. For a 304 it returns ada's stored body as the answer to bob's request. The code takes for granted that `apply` gives the same credential each time.

## Context

- **Known as U-72.**
- **Callers:** `exchange` calls `answers_key` twice: before using a stored body, and before storing one. Both modes share it.
- **Same fault elsewhere:** None. The first comparison in `answers_key` looks at what was really sent, and is safe.
- **Must keep working:** `test_a_redirects_target_is_never_answered_with_another_body`, `test_a_header_named_in_two_cases_does_not_stop_caching` and `test_a_renewed_calls_answer_is_not_kept_for_the_refused_credential`, all in `endpoint/tests/test_execution.py`.
- **Useful:** A changed signature and a changed credential look the same from outside, so no check made after sending can tell them apart.

Legacy HUNT-002/engine.exchange-02 · local/endpoint/hunts/002/findings.md:60 · local/endpoint/hunts/002/modules/engine.exchange.md:164

`endpoint/src/endpoint/engine/exchange.py:142`, `answers_key`

Baseline 6d97b68b0d02. Recorded outcome fixed. Legacy commits b9fc1f0 0b56149.

HUNT-001/U-72 · remaining.md:211 · **U-72**, `engine.exchange`: With an auth whose `apply()` gives a different credential each time it is called, a revalidation can store one credential's body under another's key (before these fixes too; needs a contrived auth). From engine.exchange-01.

## Fix

This is answer (a). Trust only the request that was sent. Delete the second half of `answers_key` and the parameters it alone used (`runtime`, `call`, `request`).

```python
def answers_key(key: str, sent: Request) -> bool:
    headers = {
        name: value for name, value in sent.headers.items()
        if name.lower() != "if-none-match"
    }
    return request_key(replace(sent, headers=headers)) == key
```

Add to the reliability guide that a signature covering `If-None-Match` prevents reuse too.

For answer (b), pass `signed` to `answers_key` and return False before the second half unless `sent` and `signed` have the same URL, params and `CREDENTIAL_HEADERS` values. For answer (c), change only the authentication guide, `endpoint/docs/guides/authentication.md`.

- **Tried:** Yes, (a) and (b), in scratch copies with the other trial fixes. With (a) the script prints 0 in 2000 and 0 in 500, also with the key in an `X-Token` header. The full suite on 3.14 and 3.12 fails only `test_a_signature_covering_the_validator_still_revalidates`, in both modes. With (b) all of `test_execution.py` passes, that test included, and the script prints 0, but with `X-Token` it still prints 135 and 30. Ruff and mypy are clean for both, pyright for (a).
- **Behavior changes:** With (a) and a signature that covers `If-None-Match`, a 304 is followed by a second, plain request: that test's three calls send 5 requests, not 3. Once the page changes, its new version is never stored, so every later call downloads it in full. The results stay right.
- **Trade-offs:** With (a), the cache costs such a signature traffic and saves none. With (b), so does one placed in `Authorization` or in the query.
- **Rejected:** Signing more times to detect a change: a random choice can pass any number of checks. Keeping today's saving for every signature and closing the leak for every auth: a changed signature and a changed key look the same from outside.

## Test

In `endpoint/tests/test_execution.py`, both modes: an auth whose `apply` returns a fixed sequence, ada, bob, bob, ada, on a store holding ada's page, with a transport answering 200 and a new ETag. Then ada's own client reads through a transport that answers 304, and must not get bob's page. Change `test_a_signature_covering_the_validator_still_revalidates` to assert the results and 5 calls, and rename it.

## Verified

- Ran the script on 3.12 and 3.14: the output is as shown. Read the learning and the test: an agent, not the owner, chose the branch, only to save one request per revalidation. No auth in Endpoint, its examples or its guides needs it.
- Kept serious, which the scale gives to any reachable use that weakens security. It needs an unusual auth, so the question offers to document it instead.
- **Changed:** the question now has three choices. Added answer (b), the unstored new version under Behavior changes, the weighted turn, and the guide to Files.
- **Removed `Depends: engine.exchange-01`.** The fix does not need it, and bug-fix would have skipped this one if the owner left that one alone. Sharing `exchange.py` already keeps the two apart.
