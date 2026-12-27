# Pagination

Schemes differ in what names the next page. Say so once, on the listing,
with `next_page=`:

```python
@operation.get(
    
    "/",
    next_page = lambda page, sent: {"cursor": page.next} if page.next else None,
)
def list(self, limit: int = 20, cursor: str | None = None) -> PostPage: ...
```

A caller then reads every page with the listing's own arguments:

```python
for page in api.posts.list.pages(limit=100):
    ...
```

An awaited listing is read with `async for`. A walk yields whole pages, the
first included, and requests each one as the loop reaches it.

## Items instead of pages

`.items()` takes the same arguments and yields what the pages hold:

```python
for post in api.posts.list.items(limit=100):
    ...
```

A page that is a list holds its own items, inside a `Result` or not. Any other
page names them `items`, as a field or a property:

```python
@dataclass
class PostPage:
    posts: list[Post]
    next:  str | None = None

    @property
    def items(self) -> list[Post]:
        return self.posts
```

A type checker reads the item's type from there, and rejects `.items()` on a
page that has none. At run time that raises `DefinitionError`. A page typed as a
dictionary cannot name its items; read `.pages()` instead.

## What `next_page` returns

It receives the page and the arguments that fetched it, by name and with
defaults filled in. An argument that a bound component supplied is absent.

| It returns | The next page is |
|---|---|
| A mapping | The same call with those arguments changed |
| A string | The URL it names, sent as a `GET` |
| `None`, or an empty string | None. The walk ends |

| Scheme | `next_page` | Example |
|---|---|---|
| Cursor | `{"cursor": page.next_cursor}` | `minecraft`, `stripe` |
| Offset | `{"offset": page.offset + page.limit}` | `fred` |
| Page number, until one is empty | `{"page": sent["page"] + 1} if page else None` | |
| Cursor in a `POST` body | `{"body": {**sent["body"], "cursor": page.next}}` | |
| Link in the body | `page.next` | `congress`, `pokemon` |
| `Link` header | `page.response.links.get("next")` | `github` |

For a header scheme, annotate the listing `Result[list[Item]]` so the page
keeps its response. A response with no body ends the walk by itself, unless
the listing returns a `Result`.

A type checker does not check a lambda's `page`. Write a named function with an
annotated page to have its body checked:

```python
def next_offset(
    page: Observations, sent: Mapping[str, Any],
) -> dict[str, object] | None:
    following = page.offset + page.limit
    return {"offset": following} if following < page.count else None
```

## What every page shares

Later pages raise the operation's own errors, and keep the call's headers and
`RequestOptions`. A timeout or deadline covers one page, not the walk. An
idempotency key covers the first page only, however it was given.

A page named by a URL is sent with that URL's query. The listing's query
arguments, the client's `QUERY_PARAMS` and `options.params` are not added to
it, though a credential that goes in the query still is.

A relative URL that `next_page` returns is resolved against the URL that
answered with that page, after any redirect. A URL on another origin than the
first page's is sent without credentials.

## Stopping

Stop iterating to read fewer pages. A walk raises `PaginationError` when an API
names a page it already named, the first included, when `next_page` fails or
returns something else, or after `page_limit=` pages, 1,000 by default.
Set `page_limit=` on an operation whose walks are longer. A limit below 1 is
refused: there is no value for no limit.

`.pages` or `.items` on an operation without `next_page=` raises `DefinitionError`. A type
checker cannot catch that.

## Walks across operations

`paginate` and `paginate_async` walk pages that no single operation serves:

```python
pages = paginate(
    first = api.search.start(query),
    token = lambda page: page.next_token,
    fetch = lambda token: api.search.resume(token),
)
```

`token` returns `None` or an empty string on the last page. Both take `limit=`, the pages to yield
at most.
