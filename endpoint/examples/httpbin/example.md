# httpbin — Example specification

A service whose only purpose is to exercise HTTP clients.

| | |
|---|---|
| Host | `https://httpbin.org`, or any local copy through `host=` |
| Authentication | basic and bearer challenges |

## Structure

```text
HTTPBin / AsyncHTTPBin
├── inspect      get, post, put, patch, delete, head, form, upload
├── bodies       binary, stream, gzip, xml, text
└── behaviour    status, redirect, delay, basic_auth, bearer
```

## Contracts

- `inspect` echoes the request, so a test can see what was really sent.
- Every other operation produces one HTTP behaviour on demand.

## Usage

```python
with HTTPBin(host="http://127.0.0.1:8080") as api:
    api.inspect.get(tags=["a", "b"], x_trace="t-1")
```

## Concepts explored

The transports, engine and codecs together, over real sockets, in both
modes.

## Tests

`tests/test_httpbin.py`, against `tests/loopback.py`. The public server is never contacted.
