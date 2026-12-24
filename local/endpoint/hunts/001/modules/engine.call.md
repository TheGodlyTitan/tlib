# Module: engine.call

- Stage: verified
- File: endpoint/src/endpoint/engine/call.py

## Considered

- `accepts_any_2xx` repeats `Response.is_success`. A call needs a function of the status alone.
- `strip_credentials` removes only the headers in `CREDENTIAL_HEADERS`. `docs/guides/authentication.md` states this for hand-set headers.
- `without_credentials` keeps `params`. A query key is added by `Auth.apply`, which an unsigned call never runs, and `direct_call` leaves client defaults out for another origin.

Every mutation tried is in `../original/modules/engine.call.md`.

## Minor

- none

## Unproven

- none
