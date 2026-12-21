# Changelog

## 0.1.0 (unreleased)

Not published. Changes since the first pre-alpha state:

### Changed, and may break existing code

- A client that names no `ADAPTER` uses `StdlibAdapter`, so annotations are
  honoured. It returned dictionaries before; set `ADAPTER = DictAdapter` to
  keep that.
- `cache=` now revalidates `GET` responses by `ETag`. It was accepted and
  ignored before.
- `media_type=` on an operation is sent as `Accept` and enforced. It was
  stored and ignored before.
- Malformed JSON raises `ResponseDecodingError`, not
  `ResponseValidationError`.
- A value fixed by a mount can no longer be overridden by `bind` or an
  argument, `request(path_params=...)` included.
- `ERRORS` and `AUTH` on a component now reach its children, as documented.
- An argument replaces a client default query parameter of the same name
  instead of being sent beside it.
- A string or number in a multipart body is sent as a field, not a file.
- `Client.follow_request` is removed. Use `follow` or `request`.

### Added

- Retries, retry budgets, deadlines, idempotency keys and redirects.
- `request()` on clients and components, for undeclared calls.
- `StdlibAdapter`, `AdapterRegistry`, and codecs for XML, CSV and forms.
- `Stream`, `AsyncStream` and `Result`.
- `paginate`, `paginate_async`, `RateLimit` and `RateLimitTracker`.
- `RequestOptions`, `Query(spread=)`, parameter `encoder=`, component
  `HOST`, and error rules that read the response.
- `python -m endpoint.twin`, which generates a blocking tree.
- `MockTransport.script` for sequences and failures; `py.typed`.

### Fixed

- Cache entries are kept apart by credential. Two users sharing a store
  could receive each other's data.
- Cache keys no longer confuse a parameter containing `&` with two.
- Response headers are found in any case.
- `media_type=` and `Body(media_type=)` accept parameters, such as
  `application/json; version=1`.
- A malformed Pydantic `Json` field raises `ResponseValidationError`.
- A client in a `with` block keeps its own type.
- `async def` declarations type as one coroutine, not two.
- Query values holding a percent sequence arrive intact on every supported
  `httpx`.
- Two clients no longer share cached plans, and with them error maps.
- Headers differing only by case are no longer sent twice.
