# Phase 9 — merge the two duplicated config validators

**Thread 2, second of two.** Read
`.local/branches/code-placement/upgrade-prompt.md` and `progress.md` before
this file. Phase 3 lands first.

Proposal: §8 "Phase 9". Finding F12.

## Why

Two validators are written twice, in `config/images.py` and `config/storage.py`:

| Rule | `images.py` | `storage.py` |
|---|---|---|
| zero TTL means forever | `_zero_ttl_is_forever` at `:115-123` (field `ttl`) | `_zero_ttl_is_forever` at `:126-134` (fields `endpoint_ttl`, `entity_ttl`) |
| a path without the switch is two answers | `_folder_needs_a_cache` at `:125-136` | `_path_needs_storage` at `:150-161` |

## Files you may touch

- `src/scrydex/config/types.py`
- `src/scrydex/config/model.py`
- `src/scrydex/config/images.py`
- `src/scrydex/config/storage.py`

Nothing else.

## The two halves are not equally shareable — read this before choosing

**The TTL rule is genuinely identical.** Same body, same comment in substance,
only the field names differ:

```python
if value == 0 or value == timedelta(0):
    return None
return value
```

**The path rule is not.** The two differ in the attribute they read
(`directory` vs `db_path`), the switch they read is the same (`enabled`), and
each raises a message naming its own field. Merging them means passing the
field name and the message in — which is an abstraction over two call sites.
Under the preamble's "no new abstractions" rule, **leave the path pair alone**
unless the merge is genuinely smaller than the duplication. State which you did
and why in `progress.md`.

## The trap in the `TTL`-type route

The proposal offers two routes for the TTL rule: a `field_validator` on
`ConfigModel`, or a `BeforeValidator` on the `TTL` annotated type in
`config/types.py:28-31`. **The second route probably does not work.** Every
field is declared `TTL | None` (`images.py:79`, `storage.py:82`, `storage.py:89`),
so a `BeforeValidator` inside the `TTL` branch that returns `None` still has to
satisfy `timedelta` in that branch — it does not reach the `None` arm of the
union. That is very likely why the original was written as a model-level
`field_validator` in the first place.

Try it if you want the smaller diff, but **prove it with a test before you keep
it**: a `ttl=0` and a `ttl=timedelta(0)` must both validate to `None` on both
models. If it fails, take the `ConfigModel` route:

```python
@field_validator("*", mode="before")  # or name the fields explicitly
```

and note the finding in `progress.md`.

The `ConfigModel` route has its own cost: `ConfigModel` at
`src/scrydex/config/model.py:14` is the base for *every* config model, not just
these two, so a blanket `"*"` validator rewrites zeros on fields that are not
TTLs. Scope it to the three field names, or put the hook on a narrow mixin
rather than on `ConfigModel` itself. Both duplicate-removals are worse than the
duplication if they change a field that was not duplicating anything.

## Check

```sh
.venv/Scripts/python.exe -m pytest tests/unit/config -q
grep -rn "_zero_ttl_is_forever" src
```

`test_generate_json.py` uses `tmp_path`. If fixture setup fails with WinError 5 on `pytest-of-albie`, rerun the same tests with access to pytest's temporary directory, as in phase 1. <!-- added by phase 1 -->

The grep must return **one** definition (was 2), or zero if you took the
annotated-type route and proved it works.

`tests/unit/config/test_config.py` is the suite that covers this; if it does
not already assert `ttl=0` → `None` on both models, add that case — it is the
behaviour the merge must not change.

Then the full gate from the preamble.

## When it lands

1. Commit phase 9, `progress.md` in the same commit.
2. End of thread 2. Update **`prompts/phase-4.md`** per the handoff protocol.
   Phase 4 touches no config file, so this phase most likely changes nothing
   for it — say so in `progress.md` rather than editing the file.
