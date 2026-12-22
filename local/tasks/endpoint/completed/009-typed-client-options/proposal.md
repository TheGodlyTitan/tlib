# 009: Typed client options

- **Priority:** medium
- **Status:** proposed 2026-12-21

## Problem

Six of the eleven examples define `__init__` to take a credential or a name, then
pass the other settings to `Client`. There is no type for those settings, so each
example gives up checking:

- `**options: object` with `# type: ignore[arg-type]`:
  `examples/congress/client.py:607`, `examples/scrydex/client.py:289` and `:349`
- `**settings: Any`: `examples/fred/client.py:138`, `examples/github/aio.py:167`,
  `examples/nws/client.py:141`, `examples/stripe/client.py:150`

`Stripe(key, timeuot=3)` passes a type checker, editors suggest nothing, and the
mistake appears as a `TypeError` at run time. Passing `auth=` fails with "got
multiple values for keyword argument 'auth'".

## Examples affected

[Congress](../../congress.md), [FRED](../../fred.md), [GitHub](../../github.md),
[NWS](../../nws.md), [Scrydex](../../scrydex.md) and [Stripe](../../stripe.md):
every example that defines a constructor.

## Proposed change

Export a `TypedDict` from `endpoint`, beside `BaseClient`:

```python
class ClientOptions(TypedDict, total=False):
    """Settings a wrapper passes on. It leaves out `auth` and `bound`."""
    host:    str | None
    timeout: float | None
    retry:   RetryPolicy | None
    ...

def __init__(self, api_key: str, **options: Unpack[ClientOptions]) -> None:
    super().__init__(auth=BearerAuth(api_key), **options)
```

`auth` and `bound` are left out because a wrapper sets them itself. One that
does not can name them as ordinary parameters. Nothing here depends on an API.

One test compares its keys with the parameters of `BaseClient.__init__`, so the
two lists cannot drift apart.

A prototype under `mypy` accepted `timeout=`, rejected `timeuot=` with "did you
mean", rejected `auth=`, and accepted `options.setdefault("retry", ...)`, which
Stripe needs.

## Alternatives

- **Leave it to each example.** Each would copy eleven settings and fall behind.
- **Write every parameter out in each wrapper.** Checked, but long, and every new
  client setting would change every wrapper.
- **One settings object, `Client(settings=...)`.** A second way to configure a
  client, and existing calls would have to change.
- **A `credential` hook that removes the constructor.** Fits a single key, but not
  NWS's `user_agent` or Scrydex's `game`.

## Compatibility

Additive, with no effect at run time. A project that adopts it may see new type
errors where it passed a wrong setting.

## Review

**Overall:** proceed with changes. The gap is real and `Unpack[TypedDict]` is the
standard answer. The test needs to check more, and the documented pattern must
cover a wrapper that adds to an option.

Paths are relative to `endpoint/`.

### Recommendations

#### Add `ClientOptions`

- **Verdict:** accept
- **Reason:** all seven constructors in the six examples hide their options, as
  described. A prototype under strict `mypy` accepted `timeout=3` and rejected
  `timeuot=3`, `auth=None`, `retry=3` and `bound={}`. The eleven settings match
  `BaseClient.__init__` (`src/endpoint/clients/base.py:71`) without `auth` and
  `bound`.
- **Change:** one correction. The text says to export it "beside `BaseClient`", but
  `endpoint` does not export `BaseClient`. Put the class in its own module,
  `src/endpoint/clients/options.py`, as `tests/test_layers.py` requires, and export
  `ClientOptions` from `endpoint.clients` and `endpoint`.

#### Leave out `auth` and `bound`

- **Verdict:** accept
- **Reason:** a wrapper that sets either would otherwise fail at run time with
  "multiple values". One that wants to pass them through can name them.
- **Change:** none

#### The constructor pattern

- **Verdict:** improve
- **Reason:** the pattern shown works only when the wrapper leaves every option
  alone. NWS merges `headers` (`examples/nws/client.py:142`). Keeping its form,
  `options.pop("headers", {})` followed by `headers=headers, **options`, fails under
  `mypy`, which still counts the popped key: `gets multiple values for keyword
  argument "headers"`. That form also crashes today on `NWS("x", headers=None)`,
  which `Client` itself accepts.
- **Change:** document a second pattern and use it in NWS. It passes strict `mypy`:

  ```python
  options["headers"] = {"User-Agent": user_agent, **(options.get("headers") or {})}
  super().__init__(**options)
  ```

#### Test that the lists agree

- **Verdict:** improve
- **Reason:** comparing only the names lets the types drift. A setting widened in
  the constructor and not in `ClientOptions` would reject valid code, and the test
  would pass.
- **Change:** compare the annotations as text as well. Both modules use
  `from __future__ import annotations`, so
  `ClientOptions.__annotations__[name].__forward_arg__` can be compared with
  `inspect.signature(BaseClient.__init__).parameters[name].annotation`. I ran this on
  Python 3.12 and 3.14 and it matched for all eleven.

### Required cascading changes

- `examples/congress/client.py`, `examples/fred/client.py`, `examples/github/aio.py`,
  `examples/nws/client.py`, `examples/scrydex/client.py` (two classes) and
  `examples/stripe/client.py`: use the type and drop each `# type: ignore[arg-type]`.
  Regenerate `examples/github/client.py` from `aio.py`.
- `docs/reference.md`: add a row, or `tests/test_docs.py` fails.
- `docs/guides/clients.md`: add a short section on writing a constructor, with both
  patterns.
- `CHANGELOG.md`: list it under Added.

### Out of scope

- Improving the run-time message for a wrong option. The `TypeError` already names it.

### Conflicts and dependencies

- **013** also touches NWS's header merge. Do 013 first; the pattern above then
  overrides `User-Agent` in any spelling.
- Any proposal that adds a constructor setting must add it here too. None of the
  current ones do: 010 adds a method, not a setting.

### Open questions

- None.
