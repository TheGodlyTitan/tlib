# Endpoint gaps found by scrydex-rewrite

Measured against Endpoint at commit `5999c72`. Its source is the same at `5a10cd0`. Paths are relative to `endpoint/src/endpoint/`. Each entry was confirmed by running code against the mock transport, unless it says "from source".

The [summary](#summary-what-endpoint-should-add-first) at the end ranks what to add first.

| ID | Gap | Recommendation | Status |
|---|---|---|---|
| GAP-01 | No answer from a store without sending | Add to Endpoint | Worked around |
| GAP-02 | A failed decode loses the paid response | Add to Endpoint | Worked around |
| GAP-03 | One bad record rejects the whole page | Keep in scrydex | Worked around |
| GAP-04 | Only status failures can become SDK errors | Add to Endpoint | Worked around |
| GAP-05 | `ERRORS` has no rule for a status family | Add to Endpoint | Deferred |
| GAP-06 | `next_page` cannot count across pages | Add to Endpoint | Worked around |
| GAP-07 | A client cannot have operations of its own | Add to Endpoint | Worked around |
| GAP-08 | A component cannot reach its client | Add to Endpoint | Worked around |
| GAP-09 | No webhook signature check | Add to Endpoint | Worked around |
| GAP-10 | No optional path segment | Keep in scrydex | Worked around |
| GAP-11 | Test routes cannot match on the query | Add to Endpoint | Worked around |
| GAP-12 | A call cannot say which URL it would send | Add to Endpoint | Worked around |
| GAP-13 | No hook for a retry | Add to Endpoint | Worked around |
| GAP-14 | A failed stream is read whole, without a limit | Add to Endpoint | Worked around |

## GAP-01: No answer from a store without sending

- **Scrydex needs:** a stored body to answer a request without sending it, because every request costs a credit. It needs the time of the answer, a maximum age per call and a way to skip the store.
- **Endpoint today:** `cache=` revalidates only: it "never answers by itself" (`engine/exchange.py:49`). It stores only a 200 with an `ETag`. `Response` has no received time.
- **Recommendation:** add. Any paid or rate-limited API wants this. A freshness rule on the cache would do; policy and tables stay in the SDK.
- **Workaround:** a fetcher above the operations looks in the database first. `Fetcher.find` and `Fetcher.buy` in `scrydex-rewrite/src/scrydex/fetch/fetcher.py`, and `Resource.get` in `scrydex-rewrite/src/scrydex/resources/resource.py`.
- **Status:** worked around.

## GAP-02: A failed decode loses the paid response

- **Scrydex needs:** the raw body saved before it is parsed, so a payload the models reject is still owned by the caller. `ModelValidationError.raw_data` exposes it.
- **Endpoint today:** `ResponseValidationError` has no `response` or body (`errors/response.py:21`, raised at `adapters/pydantic.py:101`). Sending and decoding cannot be separated on a typed operation.
- **Recommendation:** add. Carrying `response` on `ResponseError`, as `HTTPStatusError` does, is small and useful to every SDK.
- **Workaround:** operations return `Response`, in `scrydex-rewrite/src/scrydex/api/records.py`; scrydex saves, then decodes. The declarations lose their models. `Fetcher.buy` in `scrydex-rewrite/src/scrydex/fetch/fetcher.py` does the saving. An `on_response` hook does see the body before decoding, but it cannot wait for a database and does not know which call it serves.
- **Status:** worked around.

## GAP-03: One bad record rejects the whole page

- **Scrydex needs:** a page of 100 with one bad card to store all 100 and yield the good ones before the error.
- **Endpoint today:** `Page[Card]` is validated as one value, so the call raises and returns nothing.
- **Recommendation:** keep in scrydex. Strict pages are the right default, and an SDK can type the items as raw mappings.
- **Workaround:** each record is validated after its page is stored. `EntityRepository.store` in `scrydex-rewrite/src/scrydex/storage/repositories/entity_repository.py` writes them, and `PageWalk.records` in `scrydex-rewrite/src/scrydex/fetch/page_walk.py` validates them.
- **Status:** worked around.

## GAP-04: Only status failures can become SDK errors

- **Scrydex needs:** `except ScrydexException` to catch every failure, and `NotFoundError` with `tcg`, `resource` and `id`, raised also by a local client that has no response.
- **Endpoint today:** `ERRORS` and `ERROR_BASE` cover rejected statuses. `TransportError`, `DeadlineExceededError`, `ResponseError` and `PaginationError` escape as Endpoint's own (`errors/transport.py:13`, `errors/response.py:21`). A status error must be built as `(message, response)` (`errors/status.py:49`).
- **Recommendation:** add. Most published SDKs promise one base exception. A client hook that receives any `EndpointError` and may return another would cover it.
- **Workaround:** `translate_failure` in `scrydex-rewrite/src/scrydex/api/failures.py`, called by `ApiClient.send`. That does not cover two errors raised outside a call: reading a mount of a closed client, handled by overriding `require_runtime` in `api/client.py`, and a path that cannot be built, handled in `path_of`.
- **Status:** worked around.

## GAP-05: `ERRORS` has no rule for a status family

- **Scrydex needs:** `ServerError` for any 5xx.
- **Endpoint today:** keys must be integers (`errors/rules.py:63`), so a range is refused, although Endpoint maps 5xx as a family for its own class.
- **Recommendation:** add. Small, and common to most APIs.
- **Workaround:** none needed while GAP-04's translation is in place. Otherwise `{code: ServerError for code in range(500, 600)}`.
- **Status:** deferred.

## GAP-06: `next_page` cannot count across pages

- **Scrydex needs:** a walk to end when the records held reach `total_count`, because a page may be short.
- **Endpoint today:** `next_page` gets one page and the arguments sent (`operations/base.py:439`), and nothing carries over. The usual `page * page_size < total` rule read 2 of 4 records when pages were short.
- **Recommendation:** add. Passing the number of items yielded so far would be enough.
- **Workaround:** `paginate_async` with a counting closure, tested. `.pages()` and `.items()` go unused. In `PageWalk._read`, `scrydex-rewrite/src/scrydex/fetch/page_walk.py`, and for listings in `scrydex-rewrite/src/scrydex/pokemon/listings.py`. Two details: `limit=` has to be raised, since its default ends a walk at 1,000 pages, and the result is typed `AsyncIterator`, so a type checker will not let a caller close it early.
- **Status:** worked around.

## GAP-07: A client cannot have operations of its own

- **Scrydex needs:** `PokemonClient().get_card(...)`, one object that is both client and namespace.
- **Endpoint today:** an operation on a client raises `DefinitionError` (`operations/base.py:479`). A class that is both client and component fails with an unclear `TypeError` about `error_map` (`clients/base.py:267`, `components/base.py:309`).
- **Recommendation:** add. Small APIs often want `client.get_thing()`. At the least, the combined class deserves a clear error.
- **Workaround:** the public client holds an Endpoint client and inherits plain namespace methods, tested. `Runtime` in `scrydex-rewrite/src/scrydex/clients/runtime.py` holds the Endpoint client, and `GameClient` in `scrydex-rewrite/src/scrydex/clients/game_client.py` puts the methods on the public client.
- **Status:** worked around.

## GAP-08: A component cannot reach its client

- **Scrydex needs:** resource methods that use the client's storage, plan and config.
- **Endpoint today:** a component is made afresh on each read and given only the runtime (`mounts/declared.py:255`), so it has no reference to the client and cannot hold state.
- **Recommendation:** add. A helper method that needs client state is ordinary SDK code. A typed `client` attribute would solve it.
- **Workaround:** logic lives in plain scrydex classes, and Endpoint components hold declarations only. `scrydex-rewrite/src/scrydex/resources/`, which gets the shared storage and plan from `Runtime`.
- **Status:** worked around.

## GAP-09: No webhook signature check

- **Scrydex needs:** proof of `X-Scrydex-Signature: t=...,v1=...`, HMAC-SHA256 over `timestamp.body`, within five minutes.
- **Endpoint today:** nothing (from source). A tested sketch exists in `local/endpoint/ideas/webhook-websocket/`.
- **Recommendation:** add the check. Stripe uses the same format, and the current SDK's own version has three faults. Keep the listener, events and handlers in scrydex.
- **Workaround:** a signature module in scrydex. `verify_signature` in `scrydex-rewrite/src/scrydex/events/signature.py`. An addition to Endpoint should accept any of several digests, refuse a time of `nan`, and compare bytes, since `hmac.compare_digest` raises for text that is not ASCII.
- **Status:** worked around.

## GAP-10: No optional path segment

- **Scrydex needs:** `/pokemon/v1/cards` and `/pokemon/v1/ja/cards` from one declaration.
- **Endpoint today:** a missing path value is refused (`operations/arguments.py:105`), which is right in general.
- **Recommendation:** keep in scrydex. Two mounts of one component are clear, and other APIs rarely need this.
- **Workaround:** `localized`, a second mount with `{language}`, in `scrydex-rewrite/src/scrydex/api/client.py`.
- **Status:** worked around.

## GAP-11: Test routes cannot match on the query

- **Scrydex needs:** tests that answer page 1 and page 2 of one path.
- **Endpoint today:** a route is keyed by method and path (`testing/route.py:40`), and a second route silently replaces the first (`testing/router.py:61`). Asking for page 1 returned page 2.
- **Recommendation:** add. Every paged API has this problem. `script()` works only if the order is fixed.
- **Workaround:** `Script` in `scrydex-rewrite/tests/support/scripted.py` answers in order through `fallback=`. A test that cannot rely on order still needs a function that reads the query.
- **Status:** worked around.

## GAP-12: A call cannot say which URL it would send

- **Scrydex needs:** the path and query of a call before sending it, because they are the key its stored answer is found by.
- **Endpoint today:** a bound operation offers only the call, `pages`, `items` and `using` (`operations/awaited.py`). `url_for` exists on a component, but it takes the path as text, so the path in `@operation.get` has to be written again.
- **Recommendation:** add. A `request(...)` or `url(...)` beside the call would also serve logging, cost estimates and pre-signed links.
- **Alternative not taken:** `component.request(...)` takes the path and query as values, so they would be written once, but then nothing is declared and `check_operations` has nothing to check.
- **Workaround:** `path_of` in `scrydex-rewrite/src/scrydex/api/request.py`, used by the `*_request` methods in `records.py` and `account.py`. Tests compare each path with the one sent.
- **Status:** worked around.

## GAP-13: No hook for a retry

- **Scrydex needs:** a warning in its own log when a request is repeated, since each repeat makes the caller wait.
- **Endpoint today:** a retry is logged at INFO under the logger `endpoint` (`engine/attempts.py`). `on_request` runs again for each attempt but cannot tell a repeat from a first try.
- **Recommendation:** add an `on_retry` observer with the request, the attempt, the delay and the cause.
- **Workaround:** a `RetryPolicy` subclass logs from `next_delay`, in `scrydex-rewrite/src/scrydex/api/retries.py`. After a 429 it names the request from the response. After a lost connection it cannot, because it is given none.
- **Status:** worked around.

## GAP-14: A failed stream is read whole, without a limit

- **Scrydex needs:** a limit on what an image download can hold in memory, whatever the host answers.
- **Endpoint today:** a call for an `AsyncStream` whose status is refused has its whole body read before the error is raised (`engine/attempts.py:118`). No setting limits it. In the stage 9 review, a 200 MB body with a 404, and one with a 302 that had no `Location`, were read in full, at a 400 MB memory peak.
- **Recommendation:** add a limit on the body kept for an error. Any API that streams files is exposed, and an error needs only the start of the body.
- **Workaround:** `ImageTransport` in `scrydex-rewrite/src/scrydex/images/transport.py`, put around the real transport by `scrydex-rewrite/src/scrydex/images/session.py`. It gives Endpoint an empty body for any status but 200, and closes the connection. An `on_response` hook was considered, but it cannot tell when no redirects are left. On a 200 MB body, the memory peak fell from 400 MB to 6 MB.
- **Status:** worked around.

## Endpoint bugs filed

| ID | Bug | Effect here |
|---|---|---|
| BUG-0199, unverified | A complete response whose body does not decompress is treated as a lost connection and retried | Up to 4 requests, and possibly 4 credits, for one answer. Not worked around: a retry policy is not told the cause |

## Summary: what Endpoint should add first

Ranked by what an SDK loses without it, then by how many SDKs would use it, then by size. The whole rewrite could be built, so nothing here blocks an SDK. The cost is what each one has to write for itself.

| Rank | Gap | Why here | Size |
|---|---|---|---|
| 1 | GAP-02: keep the response on a failed decode | The only gap that loses data. It is why no operation in the rewrite declares its model, so the SDK does without Endpoint's main feature | Small |
| 2 | GAP-04, with GAP-05: one place to turn every failure into the SDK's own | Almost every published SDK promises one base exception. Here it took a translator, an override for closed clients and a check when paths are built | Medium |
| 3 | GAP-08, with GAP-07: let a component reach its client | Without it, resources can only declare. Every method with logic lives in a second set of classes, which is most of the rewrite's structure | Medium |
| 4 | GAP-12: say what a call would send | Needed by anything that stores, logs, prices or signs a request. Today each path is written twice | Small |
| 5 | GAP-01: answer from a stored response | The largest saving for paid APIs, and the largest design. GAP-02 and GAP-12 are parts of it, so they come first | Large |
| 6 | GAP-06: tell `next_page` how much was read | Without it, `.pages()` and `.items()` silently skip records when a page is short | Small |
| 7 | GAP-09: check a signed webhook | The current SDK's own check has three faults, which shows it is easy to get wrong. A sketch exists | Small |
| 8 | GAP-11: match test routes on the query | A second route replaces the first without a word, so a paging test can pass for the wrong reason | Small |
| 9 | GAP-14: limit the body of a failed stream | Matters only for streams, but there a bad host can exhaust memory | Small |
| 10 | GAP-13: report a retry | Logging only | Small |

Keep in scrydex: GAP-03 and GAP-10. Endpoint's behavior is the right default for both.

Ranks 1, 4 and 6 are small and independent. With ranks 1 and 4, the operations could declare their models. The walk could use `.pages()` only with rank 5 as well, since some of its pages come from storage.

BUG-0199 belongs beside rank 1: it can spend credits for an answer that did arrive.

**What worked without a workaround:** credentials that never leave the host, retry rules and the 8 second limit, stopping a request from `on_request`, checking every redirect hop, streaming a successful answer, timeouts, mounts, closing twice, and a mock transport good enough to test all of it offline.
