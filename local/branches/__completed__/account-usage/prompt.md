# Task: Implement v5 Account Usage (`scrydex.account`)

Read `.local/v5/account-usage/notes.md` first. It is the design for this task.
Where this prompt and the notes disagree, this prompt wins, and you update the
notes to match (see "Notes updates").

## Before writing any code

Survey what exists and report back briefly before changing anything:

1. Every import or use of `Plan` and `Feature` (currently in `scrydex.lib`),
   including config, domain feature gating, the startup check, and tests.
2. `AccountUsage` / `DailyUsage` in `scrydex.api`, the code that calls the
   account usage endpoint, and where startup reads the monthly allowance and
   calls `Plan.from_credits`.
3. How `ScrydexConfig` accepts a plan today.
4. Whether the client methods are sync or async. Match that style.

## Target layout

```text
src/scrydex
|-- account/
    |-- __init__.py    # re-exports the public names, defines __all__
    |-- namespace.py   # AccountNamespace (reached as client.account)
    |-- plan.py        # Feature, Plan (moved as-is)
    |-- usage.py       # AccountUsage, DailyUsage (moved as-is)
```

## Requirements

### `plan.py`
- Move the existing plan module from `scrydex.lib` without changing its
  behavior. Keep `Feature`, `Plan`, `from_credits`, the credit and feature
  tables, and the docstrings.
- Keep its rule for an unknown allowance: `from_credits` returns `None`, and
  the client refuses to start unless the config names the plan.
- The module must not import the HTTP layer or config.

### `usage.py`
- Move `AccountUsage` and `DailyUsage` from `scrydex.api` unchanged.

### `namespace.py`
- Add `AccountNamespace`, exposed on the unified client as `client.account`.
  Users never construct it directly, so it is not in `__all__`.
- `get_usage() -> AccountUsage`: calls the account usage endpoint through the
  existing data-API HTTP client. Move the existing call here rather than
  writing a new one.
- `resolve_plan() -> Plan | None`: calls `get_usage()`, then passes the
  monthly allowance to `Plan.from_credits`.
- Startup plan detection goes through `client.account.resolve_plan()`. The
  resolution order and the refuse-to-start behavior stay exactly as they are.

### Remove the old locations
- The SDK is unreleased, so there are no compatibility re-exports. Remove
  `Plan` and `Feature` from `scrydex.lib`, and `AccountUsage` / `DailyUsage`
  from `scrydex.api`, including their `__all__` entries.
- Update every import across `src/` and the tests.

## Conventions (must follow)
- Imports from another package use the absolute path, package level:
  `from scrydex.account import Plan`, never `from scrydex.account.plan import Plan`.
- Inside `account/`, sibling modules use single-dot imports
  (`from .usage import AccountUsage`). Never use `..` parent imports.
- `scrydex.account.__all__` exports `AccountUsage`, `DailyUsage`, `Feature`,
  and `Plan`. Don't change the top-level `scrydex` exports.
- Game domains must not import from each other. `account` is not a game
  domain, and any domain may import from `scrydex.account`.
- Write