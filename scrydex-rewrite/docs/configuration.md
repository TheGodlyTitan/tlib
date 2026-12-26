# Configuration

`ScrydexConfig` holds every setting. A client takes one, or builds one from the
environment.

```python
from datetime import timedelta

from scrydex import Scrydex, ScrydexConfig

config = ScrydexConfig(
    storage={"entity_ttl": timedelta(hours=6)},
    http={"timeout": 30},
)
client = Scrydex(config)
await client.close()
```

| Option | Default | Meaning |
|---|---|---|
| `api_key`, `team_id` | `SCRYDEX_API_KEY`, `SCRYDEX_TEAM_ID` | Needed by every client except `LocalScrydex`. |
| `plan` | read from the account | `"starter"`, `"growth"`, `"professional"` or `"enterprise"`. |
| `http.timeout` | `10.0` | Seconds to connect, and to wait for each part of an answer. It does not limit a whole request. |
| `http.max_retries` | `3` | Extra attempts after a lost connection, a timeout or a 429. |
| `http.base_url` | `https://api.scrydex.com` | Where requests go. |
| `storage.enabled` | `True` | `False` keeps the database in memory only. |
| `storage.db_path` | `None` | `None` is `scrydex.db` in your cache folder. The parent folder must exist. |
| `storage.endpoint_ttl` | `None` | How long a stored response answers. `None` or `0` is forever. |
| `storage.entity_ttl` | `None` | How long a stored row answers. `None` or `0` is forever. |
| `storage.max_response_bytes` | `None` | Prune old response bodies on opening to fit this size. |
| `images.enabled` | `True` | Whether images are cached on disk. |
| `images.directory` | `None` | `None` is `images` in your cache folder. |
| `images.ttl` | `None` | How long a cached image is trusted. |
| `images.max_cache_bytes` | `None` | Prune the image folder to this size before a client's first download. It can grow past it until then. |
| `images.timeout` | `30.0` | Seconds for one image. |
| `webhook` | `None` | Set it to receive [events](events.md). |
| `webhook.secret` | `SCRYDEX_WEBHOOK_SECRET` | The signing secret. |
| `webhook.host`, `port`, `path` | `127.0.0.1`, `8080`, `/scrydex` | Where `run()` listens. |

The cache folder is `%LOCALAPPDATA%\Cache\scrydex-rewrite` on Windows,
`~/Library/Caches/scrydex-rewrite` on macOS, and `$XDG_CACHE_HOME` or
`~/.cache` plus `scrydex-rewrite` on Linux.

A request is retried after a random wait of up to 0.5 seconds. That limit doubles
each time, up to 8 seconds. If a
`Retry-After` header asks for more than 8 seconds, the error is raised at once.
Server errors (5xx) are not retried.

## Files

`from_json` and `from_dict` load settings. Keyword arguments win, and merge into
a section. `generate_json` writes a file and its JSON Schema. It writes the
secrets as `null`, which means "read the environment".

```python
from scrydex import ScrydexConfig

ScrydexConfig().generate_json("scrydex.json", overwrite=True)
config = ScrydexConfig.from_json("scrydex.json", http={"max_retries": 1})
```

## Plans

The plan is found from your monthly credit allowance. It decides what can be
asked for: the Starter plan has raw prices only, and the others have everything.
If the allowance matches no plan, `UnknownPlanError` is raised. Set `plan` then.
