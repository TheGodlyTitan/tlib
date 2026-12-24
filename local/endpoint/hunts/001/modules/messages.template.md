# Module: messages.template

- Stage: verified
- File: endpoint/src/endpoint/messages/template.py

## messages.template-01: Path errors show a URL's password and query

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/messages/template.py:139`, `endpoint/src/endpoint/messages/template.py:66`, `endpoint/src/endpoint/messages/template.py:74`. `PathTemplate.render`, line 139; `PathTemplate.parse`, lines 66 and 74
- Files: `endpoint/src/endpoint/messages/template.py`, `endpoint/tests/test_messages.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The messages print the path as it is. A complete URL can reach `render` with user information in it, so the password goes into the exception text and into logs. A relative path with a query shows the query, which may hold a key. `parse` will see complete URLs too once messages.addresses-02 is applied. This is Elsewhere entry messages.addresses-E1 (this fault). It is confirmed.

### Evidence

Script (`Api.HOST = "https://api.test"`, `MockTransport([])`):
```python
api.request("GET", "https://me:hunter2@api.test/{id}", dict)
api.request("GET", "/x/{id}?api_key=SECRET", dict)
```
```
RequestValidationError path 'https://me:hunter2@api.test/{id}' is missing a value for id
RequestValidationError path '/x/{id}?api_key=SECRET' is missing a value for id
```
  `messages/origins.py`, `hide_credentials`, exists for this and other URL errors use it.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/template.py:65-67`:

```python
            raise DefinitionError(
                f"path {template!r} contains a malformed placeholder; each "
                f"brace must belong to one {{identifier}}",
```

`endpoint/src/endpoint/messages/template.py:73-75`:

```python
            raise DefinitionError(
                f"path {template!r} repeats the placeholder(s) {listed}; "
                f"each may appear once",
```

`endpoint/src/endpoint/messages/template.py:138-140`:

```python
            raise RequestValidationError(
                f"path {self.template!r} is missing a value for {listed}",
            )
```

### Context

- **Callers:** `PathTemplate` is used at `endpoint/src/endpoint/binding/resolve.py:47`, `endpoint/src/endpoint/binding/resolve.py:132`, `endpoint/src/endpoint/components/base.py:73`, `endpoint/src/endpoint/components/base.py:87`, `endpoint/src/endpoint/components/base.py:89`, `endpoint/src/endpoint/components/base.py:156`, `endpoint/src/endpoint/messages/addresses.py:25`, `endpoint/src/endpoint/messages/addresses.py:53` and 10 more places. Found by searching for the name.
- **Same fault elsewhere:** also reported as messages.addresses-E1, below.
- **Related findings:** messages.addresses-03, messages.origins-01, messages.addresses-02, messages.template-02.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_core.py`, `endpoint/tests/test_messages.py`.

**messages.addresses-E1, seen from `messages.addresses`: Path errors from PathTemplate show a URL's password**

`PathTemplate.render` ("is missing a value for") prints `self.template` as it is. For a complete URL with user information, the password is in the exception text. The two messages in `parse` print their input the same way; they see complete URLs once messages.addresses-02 is applied.

Verdict: confirmed -- covered by messages.template-01

`api.request("GET", "https://me:hunter2@api.test/{id}", dict)` raises `RequestValidationError path 'https://me:hunter2@api.test/{id}' is missing a value for id`. `hide_credentials` in `messages/origins.py` is the existing tool.

### Fix

**The verifier's correction. It wins over the first proposal below:**

Same cause as messages.addresses-03. It relies on messages.origins-01 for a malformed URL.

**First proposal:**

```python
from .origins import hide_credentials
...
f"path {hide_credentials(template)!r} contains a malformed "
f"placeholder; each brace must belong to one {{identifier}}",
...
f"path {hide_credentials(template)!r} repeats the "
f"placeholder(s) {listed}; each may appear once",
...
f"path {hide_credentials(self.template)!r} is missing a "
f"value for {listed}",
```
  Alone, this passes `tests` (1603 passed, 1 skipped), ruff and mypy. The "unknown placeholder" message in `addresses` is messages.addresses-03. If messages.template-02 is applied too, wrap the path in its new message the same way.

**Trade-offs and behavior changes:**

The messages no longer show user information or a query. So `/a?f={` is reported as `'/a'`, without the brace at fault. A declared path such as `@me/{id`, with no leading slash, is shown as `me/{id` (`/users/@me/{id` is unchanged). No return value changes, and nothing runs on a successful call. These were the only differences over 19 odd inputs and the script above. After the fix the two calls show `'https://api.test/{id}'` and `'/x/{id}'`.

### Test

```python
url = "https://me:hunter2@a.test/{id}"
with pytest.raises(RequestValidationError) as error:
    PathTemplate(url, frozenset({"id"})).render({})
assert "hunter2" not in str(error.value)
with pytest.raises(DefinitionError) as error:
    PathTemplate.parse(url + "{")
assert "hunter2" not in str(error.value)
```

The hunt named no test file. `endpoint/tests/test_messages.py` is where tests of this code are now.

### Verified

confirmed -- both messages rerun; the fix alone passes the suite, ruff and mypy

## messages.template-02: A placeholder in a declared path's query lets a value add parameters

- Severity: medium
- Type: bug
- Where: `endpoint/src/endpoint/messages/template.py:63-78`, `endpoint/src/endpoint/messages/template.py:144`. `PathTemplate.parse`, lines 63-78; `render`, line 144
- Files: `endpoint/src/endpoint/messages/template.py`, `endpoint/tests/test_messages.py`
- Depends: messages.addresses-01
- Status: open
- Question: What should a `{placeholder}` in the query part of a path do? Recommended: Refuse it, in declared paths and in relative `request` paths, and point to `Query` or `params=`. The tested fix refuses it only in declared paths and sends it as plain text in `request` paths. Refusing in both is a small change that has not been tested.
- Note: none

### Problem

`parse` accepts a placeholder after `?` or `#`. `render` then encodes the value with the path rules, which leave `&`, `=` and `+` as they are. A value can add or change query parameters. messages.addresses-01 covers the same fault for `request` paths, but its fix is in `fill_address` and does not reach declared operations. No example client writes such a path, so this is low.

### Evidence

Script (`Search` is a namespace with `PATH = "/search"`, mounted on a client with `HOST = "https://api.test"` and a `MockTransport`):
```python
@operation.get("?type={kind}", response=dict)
def find(self, kind: str): ...
@operation.get("/x?type={kind}", response=dict)
def other(self, kind: str, q: str = "a"): ...

api.s.find("a&admin=true")
api.s.other("a&admin=true#x")
```
  URLs sent:
```
https://api.test/search/?type=a&admin=true
https://api.test/search/x?type=a&admin=true%23x
```
  `SEGMENT_SAFE` is chosen for a path segment (RFC 3986 `pchar`), not for a query.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/template.py:62-79`:

```python

        names = PARAM_PATTERN.findall(normalised)
        if re.search("[{}]", PARAM_PATTERN.sub("", normalised)):
            raise DefinitionError(
                f"path {template!r} contains a malformed placeholder; each "
                f"brace must belong to one {{identifier}}",
            )

        duplicates = {name for name in names if names.count(name) > 1}
        if duplicates:
            listed = ", ".join(sorted(duplicates))
            raise DefinitionError(
                f"path {template!r} repeats the placeholder(s) {listed}; "
                f"each may appear once",
            )

        return cls(template=normalised, params=frozenset(names))

```

`endpoint/src/endpoint/messages/template.py:143-145`:

```python
            name = match.group(1)
            return render_named(name, values[name], encode_segment)

```

### Context

- **Callers:** `PathTemplate` is used at `endpoint/src/endpoint/binding/resolve.py:47`, `endpoint/src/endpoint/binding/resolve.py:132`, `endpoint/src/endpoint/components/base.py:73`, `endpoint/src/endpoint/components/base.py:87`, `endpoint/src/endpoint/components/base.py:89`, `endpoint/src/endpoint/components/base.py:156`, `endpoint/src/endpoint/messages/addresses.py:25`, `endpoint/src/endpoint/messages/addresses.py:53` and 10 more places. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_core.py`, `endpoint/tests/test_messages.py`.

### Fix

**Decided when all findings were combined. This wins over the rest:**

- D3: also refuse a placeholder in the query of a relative `request` or `url_for` path. This part is new: write its test, and check that a complete URL and a followed link holding `{` still work.
- messages.addresses-01 before -02. The new message of messages.template-02 also needs `hide_credentials`.
- messages.addresses-01 and messages.template-02. Chosen: See D3. Why: They treat the same path in two ways.

**The verifier's correction. It wins over the first proposal below:**

`?q={query}` sends `AT&T` as `q=AT` plus an empty `T`, and `C++` as `C` and two spaces, with no error. The binder accepts the declaration, and GitHub, an API an example client uses, publishes this template form (`https://api.github.com/search/repositories?q={query}{&page,per_page,sort,order}`). No declaration in the repo writes it. The fix as written is right: refuse it.

**First proposal:**

Refuse it in `parse`, after the malformed-placeholder check.
```python
start = re.search("[?#]", normalised)
if start and PARAM_PATTERN.search(normalised, start.start()):
    raise DefinitionError(
        f"path {template!r} has a placeholder in its query or "
        f"fragment; pass it as a parameter instead",
    )
```
  Alone, this passes `tests` (1603 passed, 1 skipped), ruff and mypy.

**Trade-offs and behavior changes:**

Public behaviour changes. A declared path, mount path or relative `request` path with a placeholder after `?` or `#` now raises `DefinitionError`. It used to fill it, also with safe values. The user writes a method argument without the placeholder, which is sent as a query parameter. Literal queries such as `?type=x` still work. These are the only differences over 19 odd inputs. Once messages.addresses-01 is applied, `request` paths never reach this check with their query. `parse` runs on each mount access and `request` call, and goes from about 1.9 to 2.35 us (`/items`) and 2.5 to 3.05 us (two-part path), measured twice. A mount access takes about 10 us and a mocked call about 76 us.

### Test

```python
for path in ("/a?x={y}", "/a#{y}"):
    with pytest.raises(DefinitionError, match="query or fragment"):
        PathTemplate.parse(path)
assert PathTemplate.parse("/a?type=x").template == "/a?type=x"
```

The hunt named no test file. `endpoint/tests/test_messages.py` is where tests of this code are now.

### Verified

revised -- real, but the severity is too low: ordinary values are corrupted, not only hostile ones Severity was low when first reported.

## messages.template-03: A template built directly has no placeholders

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/messages/template.py:49`. `PathTemplate.params`, line 49
- Files: `endpoint/src/endpoint/messages/template.py`, `endpoint/tests/test_messages.py`, `endpoint/tests/public_interface.txt`
- Depends: none
- Status: open
- Question: Fill in a `PathTemplate`'s `params` when they are left out, or make them required? Recommended: Fill them in. The signature stays.
- Note: none

### Problem

`PathTemplate` is public, and `params` defaults to empty. The docstring says `params` holds every name in `template`. `PathTemplate("/a/{id}")` breaks that. `render` then skips the missing check and raises a bare `KeyError`, and `join` allows two `{id}`.

### Evidence

```
PathTemplate("/a/{id}").params                              -> frozenset()
PathTemplate("/a/{id}").render({})                          -> KeyError 'id'
PathTemplate("/a/{id}").join(PathTemplate("/b/{id}"))       -> /a/{id}/b/{id}
```
  The only direct callers, `join` and `fill_address`, always pass `params`.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/template.py:48-50`:

```python
    template: str
    params:   frozenset[str] = field(default_factory=frozenset[str])

```

### Context

- **Callers:** not searched: the finding names no single function or class.

### Fix

**The verifier's correction. It wins over the first proposal below:**

Keep the default and fill it in: in `PathTemplate`, `def __post_init__(self) -> None:` / `if not self.params:` / `object.__setattr__(self, "params", frozenset(PARAM_PATTERN.findall(self.template)))`. Tried alone: 1604 passed with a test, ruff and mypy clean, and `tests/public_interface.txt` is untouched. Test: `PathTemplate("/a/{id}").params == frozenset({"id"})`, and `render({})` raises `RequestValidationError`. Wrong non-empty `params` can still be passed, as with the reviewer's fix.

**First proposal:**

Remove the default, so the mistake fails at once.
```python
from dataclasses import dataclass
...
params:   frozenset[str]
```
  Update line 281 of `tests/public_interface.txt` to `(template: str, params: frozenset[str]) -> None`. Alone, with that line, this passes `tests` (1603 passed, 1 skipped), ruff and mypy.

**Trade-offs and behavior changes:**

Public API change. `PathTemplate("/x")` with one argument now raises `TypeError`, even where the path has no placeholder. `parse` is unaffected. A grep of `src`, `tests` and `examples` found no one-argument call. Wrong `params` can still be passed on purpose.

### Test

`tests/test_public_interface.py` records the signature.

The hunt named no test file. `endpoint/tests/test_messages.py` is where tests of this code are now.

### Verified

revised -- real on a public class, but a smaller fix keeps the signature

## messages.template-04: The module docstring says a template is parsed only once

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/messages/template.py:3-4`. module docstring, lines 3-4
- Files: `endpoint/src/endpoint/messages/template.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

It says a template is parsed once when a component is declared. `Mount.__get__` parses the mount path on each access, and `url_for` parses each `request` path on each call. A reader would think parse cost does not matter.

### Evidence

`mounts/mount.py`, `Mount.template` calls `PathTemplate.parse(self.declared)` or `child.path_template()`, which parses `PATH`. `messages/addresses.py` line 56 parses `path`. `parse` takes about 2 us of a 10 us mount access.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/template.py:2-5`:

```python

A template is parsed once when a component or operation is declared, and
rendered on every call. Rendering encodes each value as a single path
segment, so an identifier containing ``/`` stays one segment instead of
```

### Context

- **Callers:** not searched: the finding names no single function or class.

### Fix

```python
An operation's template is parsed once, when it is declared. A mount's path
and a ``request`` path are parsed each time they are used. Rendering encodes
each value as a single path segment, so an identifier containing ``/`` stays
one segment instead of silently becoming two.
```
  Alone, this passes `tests` (1603 passed, 1 skipped) and ruff. Caching is not worth it for 2 us.

**Trade-offs and behavior changes:**

None. Docstring only.

### Test

None possible beyond reading.

### Verified

confirmed -- `Mount.template` and `fill_address` call `parse` on each use

## messages.template-05: PARAM_PATTERN's docstring promises Python identifiers

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/messages/template.py:32`. `PARAM_PATTERN`, line 32
- Files: `endpoint/src/endpoint/messages/template.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

It says names follow Python identifiers. The pattern takes ASCII only. `{café}` is refused as malformed, though `café` is a valid identifier.

### Evidence

`"café".isidentifier()` is `True`. `PathTemplate.parse("/{café}")` raises `DefinitionError ... each brace must belong to one {identifier}`.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/template.py:31-33`:

```python
PARAM_PATTERN = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")
"""Matches one ``{name}`` placeholder. Names follow Python identifiers."""

```

### Context

- **Callers:** `PARAM_PATTERN` is used at `endpoint/src/endpoint/messages/addresses.py:52`, `endpoint/src/endpoint/messages/template.py:63`, `endpoint/src/endpoint/messages/template.py:146`, `endpoint/src/endpoint/messages/template.py:150`. Found by searching for the name.

### Fix

Change the text, not the pattern: `Names are ASCII identifiers.` Alone, this passes `tests` and ruff.

**Trade-offs and behavior changes:**

None. Docstring only.

### Test

None needed.

### Verified

confirmed -- `{café}` is refused as malformed

## messages.template-06: Name characters, extra slashes and render messages are not tested

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/messages/template.py:31`, `endpoint/src/endpoint/messages/template.py:84`, `endpoint/src/endpoint/messages/template.py:137`, `endpoint/src/endpoint/messages/template.py:144`. lines 31, 84, 137 and 144
- Files: `endpoint/tests/test_template.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The whole `tests` folder passes when a name may not start with `_` or hold a digit, when several trailing slashes are kept, when the missing names are left out of the message, and when a refused value is not named.

### Evidence

Mutations 1, 2, 9, 21 and 22 below survive: 1603 passed, 1 skipped.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 31 | A name may not start with `_` | `tests` | survived | messages.template-06 |
| 2 | 31 | A name may not hold digits | `tests` | survived | messages.template-06 |
| 9 | 84 | `return text` (many trailing slashes kept) | `tests` | survived | messages.template-06 |
| 21 | 144 | `encode_segment` without the name | `tests` | survived | messages.template-06 |
| 22 | 137 | `listed = ""` | `tests` | survived | messages.template-06 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/messages/template.py:30-32`:

```python

PARAM_PATTERN = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")
"""Matches one ``{name}`` placeholder. Names follow Python identifiers."""
```

`endpoint/src/endpoint/messages/template.py:83-85`:

```python
        text = template if template.startswith("/") else f"/{template}"
        return text.rstrip("/") + "/" if text.endswith("/") else text

```

`endpoint/src/endpoint/messages/template.py:136-138`:

```python
        if missing:
            listed = ", ".join(missing)
            raise RequestValidationError(
```

`endpoint/src/endpoint/messages/template.py:143-145`:

```python
            name = match.group(1)
            return render_named(name, values[name], encode_segment)

```

### Context

- **Callers:** not searched: the finding names no single function or class.

### Fix

Add `tests/test_template.py`:
```python
import pytest

from endpoint import PathTemplate, RequestValidationError


def test_a_name_may_start_with_an_underscore_and_hold_digits():
    assert PathTemplate.parse("/{_a}/{v2}").params == frozenset({"_a", "v2"})


def test_repeated_trailing_slashes_become_one():
    assert PathTemplate.parse("/a//").template == "/a/"


def test_render_names_every_missing_value():
    with pytest.raises(RequestValidationError, match="missing a value for a, b"):
        PathTemplate.parse("/{b}/{a}").render({})


def test_a_refused_value_is_named():
    with pytest.raises(RequestValidationError, match="'id' cannot be sent"):
        PathTemplate.parse("/{id}").render({"id": ".."})
```
  With these, all five mutations are caught, and the suite gives 1607 passed, 1 skipped. ruff passes.

**Trade-offs and behavior changes:**

None. Tests only.

### Test

The tests above.

### Verified

confirmed -- mutations 1, 2, 9, 21 and 22 rerun: each passes the full `tests` folder and fails with the proposed tests

## Considered

- messages.addresses-E1 (now messages.template-01) is not rejected. It is messages.template-01.
- `__iter__` repeats what `params` holds, and nothing in `src` calls it. It gives declaration order, is public, documented and tested.
- `render` ignores extra values. The docstring says why: a bound component passes all it holds.
- `join` returns `self` or `other` unchanged for the root. The object is frozen, so sharing it is safe.
- `params` and `PARAM_PATTERN` can both give the names. `params` is stored for fast set work.
- A declared path such as `"?page=1"` gets a leading slash, so it is sent as `/items/?page=1`. The docstring says a path is normalised to start with `/`. messages.addresses-01 changes this for `request` paths only. I found no declared operation that writes a path this way.
- A leading `//` in a path is kept. It stays on the client's host, because the host is put in front.

Every mutation tried is in `../original/modules/messages.template.md`.

## Minor

- none

## Unproven

- none
