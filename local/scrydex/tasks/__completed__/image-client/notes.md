# v5 - Image Client

## Overview

The API hands out image URLs; the SDK stops there. Turning
`card.images[0].large` or `expansion.logo` into bytes on disk, and not
downloading it twice, is left to the end user, which `additions.md` already
names as the gap.

This proposal closes it with one client, one config section, and a cache
that is a folder rather than a table.

Scope is deliberately narrow: one image in, bytes or a file out. No bulk
fetch, no format conversion, no thumbnailing.

## What exists today

`src/scrydex/images/` is already on disk and none of it runs.

**`images/client.py` has never executed.** It calls
`self._http.get(str(url))` and reads `response.content`. `ScrydexResponse`
has no `content` attribute, and its `__post_init__` runs
`json.loads(self.body)`; handed a PNG, it raises `JSONDecodeError` before
the caller sees anything. It also does `from .image import Image`, while
`image.py` declares `CardImage`.

**`ScrydexHTTP` is the wrong transport, not merely an awkward one.** It is
pinned to `base_url=api.scrydex.com`, it sends `X-Api-Key` and `X-Team-ID`
on every request, and it carries the retry, rate-limit and credit-cap
machinery the metered JSON API needs. Images are served from
`images.scrydex.com`, cost no credits, and would be sent an account's
credentials for no reason. Images get their own `httpx.AsyncClient`.

**`images/image.py` and `images/types.py` are stale duplicates.** The live
`CardImage` is `models/card_image.py`, and it is generic
(`CardImage[D: DomainModel]`), which the copy under `images/` is not.
`ImageType` already exists at `lib/common/image_type.py`.

**The URL path is already the cache key.** Real URLs, from the fixtures:

```text
https://images.scrydex.com/gundam/EB01-001/large
https://images.scrydex.com/gundam/EB01-001/small
https://images.scrydex.com/gundam/EB01-logo/logo
https://images.scrydex.com/gundam/EB01-symbol/symbol
```

Every one is `{domain}/{id}/{variant}`, which is the folder layout this
document wanted in the first place. That single observation is what removes
the SQL table.

**Card art and expansion art have different shapes, on purpose.** A card
has one image in several sizes, so it gets a `CardImage` sub-object. An
expansion has two separate images, `logo` and `symbol`, as bare
`HttpUrl | None` top-level keys. Both mirror the API. A client that only
accepted `CardImage` could not download a set symbol, so the client takes
URLs (see [Expansion art](#expansion-art)).

## Decisions

| Question | Decision |
|---|---|
| Cache index | The filesystem. No `scrydex_images` table. |
| What the methods take | `str` or `HttpUrl`. One parameter, one meaning, for card and expansion art alike. |
| How it is reached | `client.images`, lazily, on `BaseClient`. Works on `LocalScrydex` too. |
| Cache writes | Atomic: temp file, then `os.replace`. |
| Eviction order | Oldest download first, not least recently used. |
| Bulk download | Out of scope. |
| Format conversion | Out of scope. Store what the CDN sent. |
| An `images/` feature package | Rejected (see [Rejected options](#rejected-options)). |

## Placement

```text
src/scrydex/
├── images.py                 # ImageClient, the cache paths, the prune    (new)
├── config/images.py          # ImagesConfig                              (new)
├── lib/common/image_size.py  # ImageSize, beside the existing ImageType   (new)
├── errors.py                 # gains ImageError
└── models/card_image.py      # same shape; gains get_url(size)
```

Deleted: `images/client.py`, `images/image.py`, `images/types.py`, and the
`images/` directory with them.

`ImageSize` goes to `lib/common/` because `CardImage.get_url(size)` needs
it and `models/` → `lib/common` is an edge that already exists;
`models/` → `images.py` would be a new one, and would point the shared
model layer at a client. `ImagesConfig` goes to `config/` like every other
section.

What is then left for `images.py` is the client plus about forty lines of
path, write and prune helpers. A package holding one module is a package
for its own sake, so it is a module.

### Where everything lives

The single point of entry for **end users** is the top-level package:

```python
from scrydex import ImageClient, ImagesConfig, ImageError, CardImage, ImageSize, ImageType
```

The single point of entry for **maintainers** is this table:

| Piece | Kind | Lives in |
|---|---|---|
| `ImageClient` | client | `images.py` |
| `ImagesConfig` | config section | `config/images.py` |
| `ImageError` | error | `errors.py` |
| `CardImage` | shared model | `models/card_image.py` |
| `ImageSize` | enum | `lib/common/image_size.py` |
| `ImageType` | enum | `lib/common/image_type.py` |
| `IMAGE_HOST` | constant | `images.py` |

### Stratum

`images.py` sits beside the strata, with `config/`, `lib/`, `models/`,
`query/` and `utils/`. It may import `config/`, `lib/` and `errors.py`. It
imports no domain and no model, and nothing imports it except
`core/client.py`.

It imports `httpx` directly, which collides with one sentence in
`architecture.md`:

> Nothing above `api/` imports `httpx`, and the one call to the transport
> anywhere above it is inside `BaseDomain._request`, which looks in
> storage before it sends.

That sentence exists to keep a resource from reaching around the runtime
to the metered transport. If it could, the local database would become
optional in practice and the SDK would lose the feature that justifies it.
Image bytes cost no credits and are not in `scrydex.db`, so there is
nothing here to reach around.

The rule is reworded to say what it protects:

> Only `BaseDomain._request` reaches the metered API, and it looks in
> storage before it sends. `images.py` holds the one other
> `httpx.AsyncClient`, for unmetered image downloads. No other module may
> import `httpx`.

**This is a change to `docs/architecture.md`, which is the specification.
It is the owner's call, and it is Phase 0: nothing in `images.py` is
written until it is approved.**

## The cache

The cache path is the URL's path after the host, verbatim.

```text
<cache_dir>/
├── scrydex.db
└── images/
    ├── gundam/
    │   ├── EB01-001/large
    │   ├── EB01-001/small
    │   ├── EB01-logo/logo
    │   └── EB01-symbol/symbol
    └── pokemon/
        └── me1-1/small
```

`<cache_dir>` is `default_cache_dir()`, the same per-user directory
`scrydex.db` already defaults into, so one folder holds everything the SDK
caches.

| Question | Answered by |
|---|---|
| Is it cached? | `path.exists()` |
| Is it fresh? | `time.time() - path.stat().st_mtime < ttl` |
| How big is the folder? | `sum(p.stat().st_size for p in rglob("*"))` |
| What goes first under the cap? | The oldest `st_mtime` |

No table, no migration step, no repository, and nothing that can disagree
with what is on disk. Deleting the folder is a complete cache flush.

### Atomic writes

A cached file must be either absent or complete. A partial file would be a
**permanent corrupt hit**: `path.exists()` is true, and with the default
`ttl=None` it is trusted forever.

`_write_cache` therefore writes to a temporary file in the same directory
(`<name>.<random>.part`) and moves it into place with `os.replace`, which
is atomic on the same filesystem. A crash mid-write leaves a stray `.part`
file and no cache entry. `prune()` deletes any `.part` files it finds.

The same rule covers `download`: it writes the caller's file the same way,
so a failed download never leaves a truncated image at the caller's path.

### Eviction is by download age

`st_mtime` is set when an image is written, so it records when an image
was **downloaded**, not when it was last **used**. Pruning removes the
oldest downloads first, which can evict art read every day before art
fetched once yesterday.

This is a choice, not an accident. Touching `st_mtime` on every hit would
make eviction least-recently-used but break the TTL check, which reads the
same timestamp; `st_atime` is unreliable on `noatime` filesystems. With
the default TTL of forever and an optional byte cap, oldest-first is good
enough. If it ever isn't, the fix is a small access log, not a database
table.

### Concurrent fetches

Two coroutines asking for the same uncached URL at once both download it.
Because writes are atomic, the second `os.replace` simply overwrites the
first with identical bytes. That is wasted bandwidth, not corruption, and
it only happens when a caller gathers duplicate URLs. No per-URL lock.

### No file extension

Cached files carry no suffix. `get_bytes` returns `bytes`, and `download`
writes to the path the *caller* named, so the extension is never the SDK's
to choose. That is also why `file_type` leaves the config: honouring it
would mean re-encoding bytes the CDN already encoded, which means Pillow,
which means a fourth runtime dependency to do work nobody asked for.

A caller who needs to know the format can read the first few bytes, or
name their file after the size they asked for. If this turns out to be a
real nuisance, the fix is a sibling of `get_bytes` that also returns the
content type, not a cache that converts formats.

### URL safety

The cache path is derived from a URL, which makes the URL a trust boundary.
Every check is unconditional and raises `ImageError`:

1. **Scheme.** Only `https`.
2. **Host.** Only `IMAGE_HOST` (`"images.scrydex.com"`, a module constant).
   The client serves Scrydex images; there is no second code path for
   other hosts.
3. **Shape.** The path must be exactly three non-empty segments,
   `{domain}/{id}/{variant}`, none of them `.` or `..`. This is the shape
   every CDN URL has today. It also rules out the one layout clash a
   verbatim path could cause: a URL like `/gundam/EB01-001` would need a
   *file* where `EB01-001/` must be a *folder*.
4. **Containment.** The assembled path is `resolve()`d and must still be
   under the cache directory.

None of these is a candidate for simplification. If the CDN ever changes
its URL shape, check 3 fails loudly instead of the cache quietly
mis-filing images.

## The client

```python
IMAGE_HOST = "images.scrydex.com"

class ImageClient:
    def __init__(self, config: ImagesConfig | None = None) -> None: ...

    async def get_bytes(self, url: str | HttpUrl) -> bytes: ...
    async def download(self, url: str | HttpUrl, path: str | Path) -> Path: ...
    async def prune(self, max_bytes: int | None = None) -> int: ...
    async def aclose(self) -> None: ...
```

`get_bytes` is the whole of the caching logic: cache hit and fresh →
return the file's bytes; otherwise fetch, write the cache atomically,
return. `download` is `get_bytes` plus `mkdir(parents=True)` and an atomic
write to the caller's path, and returns where it went. `prune` enforces the
byte cap and clears stray `.part` files; it walks the folder in
`asyncio.to_thread` so a large cache doesn't block the event loop.
Everything public is `async`, because the rest of the SDK is.

`url` is never `None`. A Pokémon expansion's `logo` can be `None`; passing
it is a type error the checker catches, not an `ImageError` at runtime.

The private half, mapped from the first draft of this document:

| First draft | Here |
|---|---|
| `_get_cache_key()` | `_cache_path(url) -> Path` (runs every URL safety check) |
| `_get_cached()` | `_read_cache(path) -> bytes \| None` |
| `_cache_image()` | `_write_cache(path, data)` (atomic) |
| `_download_image()` | `_fetch(url) -> bytes` |
| `_validate_response()` | folded into `_fetch` |

`_validate_response` is gone because a status check and a content-type
check are four lines, and a method named after four lines is ceremony.

### How it is reached

A lazy `cached_property` on `BaseClient`:

```python
async with Scrydex() as client:
    card = await client.pokemon.get_card("me1-1")
    await client.images.download(card.images[0].get_url(), "me1-1.png")
```

Lazy matters: a caller who never touches images never creates the folder
and never opens the second `httpx.AsyncClient`. `BaseClient.close()`
closes it only if it was built, which it tests by looking for the
attribute in `vars(self)` rather than touching the property and building
the thing it is trying to close.

Because images need no credentials, this works on a local client too,
where `usage()` and `event()` raise `LocalOnlyError`:

```python
async with LocalScrydex() as client:
    await client.images.download(expansion.logo, "logo.png")
```

That is a property worth keeping rather than an accident: `LocalScrydex`
means no *metered* API, and images are not metered.

### The first prune

`max_cache_bytes` is enforced once per client, before the first fetch, plus
whenever `prune()` is called. It cannot run when the client is built:
`client.images` is a synchronous `cached_property`, and a property cannot
`await`. Instead `ImageClient` holds a `_pruned` flag, and the first call
to `get_bytes` (or `download`) runs `prune()` before doing anything else.

It does not run after every download: a stat walk per image would turn a
thousand-card sweep into a thousand walks of a growing folder.

## Expansion art

`expansion.logo` and `expansion.symbol` are passed to the client as bare
URLs, **by design**:

```python
await client.images.download(card.images[0].get_url(ImageSize.SMALL), "card.png")
await client.images.download(expansion.logo, "logo.png")
await client.images.download(expansion.symbol, "symbol.png")
```

Two things are deliberately **not** done to make expansion art look like
card art:

- **`logo` and `symbol` are not added to `ImageSize`.** They are not sizes
  of anything. `ImageSize` describes the three versions of one card image;
  adding them would make `CardImage.get_url(ImageSize.LOGO)` look valid
  when it can never work.
- **They are not wrapped in a `CardImage` or a new `ExpansionImage`
  model.** The API gives two plain URLs, and the models mirror the API. A
  wrapper would be a model with no behaviour, there only for symmetry.

The asymmetry is in the data: a card has an image with sizes, an expansion
has two separate images. `get_url(size)` exists because card art needs a
size chosen; expansion art doesn't, so the URL is already the answer. Do
not "fix" this.

## Configuration

```python
class ImagesConfig(ConfigModel):
    directory:       Path | None           = Field(default_factory=default_image_dir)
    ttl:             TTL | None            = None
    max_cache_bytes: NonNegativeInt | None = None
    timeout:         Seconds               = 30.0
```

`ImagesConfig` replaces the `ImageCacheConfig` name used in earlier plans,
so `config.images` and `client.images` match. Any remaining references to
the old name are updated in Phase 8.

**`directory`** takes the same three states as `storage.db_path`, and the
difference between the last two is again whether the key is given at all:
left out entirely gives `images/` in the per-user cache directory; a path
gives that folder; `None` gives no disk cache, and every call downloads
again. A `default_factory` rather than a plain default is what tells those
two apart.

**`ttl`** is how long a cached image is trusted. `None`, the default, means
forever, and `0` means the same, reusing `StorageConfig`'s
`_zero_ttl_is_forever` validator. Forever is right: card art does not
change, and an expansion that reprints art gets a new ID.

**`max_cache_bytes`** mirrors `storage.max_response_bytes`. It is enforced
before the first fetch and on every `prune()` call (see
[The first prune](#the-first-prune)).

**`timeout`** is separate from `http.timeout` because an image is a
hundred times the size of an API page: 30 seconds against the API's 10.

### Dropped from the first draft

- **`default_size`**: the methods take a URL now, so there is no size left
  to default. Size selection lives on `CardImage.get_url`, which is where
  the three URLs are.
- **`max_concurrent`**: there is no bulk method to bound. A caller who
  wants ten images writes `asyncio.gather` over ten calls.
- **`file_type`**: see [No file extension](#no-file-extension).

## Errors

One new class:

```python
class ImageError(ScrydexException):
    """Raised when an image could not be fetched, or its URL refused."""

    def __init__(
        self, message: str, *, url: str, status_code: int | None = None
    ) -> None: ...
```

Deliberately not an `APIError`: the metered API was not involved, and a
caller catching `APIError` to count what a run cost would be wrong to
catch this. A request that never completes at all reaches the caller as
the underlying `httpx` exception, unwrapped, which is the precedent
`APIError`'s own docstring sets.

One class, not a hierarchy. A 404, a refused host and a refused URL shape
all mean "no bytes for you", and nothing in the SDK branches on which.

## Model changes

`CardImage` gains the one method the stale duplicate already had:

```python
def get_url(self, size: ImageSize = ImageSize.LARGE) -> HttpUrl:
    return getattr(self, size.value)
```

Nothing else about it moves or changes. `ImageSize` is imported from
`lib/common`, so this adds no edge out of `models/`. Expansion models do
not change.

## Testing

Unit tier, and all of it passes with no API key and no network.

- `_cache_path` is a pure function from a URL to a `Path`: a table test
  over a card URL, a logo URL, a symbol URL, a foreign host, an `http://`
  URL, a two-segment URL (`/gundam/EB01-001`), a four-segment URL, a
  traversal attempt, and an empty path.
- Hit, miss and expiry against `tmp_path`, with `st_mtime` set by
  `os.utime` rather than by waiting.
- **Atomic write:** make the write fail halfway (patch the write to raise
  after a partial chunk). The final path must not exist, and the next
  `get_bytes` must fetch again rather than return the partial bytes.
- **`.part` cleanup:** `prune()` removes stray `.part` files.
- `_fetch` against `httpx.MockTransport`: a 200 image, a 404, and a 200
  that is secretly JSON.
- `prune` against a `tmp_path` folder of known sizes: the oldest go, the
  newest stay, and the return count is what was unlinked.
- **First prune:** with `max_cache_bytes` set, the first `get_bytes` prunes
  once; the second does not.
- `directory=None` downloads every time and writes nothing.
- `client.images` is not built until it is touched, and `close()` on an
  untouched client does not build it.

## Rejected options

### Rejected: an `images/` feature package

Gathering `ImageClient`, `ImageSize`, `ImageType` and `CardImage` into one
`scrydex/images/` package would give images a single directory, but:

- **It breaks the layout rule for one feature only.** The SDK sorts code
  by kind (`models/`, `lib/`, `config/`), not by feature. `CardPrice` is
  not in a `prices/` package, and `CardImage` sits beside it for the same
  reason (`architecture.md`: "Shared model | type alone | `CardPrice`,
  `CardImage`").
- **It points the model layer at a client.** `models/card_image.py` would
  import `ImageSize` from a package whose `__init__.py` also loads the
  client and `httpx`.
- **It undoes the model-generics work.** `CardImage[D: DomainModel]`
  belongs with the other generic shared models.

The single point of entry is provided instead by the top-level exports
for end users and the [Where everything lives](#where-everything-lives)
table for maintainers. If grouping by feature is ever wanted, it is an
architecture change for the whole SDK, not for images alone.

### Rejected: an `api/images.py` wrapper

A fifteen-line `httpx` wrapper under `api/` would let the current
`architecture.md` rule survive word for word. It would be two files where
one does, and would protect nothing, since image downloads are not
metered. The rule is reworded instead (see [Stratum](#stratum)).

### Rejected: a `scrydex_images` table

The URL path is already a unique, human-readable key, and the filesystem
already answers every question a table would. A table would add a
migration, a repository, and a second record that can disagree with what
is on disk.

## Open questions

1. **Should `get_bytes` be able to report the content type?** Deferred
   until someone wants it. Noted here so the answer is "add a sibling
   method", not "give the cache a format column".
2. **Does anything want the image cache queryable from SQL?** The
   integrity proposal mentions media integrity ("a card's image URL
   returns 404"). If that work wants to record per-URL failures, a table
   is where it would go, but for integrity's reasons, not for caching's.

## Phases

0. **Approve the `architecture.md` carve-out** (see [Stratum](#stratum)).
   Owner's call. Nothing below starts until it is approved.
1. `lib/common/image_size.py`, and `ImageSize` added to
   `lib/common/__init__.py` → verify: `pytest tests/unit`.
2. `config/images.py`, wired into `ScrydexConfig` as `images` → verify: a
   config test asserting the three `directory` states.
3. `ImageError` in `errors.py` → verify: it is exported and is not an
   `APIError`.
4. `images.py`, and the three files under `images/` deleted → verify: the
   `_cache_path` table test, the atomic-write and `.part` tests, and the
   `MockTransport` tests.
5. `CardImage.get_url` → verify: a model test over all three sizes.
6. `BaseClient.images` and the `close()` path → verify: the laziness and
   first-prune tests.
7. Top-level exports: `ImageClient`, `ImagesConfig`, `ImageError`,
   `ImageSize` added to `scrydex/__init__.py`'s `__all__` → verify: the
   surface test.
8. `docs/`: `architecture.md`'s reworded rule and tree, `config.md`'s new
   section (and any `ImageCacheConfig` references renamed), and a new
   reference document for the image client.