# v5 - Account Usage

## Overview

Plan and Usage are separate, but they belong to the same area: the account
behind the API key. Both come from the account usage endpoint, which costs
no credits, so they should live together in one directory. This also makes
the area easier to extend if the account domain grows with more endpoints.

| Piece                        | Current location | Moves to                   |
|------------------------------|------------------|----------------------------|
| `Plan`, `Feature`            | `scrydex.lib`    | `scrydex.account.plan`     |
| `AccountUsage`, `DailyUsage` | `scrydex.api`    | `scrydex.account.usage`    |
| Account usage endpoint call  | (current client) | `scrydex.account.namespace` |

```text
src/scrydex
|-- account/
    |-- __init__.py    # re-exports the public names, defines __all__
    |-- namespace.py   # AccountNamespace (client.account)
    |-- plan.py        # Feature, Plan
    |-- usage.py       # AccountUsage, DailyUsage
```

## Rules

- **One directory per API area.** Each area keeps its namespace, models, and
  logic together. Separate services on their own host
  (e.g. `images.scrydex.com`) are not namespaces of the data API
  (`api.scrydex.com`), and they get their own area.
- **Data modules do no I/O.** `plan.py` and `usage.py` hold data and pure
  logic only. The endpoint call lives in `namespace.py`. This keeps config
  able to import `Plan` without pulling in the HTTP layer
  (`config -> account.plan -> http -> config` would be a cycle).
- **Namespaces are not Clients.** "Client" means an entry point the user
  constructs (`Scrydex`, `PokemonClient`). `AccountNamespace` is only
  reached through `client.account`, so it is not in `__all__`.

## Modules

### `plan.py`

The existing plan module, moved as-is. Its behavior does not change.

- `Feature`: a `StrEnum` of the capabilities a plan gates, using the API's
  own names.
- `Plan`: a `StrEnum` of the tiers, with `monthly_credits`, `features`,
  `has()`, and `from_credits()`.
- The allowances and feature gating are documented in `docs/usage.md`.

### `usage.py`

- `AccountUsage`, `DailyUsage`: response models (`ScrydexModel`), moved
  unchanged.
- `USAGE_PATH` moves to `namespace.py`, which owns the endpoint.
  `api/http.py` imports it from `scrydex.account` to exempt the endpoint
  from the credit-cap latch; nothing in `account/` imports `scrydex.api`
  at runtime, so the two do not cycle. `api/usage.py` is deleted, and
  [http.md](../../../docs/http.md) points at the new home.

### `namespace.py`

- `AccountNamespace`, reached as `client.account`. It uses the existing
  data-API HTTP client.
- `get_usage() -> AccountUsage`
- `resolve_plan() -> Plan | None`: calls `get_usage()`, then
  `Plan.from_credits()` with the monthly allowance.

## Public API

```python
from scrydex.account import AccountUsage, DailyUsage, Feature, Plan

usage = client.account.get_usage()
client.plan.has(Feature.GRADED_PRICES)
```

## Plan Resolution

These rules are unchanged by this move:

1. If the config names a plan, it is used and no request is made. Because
   `Plan` is a `StrEnum`, config JSON takes it directly (`"plan": "growth"`).
2. Otherwise, startup calls `client.account.get_usage()` and reads
   `usage.plan`, which is `Plan.from_credits` of the allowance.
   `resolve_plan()` is that pair as one call, for a caller who wants the
   plan and not the reading; `_read_plan` cannot use it, because
   `UnknownPlanError` reports the allowance and a `Plan | None` return
   has dropped it.
3. If `from_credits` returns `None`, the client refuses to start. The SDK
   doesn't fall back to the nearest plan, because gating on a guess would
   refuse calls the account can make. Such an account names its plan in
   the config instead.

## Import Changes

| Before                                             | After                                                  |
|----------------------------------------------------|--------------------------------------------------------|
| `from scrydex.lib import Feature, Plan`            | `from scrydex.account import Feature, Plan`            |
| `from scrydex.api import AccountUsage, DailyUsage` | `from scrydex.account import AccountUsage, DailyUsage` |

The SDK is unreleased, so the old locations get no compatibility re-exports.

## Sketch

`package/` replicates what `src/scrydex/account/` would look like in
practice. It is illustrative only and is not imported by the SDK. The
shipped modules moved `Feature`, `Plan` and `USAGE_PATH` under their
existing names and bodies, so the sketch's `PlanFeature`, `AccountPlan`
and `USAGE_API_PATH` are superseded.

## Open Questions

- **Mid-run plan changes.** If the account upgrades while the client is
  running, should there be a `client.account.refresh_plan()`, or does a
  restart suffice?
- ~~**Top-level exports.**~~ `scrydex` keeps exporting `Plan` and
  `Feature`, now from `scrydex.account` rather than `scrydex.lib`. The
  root's `__all__` is unchanged.