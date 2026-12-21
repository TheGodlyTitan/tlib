# Images

The API serves image URLs. This is what turns one into bytes, and what
keeps it from being downloaded twice.

One client, one config section, and a cache that is a folder rather than a
table. Scope is deliberately narrow: one image in, bytes or a file out. No
bulk fetch, no format conversion, no thumbnailing.

```python
async with Scrydex() as client:
    card = await client.pokemon.get_card("me1-1")
    await client.images.download(card.images[0].get_url(), "me1-1.png")
```

Everything lives in `scrydex/images.py`, beside the strata rather than in
them. It imports `config/`, `lib/` and `errors.py`, no game namespace
and no model, and nothing imports it but `core/client.py`. It holds the one
`httpx.AsyncClient` outside `api/`, which
[architecture.md](architecture.md#strata) carves out by name: image bytes
cost no credits, are served from another host, and are in no table in
`scrydex.db`, so there is nothing here to reach around.

| Piece | Lives in |
|---|---|
| `ImageClient`, `IMAGE_HOST`, the paths and the prune | `images.py` |
| `ImagesConfig` | `config/images.py` |
| `ImageError` | `errors.py` |
| `CardImage`, and `get_url` on it | `models/card_image.py` |
| `ImageSize` | `lib/common/image_size.py` |

## The client

```python
class ImageClient:
    async def get_bytes(self, url: str | HttpUrl) -> bytes: ...
    async def download(self, url: str | HttpUrl, path: str | Path) -> Path: ...
    async def prune(self, max_bytes: int | None = None) -> int: ...
    async def aclose(self) -> None: ...
```

`get_bytes` is the whole of the caching logic: a cache hit that is still
fresh returns the file's bytes, and anything else fetches, writes the cache
atomically, and returns. `download` is `get_bytes` plus an atomic write to
the path the caller named, which it returns. `prune` enforces the byte cap
and clears abandoned `.part` files. Everything public is `async`, because
the rest of the SDK is.

`timeout` is its own setting rather than `http.timeout`, because an image
is far larger than an API page: 30 seconds against the API's 10.

### How it is reached

`client.images`, a lazy `cached_property` on `BaseClient`. A caller who
never touches images never creates the folder and never opens the second
`httpx.AsyncClient`, and `close` closes it only if it was built — which it
tests by looking in `vars(self)` rather than reading the property and
building the thing it means to close.

Images need no credentials, so this works on a local client too, where
`usage` and `event` raise `LocalOnlyError`:

```python
async with LocalScrydex(config) as client:
    await client.images.download(expansion.logo, "logo.png")
```

That is a property worth keeping rather than an accident: `LocalScrydex`
means no *metered* API, and images are not metered.

### What the methods take

A URL, as a `str` or an `HttpUrl`, and never a size. One parameter with one
meaning for card art and expansion art alike:

```python
await client.images.download(card.images[0].get_url(ImageSize.SMALL), "card.png")
await client.images.download(expansion.logo, "logo.png")
await client.images.download(expansion.symbol, "symbol.png")
```

A card has one image at three sizes, so it gets a `CardImage` and
`CardImage.get_url(size)` chooses between them. An expansion has two
separate images, `logo` and `symbol`, as bare `HttpUrl | None` keys. Both
mirror the API, and the asymmetry is in the data rather than in the SDK —
see [models.md](models.md). A client that only accepted `CardImage` could
not download a set symbol.

Two things are deliberately **not** done to make expansion art look like
card art. `logo` and `symbol` are not added to `ImageSize`, which describes
the three versions of one card image: adding them would make
`CardImage.get_url(ImageSize.LOGO)` look valid when it can never work. And
they are not wrapped in a model, which would be a model with no behaviour,
there only for symmetry.

`url` is never `None`. A Pokémon expansion's `logo` can be, and passing it
is a type error the checker catches, not an `ImageError` at runtime.

## The cache

The cache path is the URL's path after the host, verbatim. Every URL the
CDN serves is `{tcg}/{id}/{variant}`, which is already the folder layout:

```text
<cache_dir>/
├── scrydex.db
└── images/
    ├── gundam/
    │   ├── EB01-001/large
    │   ├── EB01-logo/logo
    │   └── EB01-symbol/symbol
    └── pokemon/
        └── me1-1/small
```

`<cache_dir>` is the same per-user directory `scrydex.db` defaults into, so
one folder holds everything the SDK caches. `images.enabled` and
`images.directory` split the same way as `storage.enabled` and
`storage.db_path` — see
[config.md](config.md#storageenabled-switches-storagedb_path-locates).
`directory` says only where the folder goes, and `null` or a missing key
both give `images` under `<cache_dir>`, resolved by
`ImagesConfig.resolve_directory()` when the client is built. `enabled=False`
is the switch: there is no in-memory image cache, so it downloads every time
and writes nothing.

The filesystem is the whole index. There is no `scrydex_images` table, no
migration step and no repository, and nothing that can disagree with what is
on disk. Deleting the folder is a complete flush.

| Question | Answered by |
|---|---|
| Is it cached? | `path.exists()` |
| Is it fresh? | `time.time() - path.stat().st_mtime < ttl` |
| How big is the folder? | `sum(p.stat().st_size for p in rglob("*"))` |
| What goes first under the cap? | The oldest `st_mtime` |

Cached files carry no suffix. `get_bytes` returns `bytes` and `download`
writes to the path the *caller* named, so the extension is never the SDK's
to choose. That is also why there is no `file_type` setting: honouring one
would mean re-encoding bytes the CDN already encoded, which means a fourth
runtime dependency to do work nobody asked for — see
[distribution.md](distribution.md). A caller who needs to know the format
can read the first few bytes.

### Expiry

`images.ttl` is how long a cached image is trusted. `None`, the default,
means forever, and so does `0`. Forever is right here in a way it is not
for a price: card art does not change, and an expansion that reprints art
gets a new ID.

### Atomic writes

A cached file is either absent or complete. A partial one would be a
**permanent corrupt hit**: `path.exists()` is true, and with the default
`ttl` of forever it would be trusted for good.

So the bytes go to a `<name>.<random>.part` file in the same directory and
are moved into place with `os.replace`, which is atomic on one filesystem.
A crash mid-write leaves a stray `.part` and no cache entry. `download`
writes the caller's file the same way, so a failed download never leaves a
truncated image at the caller's path, and a `.part` file is never a cache
hit — a URL whose own last segment ends in `.part` is refused.

### The byte cap

`images.max_cache_bytes` mirrors `storage.max_response_bytes` and is
enforced once per client, before the first fetch, plus whenever `prune` is
called. It cannot run when the client is built: `client.images` is a
synchronous property and a property cannot `await`. It does not run after
every download either — a stat walk per image would turn a thousand-card
sweep into a thousand walks of a growing folder.

The walk runs in `asyncio.to_thread`, so a large cache does not block the
event loop. `prune` also deletes `.part` files older than an hour; a younger
one may belong to a write still in flight.

Eviction is by **download age**, not by use. `st_mtime` records when an
image was written, so the oldest downloads go first, which can evict art
read every day before art fetched once yesterday. That is a choice:
touching `st_mtime` on every hit would make eviction least-recently-used but
break the TTL check, which reads the same timestamp, and `st_atime` is
unreliable on `noatime` filesystems. With a TTL of forever and an optional
cap, oldest-first is good enough. If it ever is not, the fix is a small
access log, not a table.

### Concurrent fetches

Two coroutines asking for the same uncached URL at once both download it.
Because the writes are atomic, the second `os.replace` overwrites the first
with identical bytes. That is wasted bandwidth, not corruption, and it
happens only when a caller gathers duplicate URLs. There is no per-URL lock.

## URL safety

The cache path is derived from a URL, which makes the URL a trust boundary:
it names a path that is about to be written to. Four checks, every one of
them unconditional, and each raises `ImageError`:

1. **Scheme.** Only `https`.
2. **Host.** Only `IMAGE_HOST`, `images.scrydex.com`. The client serves
   Scrydex images, and there is no second code path for other hosts.
3. **Shape.** Exactly three non-empty segments, `{tcg}/{id}/{variant}`,
   none of them `.`, `..`, or a `.part` name. This is the shape every CDN
   URL has today, and it rules out the one layout clash a verbatim path
   could cause: a URL like `/gundam/EB01-001` would need a *file* where
   `EB01-001/` must be a *folder*.
4. **Containment.** The assembled path is `resolve()`d and must still be
   under the cache directory, which catches a symlinked parent that the
   segment check cannot see.

They run with no cache configured too, so a foreign host is refused whether
or not there is a folder to protect. None of them is a candidate for
simplification: if the CDN ever changes its URL shape, check 3 fails loudly
instead of the cache quietly mis-filing images.

## Errors

`ImageError` carries the `url` and, where the host answered, the
`status_code`. It is raised for a refused URL, a failure status, and a `200`
whose body is not an image.

It is deliberately **not** an `APIError`: the metered API was not involved,
so a caller catching `APIError` to account for what a run cost would be
wrong to catch this one. A request that never completed at all reaches the
caller as the underlying `httpx` exception, unwrapped, which is the
precedent `APIError` sets — see [errors.md](errors.md).

One class, not a hierarchy. A 404, a refused host and a refused URL shape
all mean "no bytes for you", and nothing in the SDK branches on which.

## What is not here

- **Bulk download.** A caller who wants ten images writes `asyncio.gather`
  over ten calls, which is also why there is no `max_concurrent`.
- **Format conversion.** The cache stores what the CDN sent.
- **A content-type method.** Deferred until someone wants it; the answer
  would be a sibling of `get_bytes`, not a format column on the cache.
- **A `scrydex_images` table.** The URL path is already a unique,
  human-readable key, and the filesystem answers every question a table
  would. If the integrity work ever wants per-URL failures recorded, that
  is a table for integrity's reasons, not for caching's.

## Testing

Unit tier, offline, and all of it passes with no API key:
`tests/unit/test_images.py` answers through `httpx.MockTransport` and caches
into `tmp_path`. The ages a TTL and a prune order read are set with
`os.utime` rather than waited for.

What is asserted: the path table over every URL shape the API serves and
every one the client refuses; the hit that follows a miss; a 404 and a `200`
that is secretly JSON; `enabled=False` downloading every time and writing
nothing; a write that dies before the rename leaving neither a cache entry
nor a `.part`; expiry; the cap taking the oldest download first and sparing
a young `.part`; and the cap running once per client rather than once per
fetch. `client.images` being lazy, and `close` not building it, are in
`tests/unit/core/test_client.py`.
