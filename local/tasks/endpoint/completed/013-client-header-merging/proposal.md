# 013: Merge client headers without regard to case

- **Priority:** low
- **Status:** proposed 2026-12-21

## Problem

Header names do not depend on case, and Endpoint merges them that way at every step
but one. The constructor joins the class's `HEADERS` and the caller's `headers=` as
plain dictionaries (`src/endpoint/clients/base.py:109`). When the spelling differs,
both are sent:

```text
User-Agent: mine/1
user-agent: other/2
```

That is a captured request from `NWS("mine/1", headers={"user-agent": "other/2"})`.
Which one wins depends on the server, so the caller's override may do nothing.

## Examples affected

- [GitHub](../../github.md): `headers={"accept": ...}` does not replace the class's
  `Accept`.
- [NWS](../../nws.md): builds its own `User-Agent` the same way, so it repeats the
  mistake.

## Proposed change

- Use the existing `merge_headers` in the constructor.
- Make `merge_headers` also fold repeated names inside one mapping, with the last one
  winning. NWS's own merge is then corrected without changing NWS.

Both are a few lines, and neither depends on an API.

## Alternatives

- **Leave it to each example.** GitHub only sets `HEADERS`, so it has nothing to fix.
- **Lowercase every name.** Also correct, but changes how each header looks in tests,
  mocks and debugging.
- **Raise on a duplicate.** Overriding a default is a normal thing to do.

## Compatibility

Only a client that was sending the same header twice changes. The caller's value is
now the only one sent.

## Review

**Overall:** proceed. The bug is confirmed and both changes are correct. The code
gets shorter.

Paths are relative to `endpoint/`. With both changes applied to a copy of the
package, the suite (without `test_docs.py`) and strict `mypy` passed.

### Recommendations

#### Use `merge_headers` in the constructor

- **Verdict:** accept
- **Reason:** `src/endpoint/clients/base.py:109` joins plain dictionaries.
  `NWS("mine/1", headers={"user-agent": "other/2"})` held both names. Every later step
  already uses `merge_headers`.
- **Change:** `merge_headers(type(self).HEADERS, headers or {})`

#### Fold repeated names inside one mapping

- **Verdict:** accept
- **Reason:** without it, a wrapper that merges headers itself still sends both. It
  is also right for `RequestOptions.headers`, which goes through the same function.
- **Change:** none to the rule. This replaces the function's three lines and does both
  jobs, keeping the last spelling and value:

  ```python
  pairs = (*base.items(), *extra.items())
  return dict({name.lower(): (name, value) for name, value in pairs}.values())
  ```

  An overridden header now keeps its original position instead of moving to the end.
  HTTP gives no meaning to the order of different names, and no test depends on it.

### Required cascading changes

- `merge_headers`'s docstring (`src/endpoint/messages/headers.py:43`): state the rule
  for one mapping.
- `tests/`: test a class default overridden in another case, and one mapping holding
  both spellings.
- `CHANGELOG.md`: "Headers differing only by case are no longer sent twice" is already
  listed as fixed. Extend that entry to cover the constructor.

### Out of scope

- `HEADERS` is not merged down the class hierarchy, while `ERRORS` is. A subclass that
  sets `HEADERS` drops its parent's. That may be intended, so it needs its own
  decision.

### Conflicts and dependencies

- Do it before **009**, whose NWS pattern relies on it.
- **014** as reviewed also merges headers through this function.

### Open questions

- None.
