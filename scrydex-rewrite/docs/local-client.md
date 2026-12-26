# The local client

`LocalScrydex` reads a database that a `Scrydex` client filled. It needs no
credentials and sends nothing to the API.

```python
from scrydex import LocalScrydex

async with LocalScrydex() as local:
    card = await local.pokemon.get_card("base1-4")
```

It has the same namespaces. It takes a `ScrydexConfig`; set `storage.db_path`
to read another file. The file must exist, or `StorageError` is raised.

- A record not stored raises `NotFoundError`.
- What needs the API raises `LocalOnlyError`, such as a sync or the account.
- Searches read the database.
- A card asked for with prices or reports that are marked stale counts as not
  stored.
- Images are still downloaded.
