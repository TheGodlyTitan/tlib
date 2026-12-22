# Changelog

## 0.1.0 (unreleased)

Not published. Changes since the first pre-alpha state:

### Changed, and may break existing code

- `PydanticAdapter()` and `MsgspecAdapter()` raise `ConfigurationError` where
  their library is missing, naming the extra to install. `PydanticAdapter`
  raised `ModuleNotFoundError`, and `MsgspecAdapter` did so at its first use.
- The `repr` of a `Response` leaves out its headers and body, and that of a
  `Runtime` its host, headers and parameters.
- `request("get", ...)` sends and records `GET`. HTTPX already sent it so, but
  Endpoint did not cache it or follow its redirects.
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
- An operation with no `response=`, no return annotation and no component
  `MODEL` raises `DefinitionError`. It returned `None` and discarded the body
  before; annotate it `-> None` to keep that.
- `media_type=` is enforced on a stream too. A stream labelled as another type
  is closed and raises `ResponseDecodingError`.
- A status error's text ends with the API's explanation where the client
  defines `error_message`.
- A retry policy also repeats a status that `ERRORS` reads as a
  `RateLimitError`. Only 429 was repeated before.
- A client subclass's `HEADERS`, `QUERY_PARAMS` and `CODECS` add to its
  parent's, as `ERRORS` did. They replaced them before, so `HEADERS = {}` no
  longer clears what a parent declares.
- `httpx2` replaces `httpx`, which is no longer installed. A session passed to
  `HTTPXTransport` or `AsyncHTTPXTransport`, or a `MockTransport` used in tests,
  must come from `httpx2`. `Response.raw` is an `httpx2` response, the request
  log is named `httpx2`, and certificates are checked against the operating
  system's list instead of `certifi`'s.
- `HTTPXTransport` and `AsyncHTTPXTransport` raise `ConfigurationError` for a
  client that is not `httpx2`'s own. Its log could show a query API key.
- `Client.follow_request` is removed. Use `follow` or `request`.
- `@operation` serves both modes and takes its own from the component it is on.
  `async_operation` and `AsyncOperation` are removed: write `operation` and
  `Operation` instead. `AsyncDeclarator` is renamed `Declarator`.
- `async def` under `@operation` on a blocking component raises
  `DefinitionError`. It was accepted, and its call returned a plain value typed
  as a coroutine.
- A component mounted where calls run in the other mode raises
  `DefinitionError`. It failed inside the call before.

- Endpoint's own transports keep no cookies. HTTPX kept every one a server set,
  and the cache key did not include them, so two logins sharing a store could
  read each other's pages. To keep cookies, pass your own `httpx2` client.
- A response to a request that carried a cookie Endpoint did not choose is not
  cached, and no stored body answers it.
- Endpoint's requests ignore `follow_redirects` on an `httpx2` client. HTTPX
  carried `X-Api-Key` to another origin. Set `MAX_REDIRECTS` instead.
- A path value that is empty, `.` or `..`, or has such a part between slashes,
  raises `RequestValidationError`. `remove("")` was sent to the collection. A
  URL used as an identifier is refused too, for its `//`.
- A header that is not valid HTTP raises `RequestValidationError`, and is not
  retried. It raised `TransportError`.
- `RetryPolicy` refuses a negative, infinite or NaN `base_delay` or `max_delay`
  with `ConfigurationError`.

### Added

- `Response.cacheable`, which a transport sets False to keep a response out of
  the cache.
- `@operation.get("/path")`, and `post`, `put`, `patch` and `delete`. Each is
  `@operation` with its method filled in.
- `formats=` on an operation, and `.using(...)`: one declaration answers in
  several representations, each a `Format` with its own model.
- `type_argument`, which says what fills a generic class for one value. A link
  declared `Reference[Species]` can then be followed without naming a model.
- A mount may return `Listing[ActionsPage]`. It had to name a subclass before.
- An operation on a generic component resolves `T` to the model its subclass
  names, so one `Records[T]` base serves every kind of record. It returned a
  dictionary before. A `T` nothing fills now raises `DefinitionError`.
- `ERROR_BASE` on a client: one error every status failure also belongs to.
- `RetryPolicy(reset_after=RateLimitReset())` waits for a spent allowance to
  reset. Without it a policy waits as before.
- `.items(...)` beside `.pages(...)`, which yields what a listing's pages hold.
- `list_operations` and `uncalled_operations` in `endpoint.testing`: every
  operation a client declares, and those nothing called.
- `check_operations` in `endpoint.testing`, which finds a broken declaration
  without calling it.
- `Response.error_body`: an error rule can choose by a code in an XML body, or
  in any other the client's codecs read.
- `unwrap=` on an operation returns what is inside the envelope `response=`
  names.
- Retries, retry budgets, deadlines, idempotency keys and redirects.
- `request()` on clients and components, for undeclared calls.
- `StdlibAdapter`, `AdapterRegistry`, and codecs for XML, CSV and forms.
- `Stream`, `AsyncStream` and `Result`.
- `paginate`, `paginate_async`, `RateLimit` and `RateLimitTracker`.
- `RequestOptions`, `Query(spread=)`, parameter `encoder=`, component
  `HOST`, and error rules that read the response.
- `ClientOptions`, which types the settings a wrapper's constructor passes on.
- `next_page=` and `page_limit=` on an operation. `api.items.list.pages(...)`
  then yields every page, with the operation's own arguments, errors and types.
- `PagedCall` and `AsyncPagedCall`, which type an operation read from an
  instance.
- `headers=` on an operation, for headers it always sends.
- `error_message` on a client, and `HTTPStatusError.detail`, for the
  explanation an API puts in an error body.
- `python -m endpoint.twin`, which generates a blocking tree.
- `MockTransport.script` for sequences and failures; `py.typed`.

### Fixed

- A path value of `..` was resolved by HTTPX, so `remove("..")` was sent to
  another path. It is refused now, as above.
- A `reset_after` function returning a negative number means no wait. The
  blocking client raised `ValueError`.
- An error about a header that cannot be sent no longer shows the header's
  value, which may be a token with a stray line break.
- A stream is closed when a hook, an error rule or a retry policy raises. Its
  connection was never released.
- `SQLiteCache` can be shared by threads, as `MemoryCache` can. It failed, or
  read another thread's row.
- A damaged cache entry costs a request. Its body could be read as empty.
- A redirect to a malformed URL is not followed, and a malformed `Link` is left
  out. `follow` refuses one with `RequestValidationError`. Each raised
  `ValueError`.
- More failures raise an `EndpointError`: a body nested too deeply, a value a
  dataclass's `__post_init__` refuses, an unhashable item of a set, reading a
  closed stream, CSV rows that are not mappings, a header outside ASCII, and
  text UTF-8 cannot hold.
- `RetryPolicy` no longer overflows after 1,024 attempts.
- The sdist no longer holds tests without the files they need.
- `HTTPXTransport` and `AsyncHTTPXTransport` accept a response HTTPX never
  timed, as its own `MockTransport` may give. They raised `RuntimeError`.
- `StdlibAdapter` and `AdapterRegistry` keep the arguments of a generic `type`
  alias, such as ``Several[Post]``. The items were left as dictionaries.
- One annotation that cannot be resolved no longer makes a valid parameter
  marker beside it raise.
- `httpx`'s request log no longer shows the query, or a username and password,
  of a URL Endpoint sends. A query API key was logged at `INFO`.
- A username and password in a client's host no longer reach Endpoint's log,
  its error text, or the `repr` of a client, request or response.
- Cache entries are kept apart by credential. Two users sharing a store
  could receive each other's data.
- Cache keys no longer confuse a parameter containing `&` with two.
- Response headers are found in any case.
- `media_type=` and `Body(media_type=)` accept parameters, such as
  `application/json; version=1`.
- A malformed Pydantic `Json` field raises `ResponseValidationError`.
- A client in a `with` block keeps its own type.
- `async def` declarations type as one coroutine, not two.
- Query values holding a percent sequence arrive intact.
- `XMLCodec` keeps text that follows a child element, and an attribute or
  child called `text`. A name in `lists` that is also an attribute no longer
  raises `AttributeError`.
- `Retry-After` is read when it is a date, and not only a number of seconds.
- `HTTPStatusError.body` is decoded through the client's codecs where it is not
  JSON. It was `None` for an XML error.
- Two clients no longer share cached plans, and with them error maps.
- Headers differing only by case are no longer sent twice, whether they come
  from a client's `HEADERS`, its `headers=` or one mapping holding both.
