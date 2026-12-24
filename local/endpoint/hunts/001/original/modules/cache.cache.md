# cache.cache
Verdict: minor changes
Verified: 2026-12-23, 2 confirmed, 0 revised, 0 rejected

## cache.cache-01: The protocol does not say what `ttl=None` means, the only value the client passes
- Verdict:   confirmed -- a store written from the protocol's text fails on every write with only a warning, and never caches
- Final severity: low
- Where:     `Cache.set`, line 30; `DEFAULT_TTL` docstring, line 12; also `AsyncCache.set`
- Type:      contract
- Severity:  low
- Problem:   `set` says "Store `value` under `key` for `ttl` seconds". The engine always calls `cache.set(key, value)`, so an adapter always gets `None`. An adapter written from this text can fail on every write. The failure is only a warning, so it then never caches. `DEFAULT_TTL` says it applies "when neither the caller nor the store says", but the client never gives it to a store of your own.
- Evidence:
  ```python
  class Store:                      # written from the Cache protocol alone
      def __init__(self): self.data = {}
      def get(self, key):
          value, until = self.data.get(key, (None, 0))
          return value if time.time() < until else None
      def set(self, key, value, ttl=None):
          print("set called with ttl =", ttl)
          self.data[key] = (value, time.time() + ttl)   # "for ttl seconds"
      def delete(self, key): self.data.pop(key, None)
      def clear(self): self.data.clear()

  wire = MockTransport([Route("GET", "/x", content=b"{}", headers={"ETag": "v"})])
  api  = Client("https://a.test", transport=wire, cache=Store())
  api.request("GET", "/x", dict); api.request("GET", "/x", dict)
  print("If-None-Match on 2nd call:", "if-none-match" in wire.last.headers)
  ```
  ```
  set called with ttl = None
  the cache could not be written: TypeError
  set called with ttl = None
  the cache could not be written: TypeError
  If-None-Match on 2nd call: False
  ```
  `engine/exchange.py` line 90: `yield partial(cache.set, key, write_entry(head))`.
- Fix:       Text only.
  ```python
  """Seconds a built-in store keeps an entry when nothing else is said."""
  ```
  ```python
  def set(self, key: str, value: bytes, ttl: int | None = None) -> None:
      """Store `value` under `key` for `ttl` seconds.

      A client passes no `ttl`, so `None` must work: the store then
      chooses how long to keep the entry.
      """
  ```
- Trade-off: None. Docstrings only; `tests` (1603 passed, 1 skipped), ruff and mypy pass with it. It promises nothing new: both built-in stores already do this.
- Test:      None needed for text.

## Elsewhere
### cache.cache-E1: A cache that is not a cache object is accepted, or fails with a raw error
- Verdict:   confirmed -- reproduced for `MemoryCache` and `object()` on both clients; settled by clients.checks-02
- Final severity: low
- Correction: With the clients.checks-02 change all four cases raise `ConfigurationError` when the client is made.
- Owner: clients.checks-02
- Module:    clients.client (`Client.check_cache`; `BaseClient.check_cache` in clients.base checks nothing)
- Severity:  low
- Problem:   `cache=MemoryCache`, the class without `()`, is accepted by both clients. Every call then logs "the cache could not be read: TypeError" and nothing is cached. `Client(cache=object())` raises a bare `AttributeError`, not `ConfigurationError`. I-015 made client settings checked, but this one is not.
- Evidence:
  ```python
  for c in (MemoryCache, object()):
      for K in (Client, AsyncClient):
          K("https://a.test", cache=c)
  ```
  ```
  Client MemoryCache -> accepted
  AsyncClient MemoryCache -> accepted
  Client AttributeError 'object' object has no attribute 'get'
  AsyncClient object() -> accepted
  ```

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 11 | `DEFAULT_TTL = 300` to `30` | related | caught | `test_an_entry_lives_for_its_time_and_no_longer` |
| 2 | 15 | Remove `@runtime_checkable` | full, mypy | survived | The library never calls `isinstance` on it, and no page promises that a caller can |
| 3 | 26 | `def get` to `async def get` | full, mypy | caught | mypy, `tests/typing/accepted.py` line 190 (pytest alone passes) |

## Considered and kept
- A Redis or Django adapter is said to satisfy it "without importing anything". That is true: the protocol is structural and asks for four methods.
- "An exception from `get` or `set` does not fail a call" is true: both calls in `engine/exchange.py` sit inside `except Exception`, and `tests/test_reliability.py` checks both.
- `set` does not say that zero means no limit. That is the choice of the two built-in stores, and each says so.

## Unproven
None.
