# Module: clients.client

- Stage: verified
- File: endpoint/src/endpoint/clients/client.py

## Considered

- auth.renewable-E1 (now clients.checks-01) is clients.checks-01. cache.cache-E1 (now clients.checks-02) is clients.checks-02, which also changes one line of `check_cache`.
- `check_cache` looks only at `get`. A cache with an awaited `set` and a plain `get` is not a plausible object.
- `closed` is set before `transport.close()`, so a failed close is not retried. The documented promise is that a second call does nothing.
- `request` and `follow` repeat their twins in `async_client`. One body cannot both block and await.

Every mutation tried is in `../original/modules/clients.client.md`.

## Minor

- none

## Unproven

- none
