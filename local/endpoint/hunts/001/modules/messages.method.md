# Module: messages.method

- Stage: verified
- File: endpoint/src/endpoint/messages/method.py

## Considered

- `OpMethod` repeats much of the standard library's `http.HTTPMethod` (Python 3.11+). It is a recorded public name, and the two differ: `HTTPMethod` also has `CONNECT` and `TRACE`. Swapping it would change the public interface and no caller suffers today.
- `TRACE` is not in `IDEMPOTENT_METHODS`, though HTTP counts it as safe. It is not an `OpMethod` member, no client here uses it, and leaving it out errs towards not retrying. `retry=True` allows it.
- `IDEMPOTENT_METHODS` is typed `frozenset[str]`, not `frozenset[OpMethod]`. Its readers test plain strings against it (engine/requests.py:97, messages/request.py:88).
- `IDEMPOTENT_METHODS` has no `_` and is not exported from `endpoint`. Two other modules read it, so it is shared inside the package and not part of the top-level public names.
- The docstring says a method outside the set is passed as a plain string. That works through `operation(...)` and `client.request(...)`, and docs/operations.md says the same.
- `PUT` and `DELETE` are retried without a key. HTTP defines both as idempotent.

Every mutation tried is in `../original/modules/messages.method.md`.

## Minor

- none

## Unproven

Checked later. `../original/unproven.md` has the results, and `findings.md` what is left.

* `QUERY` is not in `IDEMPOTENT_METHODS`, so a `QUERY` call is not retried unless `retry=True` or it carries a key. httpx2 knows the method. To settle it: check that the published HTTP specification for `QUERY` calls it idempotent (I did not check), and find an API that uses it. The present behaviour is the cautious one.
