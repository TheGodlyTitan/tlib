# Changes from the previous SDK

## Exports and names

- `ConnectionFailedError` is new. A lost connection raises it, not an `httpx`
  error.
- `Migration` is no longer exported. There is one schema and nothing to migrate.
- `scrydex.events.PAYLOAD_FREE_EVENTS`, never exported from `scrydex`, is gone.
- `transport=` is new on the clients, for tests. The images use it too.
- The two SDKs cannot be installed side by side, since both import as `scrydex`.
- `PokemonRepository` is no longer exported from `scrydex.pokemon`, and the class
  attributes `API_VERSION` and `NAMESPACE_BASE` are gone.
- The default database is in a new folder. Old database files are not used.

## Reads, syncs and credits

- A read that asks for data an event marked stale buys it again, and so does a
  read of a row older than `entity_ttl`. The old stored body does not answer.
- Tasks that want the same answer buy it once. A failure is shared too. A refusal
  by the plan is each task's own.
- `max_age` spares a sync by age alone, also after an event marked prices stale.
- A sync stores without validating. Reading a bad record is what reports it.
- A sync counts distinct rows stored, and skips a record without an ID.
- A single record that a sync paid for and cannot store raises.
- A collection with a record that cannot be a row counts as read for `max_age`,
  and is never complete for searches.
- A coverage date is that of its oldest page.
- An ID that is not text cannot be a row.
- Marks of stale data are stored in the database file, so clients share them.

## Arguments

- Slashes around an ID are kept, so `/me1-1/` is another ID. A `?` is encoded.
- An ID that cannot be part of a path, such as `""`, raises `LibraryError`, and
  nothing is sent.
- A closed client raises `LibraryError`, not `RuntimeError`, for every call.
- `limit` and `n` must be whole numbers, or `TypeError` is raised.
- A listing order can be given as text. An unknown one raises `ValueError`.

## Events

- An event marks its game's rows, whichever client receives it.
- A delivery is answered once its rows are marked. If that fails the answer is
  500. A repeat meanwhile gets 503.
- A malformed `Content-Length` is answered 400. A missing one is 411.
- `start()` opens the port before `on_ready`, and closes the client if no secret
  is set. A signature with two timestamps is refused.

## Storage and images

- The database runs in WAL mode. SQLite's refusals raise `StorageError`.
- An image over 32 MiB is refused.
- An image whose cache write fails is still returned, with a warning. `download`
  raises if your file cannot be written.
- Image names that differ only by letter case or a Windows short name never
  share a cached file.
- `:`, `\`, a trailing dot or space and unprintable characters are refused in
  image URLs on every system.
- `client.images` raises `LibraryError` after `close`.

## Known limit, as before

If one record leaves a collection and another joins it between two pages, the
total is unchanged and a record can be missed.
