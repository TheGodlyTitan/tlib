# 008: Page walks for declared operations

- **Priority:** high
- **Status:** proposed 2026-12-21
- **Extends:** backlog item B-04, and completed proposal 003, whose `paginate` stays

## Problem

`paginate` knows how to loop, but not which operation it is walking. Each
example has to say again what the operation already declares, in one of two ways:

- **Next page by URL.** `follow` needs the page type, so the caller or wrapper
  repeats it: `api.pages(first, Result[list[Issue]])` (`examples/github/aio.py:174`),
  `walk_pages(client, first, BillPage)` (`examples/congress/pagination.py:84`)
  and `self.follow(url, Page)` (`examples/pokemon/client.py:110`). The wrong type
  is not caught by a type checker.
- **Next page by parameter.** The wrapper repeats the operation's arguments, and
  forgets some. `pages` drops the `status` filter in Minecraft
  (`examples/minecraft/client.py:218`), and the dates and `file_type` in FRED
  (`examples/fred/client.py:78`).

Several listings have no walk at all, because each needs its own method. They
include most of Minecraft's, all of Scrydex's, and three of PokéAPI's four
collections.

There is also a hidden difference. `client.follow` uses the client's error map
and host (`src/endpoint/engine/requests.py:164`). In a test with a component that
declares `ERRORS` and `HOST`, page one raised the component's exception and was
signed. Following a URL to page two raised a plain `NotFoundError`, unsigned.

## Examples affected

| Example | Today |
|---|---|
| [Congress](../../congress.md) | A 100-line module; the caller passes the model |
| [FRED](../../fred.md) | `pages` lacks three filters |
| [GitHub](../../github.md) | The caller passes the page type |
| [Minecraft](../../minecraft.md) | One walk, without its filter; other listings have none |
| [PokéAPI](../../pokemon.md) | One walk, on the client, for one collection |
| [Scrydex](../../scrydex.md) | No walk; `Page.next_page` is unused |
| [Stripe](../../stripe.md) | Works, but repeats `limit`. Would shrink; no improvement recorded |

## Proposed change

An operation may say what follows a page. Its bound call then has `pages`, which
takes the same arguments as the call:

```python
@operation(
    OpMethod.GET, "/",
    next_page=lambda page: {"cursor": page.pagination.next_cursor}
    if page.pagination.has_more else None,
)
def list(self, status: ... = None, limit: ... = 20, cursor: ... = None) -> Page[Server]: ...

for page in api.servers.list.pages(status=ServerStatus.ONLINE): ...
```

`next_page` receives the decoded page and returns one of three things:

| Returns | Meaning | Used by |
|---|---|---|
| `None` | This was the last page | all |
| A mapping | Repeat the call with these arguments changed | FRED, Minecraft, Scrydex, Stripe |
| A `str` | Get this URL | Congress, GitHub, PokéAPI |

A URL is fetched with the operation's own plan: its model, error map, media type,
`HOST` and `AUTH`. It is still signed only on the operation's own origin. The
existing `PageGuard` stops loops. An async operation's `pages` is iterated with
`async for`.

It stays general because Endpoint never reads a page. The API's scheme is one
function in the example. A prototype under `mypy` typed `pages` as
`Iterator[Page]` and rejected a misspelled filter.

## Alternatives

- **Leave it to each example.** Seven examples write it seven ways, and two lose
  filters.
- **A strategy class per scheme.** Already rejected in the backlog. One function
  covers every scheme here.
- **Pass the type to `follow` through a helper.** Removes one repeated type, but
  not the repeated filters or the lost error map.
- **An item iterator instead of pages.** Endpoint would need to know where each
  API keeps its items. It can be added later in an example's own page class.

## Compatibility

- Additive. `paginate`, `paginate_async` and `follow` keep working.
- `__get__` returns a small callable object instead of a function
  (`src/endpoint/operations/blocking.py:43`). Calls and types do not change;
  code using `inspect.isfunction` on a bound operation would.
- `endpoint.twin` must handle `async for page in x.list.pages()`. Add that to its
  tests.
- GitHub's `pages` and Congress's `walk_pages` can be removed afterwards.

## Review

**Overall:** proceed with changes. The problem is real and one function per
operation is the right shape. As written, though, `next_page` cannot page two
common kinds of API, and the proposal leaves the page ceiling and the URL fetch
unsettled.

Paths are relative to `endpoint/`. The improved design was prototyped in a copy of
the package. The suite (without `test_docs.py`) and strict `mypy` passed, except
the layer rule noted under cascading changes.

### Recommendations

#### Declare `next_page` on an operation

- **Verdict:** improve
- **Reason:** `next_page` sees only the page. Two common schemes also need the
  arguments that were sent:
  - A listing that returns a bare array, where the client counts pages until one
    is empty. Nothing in the page says which page it is.
  - A search sent by `POST`, with the cursor in the body. The next body must repeat
    the filters.

  The function also cannot be typed from the operation. With
  `Callable[[T], ...]`, `mypy` and `pyright` both reject the inline lambda shown
  above (`"T" has no attribute "cursor"`), because `T` is unknown until the
  decorator is applied.
- **Change:** pass the arguments too, and type the page as `Any`:

  ```python
  type NextPage = Callable[
      [Any, Mapping[str, Any]], Mapping[str, object] | str | None,
  ]

  next_page=lambda page, sent: {"page": sent["page"] + 1} if page else None
  next_page=lambda page, sent: (
      {"body": {**sent["body"], "cursor": page.next}} if page.next else None
  )
  ```

  `sent` holds the last call's arguments by Python name, defaults included, which
  is what `BindingPlan.arguments` (`src/endpoint/binding/plan.py:57`) returns. A
  page of `None`, from an empty body, ends the walk without calling `next_page`.
  Say in the guide that a lambda's page is unchecked, and that a named function
  with an annotated page has its body checked.

#### Return a mapping to repeat the call

- **Verdict:** improve
- **Reason:** the proposal does not say how changes combine with positional
  arguments. Adding a keyword to the original call fails: `list("x", cursor="y")`
  raises "supplied both by position and by keyword"
  (`src/endpoint/binding/plan.py:91`).
- **Change:** resolve the first call's arguments to names once. For each page, call
  `prepare(component, (), {**sent, **changes})`.

#### Return a `str` to fetch a URL

- **Verdict:** improve
- **Reason:** the claim about `follow` is confirmed. With a component that declares
  `ERRORS` and `HOST`, page one raised the component's class and was signed; the
  followed URL raised plain `NotFoundError`, unsigned. But "the operation's own
  plan" leaves out what the caller passed: `RequestOptions` and `Header` arguments
  would be lost from page two. Many APIs also return a relative next URL, which
  `follow_call` does not resolve.
- **Change:** build the request from the first `Call`, not from the plan:
  - Resolve the URL with `urljoin(sent.request.url, url)`.
  - Use `dataclasses.replace` to set `GET`, the new URL, no params and no body, and
    drop `Content-Type`. This keeps the headers, timeout, deadline, accepted
    status, retry rule and signing.
  - If `same_origin(sent.request.url, url)` is false, use
    `Call.without_credentials()`. This handles a component `HOST` with no extra
    code.

#### Reuse `PageGuard`

- **Verdict:** improve
- **Reason:** `PageGuard.admit` puts its token in a set, and a mapping is not
  hashable. The ceiling is also a gap. `paginate` takes `limit=`, but `pages` takes
  the operation's own arguments, where `limit` usually means page size. A walk
  longer than `PAGE_CEILING` (1,000 pages) would always fail, with no way to raise
  the ceiling.
- **Change:** use the next request as the token: method, URL, params, headers and
  body. Headers matter because some APIs carry the cursor in one. Add
  `page_limit: int = PAGE_CEILING` to both decorators. A caller who wants fewer
  pages stops iterating.

#### Return a callable object from `__get__`

- **Verdict:** replace
- **Reason:** the compatibility note is incomplete. An object also makes
  `inspect.iscoroutinefunction` false for an awaited operation, which frameworks
  use to choose how to call something. A new object is not needed.
- **Change:** keep returning the function and set `call.pages = pages` on it. Type
  the result with two protocols, `PagedCall[**P, T]` and `AsyncPagedCall[**P, T]`,
  each with `__call__` and `pages`. Both inspection checks still return true, a
  misspelled filter is still rejected, and `pages` types as `Iterator[Page]`. On an
  operation without `next_page`, `pages` raises `DefinitionError`. A type checker
  cannot catch that case.

#### Keep `paginate`, `paginate_async` and `follow`

- **Verdict:** accept
- **Reason:** they still serve walks that span several operations, and nothing
  about them has to change.
- **Change:** none

#### Teach `endpoint.twin` the async loop

- **Verdict:** accept, as a test only
- **Reason:** the rewrite rules in `src/endpoint/twin.py:35` already handle
  `async for page in x.list.pages()` and the comprehension form. I ran both.
- **Change:** add the test; `twin.py` needs no edit.

#### Remove the examples' own walks

- **Verdict:** improve
- **Reason:** "can be removed afterwards" leaves the main benefit unproven, and
  leaves two ways to walk in the examples others copy. Congress's `collect` also
  calls `walk_pages`, so it cannot stay unchanged.
- **Change:** migrate FRED, GitHub, Minecraft's `servers`, PokéAPI, Stripe and
  Congress in this proposal. Make Congress's `collect` accept an iterator of pages.
  A listing gets a walk only if it already declares its cursor or page parameter.

### Required cascading changes

- `src/endpoint/operations/`: `decorators.py`, `base.py`, `blocking.py` and
  `awaited.py` take and apply the two options. Add one module for the URL request
  and page token, and one per protocol, since `tests/test_layers.py` allows one
  class per module.
- `src/endpoint/pagination/__init__.py`: export `PageGuard` and `PAGE_CEILING`.
  `tests/test_layers.py` rejects an import from `endpoint.pagination.guard`.
- `src/endpoint/__init__.py` and `docs/reference.md`: export and list the two
  protocols, as `AsyncDeclarator` is. `tests/test_docs.py` fails if a public name is
  missing from the reference.
- `examples/github/client.py`: regenerate it from `aio.py`; a test compares them.
- `tests/`: the page tests in `test_congress.py`, `test_github.py`,
  `test_minecraft.py`, `test_pokemon.py`, `test_stripe.py` and
  `test_weather_and_fred.py` call the removed helpers. Add tests in both modes for
  a bare array, a `POST` body cursor, a relative URL, another origin, a repeated
  page and the ceiling.
- `typecheck.py:60`: it asserts `GitHub().pages(...)`. Assert the bound form instead.
- `docs/guides/pagination.md`, the table in `docs/operations.md`, and
  `CHANGELOG.md`: describe the new option. State that a `RequestOptions` deadline
  covers one page, not the walk.
- `development/backlog.md`: close B-04.

### Out of scope

- Adding `cursor` and the missing filters to Minecraft's other listings, and
  `list` to PokéAPI's other collections. These are fixes to the examples, already
  recorded in `development/improvements/`.
- A component-wide default for `next_page`. Congress has 19 listings that would
  repeat one short argument. Consider a proposal only if that proves annoying.
- Resolving relative URLs in `client.follow` itself. Small, but it changes a public
  method, so it needs its own entry.
- An iterator over items. The proposal is right to leave it out.

### Conflicts and dependencies

- **014** edits the same decorators, `RequestPlan` and both `__get__` methods. Do it
  first, because it is smaller.
- **012** should come first, so an operation without a response model fails clearly
  and does not produce a one-page walk of `None`.
- **010** is independent, but its message then appears for page two onwards as well.

### Open questions

- None. Decided by the owner on 2026-12-21: `next_page` always takes two parameters,
  the page and the sent arguments.
