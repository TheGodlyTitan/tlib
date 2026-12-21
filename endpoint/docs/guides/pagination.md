# Pagination

Schemes differ in what names the next page. Supply that and `paginate`
does the loop, stopping a server that repeats a page or never ends:

```python
def pages(self, limit: int = 100) -> Iterator[ListObject[Customer]]:
    return paginate(
        first = self.list(limit=limit),
        token = lambda page: page.data[-1].id if page.has_more else None,
        fetch = lambda last: self.list(limit=limit, starting_after=last),
    )
```

| Scheme | `token` returns | `fetch` calls | Example |
|---|---|---|---|
| Cursor | the cursor | the listing with it | `minecraft`, `stripe` |
| Offset | the next offset | the listing with it | `fred` |
| Link in the body | the URL | `client.follow` | `congress`, `pokemon` |
| `Link` header | `page.response.links.get("next")` | `client.follow` | `github` |

`token` returns `None` on the last page. For a header scheme, annotate the
listing `Result[list[Item]]` so the page keeps its response.

`paginate_async` takes an awaited `fetch` and is read with `async for`.
Both yield whole pages. A walk ends with `PaginationError` on a repeated
token or after `limit` pages, 1,000 by default.
