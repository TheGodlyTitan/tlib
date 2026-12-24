# Module: messages.async_stream

- Stage: verified
- File: endpoint/src/endpoint/messages/async_stream.py

## Checked

- The listed doubt, that a closer which raises hides the error that came first. It does not happen with a real connection, and the first error is not lost.
  - With a made-up HTTPX stream whose close raises, `read()` raises `OSError(close broke)`, and the `ReadError` that came first is its `__context__`. `Stream` does the same. This is what Python does for any `finally`. Run on 3.12 and 3.14 with httpx2 2.18.1, and on 3.12 with 2.0.0.
  - On 2.18.1 HTTPX closes its own stream when a read fails, so the replacement happens inside HTTPX, before Endpoint's closer runs. A change here would not alter it.
  - A real server that resets the connection in the middle of a body gives `TransportError` in both modes on all three setups.
  - Read in httpcore2 and anyio: closing a response only closes the socket or puts the connection back in the pool.
