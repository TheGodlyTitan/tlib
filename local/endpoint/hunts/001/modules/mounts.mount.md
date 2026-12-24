# Module: mounts.mount

- Stage: verified
- File: endpoint/src/endpoint/mounts/mount.py

## mounts.mount-01: A malformed mount path is not refused until first use

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/mounts/mount.py:63`, `endpoint/src/endpoint/mounts/mount.py:136`. `Mount.__init__` (line 63); parsed in `template` (line 136)
- Files: `endpoint/src/endpoint/mounts/mount.py`, `endpoint/tests/test_client.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`@operation.get("/{bad")` fails when the class is defined. `@namespace(path="/{bad")` defines cleanly and fails only when the mount is read. An SDK with no `check_operations` test ships it.

### Evidence

```python
class M(Client):
    HOST = "https://api.test"
    @namespace(path="/{bad")
    def items(self) -> Items: ...          # no error
M(transport=MockTransport()).items
```
```
DefinitionError path '/{bad' contains a malformed placeholder; each brace must belong to one {identifier}
```
`operations/base.py` line 90 parses an operation's path at declaration.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/mounts/mount.py:62-64`:

```python
        statics: Mapping[str, object],
    ) -> None:
        self.declared = path
```

`endpoint/src/endpoint/mounts/mount.py:135-137`:

```python
        if self.declared is not None:
            return PathTemplate.parse(self.declared)
        return child.path_template()
```

### Context

- **Callers:** `Mount` is used at `endpoint/src/endpoint/mounts/decorators.py:23`, `endpoint/src/endpoint/mounts/decorators.py:29`, `endpoint/src/endpoint/mounts/decorators.py:34`, `endpoint/src/endpoint/mounts/decorators.py:60`, `endpoint/src/endpoint/mounts/decorators.py:70`, `endpoint/src/endpoint/mounts/decorators.py:76`, `endpoint/src/endpoint/mounts/decorators.py:81`, `endpoint/src/endpoint/mounts/decorators.py:98` and 4 more places. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_client.py`, `endpoint/tests/test_core.py`.

### Fix

**Decided when all findings were combined. This wins over the rest:**

- After proposal 022, mounts.decorators-01 covers `@mount` in place of `@namespace` and `@resource`, and mounts.mount-01 parses the path into the field that 022 adds.

**First proposal:**

In `Mount.__init__`:
```python
if path is not None:
    PathTemplate.parse(path)  # refuses a malformed one here
self.declared = path
```

**Trade-offs and behavior changes:**

A module with a broken mount that is never read now fails to import. `repr` and `declared` are unchanged. Runs once per declaration, not per call. Full `tests` folder (1603 passed, 1 skipped), ruff and mypy pass.

### Test

`pytest.raises(DefinitionError, match="malformed")` around the class statement.

The hunt named no test file. `endpoint/tests/test_client.py` is where tests of this code are now.

### Verified

confirmed -- the class defines and the first read raises, on 3.12 and 3.14; fix alone passes suite, ruff, mypy

## mounts.mount-02: A `type` alias of a component is called "not a Namespace or Resource"

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/mounts/mount.py:96-118`. `Mount.resolve_child` (lines 96-118)
- Files: `endpoint/src/endpoint/mounts/mount.py`, `endpoint/tests/test_client.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

A mount annotated with a PEP 695 alias of a component is refused, with a message that is wrong about what the alias names. Aliases are accepted elsewhere (I-002).

### Evidence

```python
type Alias = Items
class A(Client):
    HOST = "https://api.test"
    @namespace()
    def items(self) -> Alias: ...
A(transport=MockTransport()).items
```
```
DefinitionError @namespace 'items' returns Alias, which is not a Namespace or Resource subclass
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/mounts/mount.py:95-119`:

```python

        hints      = type_hints(self.fn, self.owner)
        annotation = hints.get("return")

        written = written_annotations(self.fn).get("return")
        if annotation is None and written is not None:
            raise DefinitionError(
                f"@{self.kind} {self.name!r} returns {written!r}, which cannot "
                f"be resolved at runtime; declare the component at module "
                f"level and import it outside TYPE_CHECKING",
            )
        if annotation is None:
            raise DefinitionError(
                f"@{self.kind} {self.name!r} has no return annotation; it "
                f"must name the component class it mounts",
            )
        origin = get_origin(annotation)
        named  = annotation if origin is None else origin
        if not (isinstance(named, type) and issubclass(named, BaseComponent)):
            raise DefinitionError(
                f"@{self.kind} {self.name!r} returns {annotation!r}, which is "
                f"not a Namespace or Resource subclass",
            )

        if origin is not None:
```

### Context

- **Callers:** `Mount` is used at `endpoint/src/endpoint/mounts/decorators.py:23`, `endpoint/src/endpoint/mounts/decorators.py:29`, `endpoint/src/endpoint/mounts/decorators.py:34`, `endpoint/src/endpoint/mounts/decorators.py:60`, `endpoint/src/endpoint/mounts/decorators.py:70`, `endpoint/src/endpoint/mounts/decorators.py:76`, `endpoint/src/endpoint/mounts/decorators.py:81`, `endpoint/src/endpoint/mounts/decorators.py:98` and 4 more places. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_client.py`, `endpoint/tests/test_core.py`.

### Fix

**The verifier's correction. It wins over the first proposal below:**

Stop on an alias already seen:

      aliases: set[object] = set()
      while isinstance(annotation, TypeAliasType) and annotation not in aliases:
          aliases.add(annotation)
          annotation = annotation.__value__

Checked: an alias of `Items` mounts; `type A = A` gives "returns A, which is not a Namespace or Resource subclass"; suite, ruff, mypy pass.

**First proposal:**

Import `TypeAliasType` from `typing`, and before the `annotation is None` check:
```python
while isinstance(annotation, TypeAliasType):
    annotation = annotation.__value__
```

**Trade-offs and behavior changes:**

Only annotations that are refused today change. A generic alias used with arguments (`type L[M] = Listing[M]`, then `L[Page]`) is still refused. An alias of a name that cannot be resolved raises `NameError` from `__value__` instead of `DefinitionError`. Full `tests` folder, ruff and mypy pass.

### Test

The script above returns a mounted `Items`.

The hunt named no test file. `endpoint/tests/test_client.py` is where tests of this code are now.

### Verified

revised -- real, but the loop as written never ends for `type A = A`, which is refused with an error today

## mounts.mount-03: No test checks what a child mount inherits from a fixed parent

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/mounts/mount.py:177`, `endpoint/src/endpoint/mounts/mount.py:195`, `endpoint/src/endpoint/mounts/mount.py:206`. `Mount.__get__` (lines 177, 195, 206)
- Files: `endpoint/tests/test_client.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Nothing checks that a value fixed by a parent's mount stays fixed in the children. Without it `bind` on a child silently replaces it. Nothing checks either that a fixed value equal on the wire to a bound one (`"5"` and `5`) is accepted.

### Evidence

Mutations 19, 25 and 29 survived the full `tests` and `examples` folders (2036 passed, 1 skipped each).

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 19 | 177 | parent's `fixed` dropped | related + full | survived | mounts.mount-03 |
| 25 | 195 | `same_segment` -> `!=` | related + full | survived | mounts.mount-03 |
| 29 | 206 | `fixed` holds only this mount's statics | related + full | survived | mounts.mount-03 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/mounts/mount.py:176-178`:

```python
            bound   = dict(obj.bound)
            fixed   = obj.fixed
            lineage = obj.lineage
```

`endpoint/src/endpoint/mounts/mount.py:194-196`:

```python
        for name, value in self.statics.items():
            if name in bound and not same_segment(bound[name], value):
                raise DefinitionError(
```

`endpoint/src/endpoint/mounts/mount.py:205-207`:

```python
            bound   = {**bound, **self.statics},
            fixed   = fixed | self.statics.keys(),
            lineage = lineage,
```

### Context

- **Callers:** `Mount` is used at `endpoint/src/endpoint/mounts/decorators.py:23`, `endpoint/src/endpoint/mounts/decorators.py:29`, `endpoint/src/endpoint/mounts/decorators.py:34`, `endpoint/src/endpoint/mounts/decorators.py:60`, `endpoint/src/endpoint/mounts/decorators.py:70`, `endpoint/src/endpoint/mounts/decorators.py:76`, `endpoint/src/endpoint/mounts/decorators.py:81`, `endpoint/src/endpoint/mounts/decorators.py:98` and 4 more places. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_client.py`, `endpoint/tests/test_core.py`.

### Fix

Test only.
```python
# a namespace mounted with group=1, holding a resource
with pytest.raises(DefinitionError, match="fixed to 1"):
    api.ones.item.bind(group=2)
# a mount fixing region="5" under a parent bound with region=5 mounts
```

**Trade-offs and behavior changes:**

None: tests only.

### Test

The assertions above fail under mutations 19, 29 and 25.

The hunt named no test file. `endpoint/tests/test_client.py` is where tests of this code are now.

### Verified

confirmed -- mutations 19, 25, 29 pass `tests` and each fails the proposed assertions

## Considered

- A mount cannot name its owner's type parameter (`-> Listing[T]` inside `Records[T]`). The docstring says so and the message says what to do.
- `__get__` makes a new component on each read. The components guide says so.
- A static that names a placeholder only declared beneath makes every read walk the tree (`child.declared_params()`): 8.7 -> 30 µs with 30 operations (timeit, Python 3.14). It is small beside a request and no example does it.
- `template()` parses the path on each read. It costs a few µs.
- `placeholders` passes `seen`, but `bind` and the unknown-static check call `declared_params()` without it. Self-mounting still ends (`test_a_component_mounting_itself_still_binds`).

Every mutation tried is in `../original/modules/mounts.mount.md`.

## Minor

- none

## Unproven

- none
