# Testing your own code

Every client takes `transport=`. Give it a mock and nothing is sent. It covers
the images too. Closing the client closes the transport, so give each client its
own.

```python
import json

from endpoint import Request, Response
from endpoint.testing import AsyncMockTransport

from scrydex import Scrydex, ScrydexConfig


def answer(request: Request) -> Response:
    body = {"data": {
        "id": "base1", "name": "Base", "series": "Base", "total": 102,
        "printed_total": 102, "language": "English", "language_code": "EN",
        "release_date": "1999/01/09", "is_online_only": False,
        "code": "BS",
    }}
    return Response(200, {}, json.dumps(body).encode(), request)


transport = AsyncMockTransport(fallback=answer)
config = ScrydexConfig(
    api_key="test", team_id="test",
    plan="growth",                      # no usage request
    storage={"enabled": False},         # nothing written to disk
)

async with Scrydex(config, transport=transport) as client:
    expansion = await client.pokemon.get_expansion("base1")

assert expansion.name == "Base"
assert len(transport.calls) == 1
```

`request.url` and `request.params` say what was asked. A list request expects
`data`, `page`, `page_size` and `total_count` in the body. Without `plan=`, the
client first reads `/account/v1/usage`.
