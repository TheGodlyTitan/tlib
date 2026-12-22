# httpbin

A client for [httpbin](https://httpbin.org), a service that echoes requests and
produces HTTP behaviour on demand. Use it to see what an HTTP client really
sends. `HTTPBin` is blocking and `AsyncHTTPBin` is awaited, with the same
operations.

## Setup

From the workspace root:

```bash
pip install -e ./endpoint
PYTHONPATH=endpoint/examples python your_script.py
```

No credentials are needed. The default host is `https://httpbin.org`, and `host=`
points the client at a local copy.

## Usage

```python
from httpbin import HTTPBin

with HTTPBin(host="http://127.0.0.1:8080") as api:
    echo = api.inspect.get(tags=["a", "b"], x_trace="t-1")
    print(echo["args"], echo["headers"])
```

```python
from httpbin import AsyncHTTPBin

async with AsyncHTTPBin() as api:
    echo = await api.inspect.post({"name": "Ada"})
```

## Operations

| Call | What it does |
|---|---|
| `inspect.get(tags, text, x_trace)` | Echoes a repeated query parameter, a text one and a header |
| `inspect.post(body)`, `inspect.put(body)`, `inspect.patch(body)` | Echoes a JSON body |
| `inspect.delete()` | Echoes a `DELETE` |
| `inspect.head()` | Returns headers alone |
| `inspect.form(body)` | Echoes a form body |
| `inspect.upload(body)` | Echoes a multipart body |
| `bodies.binary(size)` | Returns that many bytes |
| `bodies.stream(size)` | Returns them as an unread stream |
| `bodies.gzip()`, `bodies.xml()`, `bodies.text()` | Returns a compressed, XML or plain text body |
| `behaviour.status(code)` | Answers with a status |
| `behaviour.redirect(times)` | Redirects that many times. The client follows five at most |
| `behaviour.delay(seconds, options)` | Answers late, to try a timeout or deadline |
| `behaviour.basic_auth(user, password)` | Accepts only those basic credentials |
| `behaviour.bearer()` | Accepts any bearer token |

The two authentication calls send whatever credentials the client was given:

```python
from endpoint import BearerAuth

with HTTPBin(auth=BearerAuth("any-token")) as api:
    print(api.behaviour.bearer()["authenticated"])
```

## Errors

A status of 400 or above raises Endpoint's exception for it, such as
`NotFoundError` from `behaviour.status(404)`.

## Development

`client.py` is generated from `aio.py` by `python -m endpoint.twin`. Edit
`aio.py`. The tests use a local server over real sockets and never contact the
public one:

```bash
pytest tests/test_httpbin.py              # from endpoint/
```
