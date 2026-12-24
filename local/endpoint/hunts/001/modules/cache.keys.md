# Module: cache.keys

- Stage: verified
- File: endpoint/src/endpoint/cache/keys.py

## Considered

- A body of `None` and an empty body give one key, though `Request` calls them different. A `GET` with either asks for the same thing.
- The body is hashed after the JSON with no separator. The JSON array ends itself, so two requests cannot run together into one input.
- The digest has no secret salt, so someone holding the store could test guesses of a weak credential against it. They would also hold every cached body. The docstring promises only "no credential in readable form".
- With a cache, a `date` in `options.params` raises a bare `TypeError: Object of type date is not JSON serializable` from `json.dumps`, outside the `try` in `exchange`. The cause is that the value is not turned into text before it gets here: entry messages.options-E1 (now engine.requests-01). Checked with `Client(cache=MemoryCache())` and `RequestOptions(params={"d": date(2026, 1, 1)})`. Whoever fixes that entry should check this call too.
- The `params` sort by name only is deliberate: the order of a repeated name is kept.

Every mutation tried is in `../original/modules/cache.keys.md`.

## Minor

- none

## Unproven

- none
