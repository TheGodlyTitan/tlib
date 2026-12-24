# mounts.mount
Verdict: minor changes
Verified: 2026-12-23, 2 confirmed, 1 revised, 0 rejected

## mounts.mount-01: A malformed mount path is not refused until first use
- Verdict:   confirmed -- the class defines and the first read raises, on 3.12 and 3.14; fix alone passes suite, ruff, mypy
- Final severity: low
- Where:     `Mount.__init__` (line 63); parsed in `template` (line 136)
- Type:      contract
- Severity:  low
- Problem:   `@operation.get("/{bad")` fails when the class is defined. `@namespace(path="/{bad")` defines cleanly and fails only when the mount is read. An SDK with no `check_operations` test ships it.
- Evidence:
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
- Fix:       In `Mount.__init__`:
  ```python
  if path is not None:
      PathTemplate.parse(path)  # refuses a malformed one here
  self.declared = path
  ```
- Trade-off: A module with a broken mount that is never read now fails to import. `repr` and `declared` are unchanged. Runs once per declaration, not per call. Full `tests` folder (1603 passed, 1 skipped), ruff and mypy pass.
- Test:      `pytest.raises(DefinitionError, match="malformed")` around the class statement.

## mounts.mount-02: A `type` alias of a component is called "not a Namespace or Resource"
- Verdict:   revised -- real, but the loop as written never ends for `type A = A`, which is refused with an error today
- Final severity: low
- Correction: Stop on an alias already seen:

        aliases: set[object] = set()
        while isinstance(annotation, TypeAliasType) and annotation not in aliases:
            aliases.add(annotation)
            annotation = annotation.__value__

  Checked: an alias of `Items` mounts; `type A = A` gives "returns A, which is not a Namespace or Resource subclass"; suite, ruff, mypy pass.
- Where:     `Mount.resolve_child` (lines 96-118)
- Type:      bug
- Severity:  low
- Problem:   A mount annotated with a PEP 695 alias of a component is refused, with a message that is wrong about what the alias names. Aliases are accepted elsewhere (I-002).
- Evidence:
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
- Fix:       Import `TypeAliasType` from `typing`, and before the `annotation is None` check:
  ```python
  while isinstance(annotation, TypeAliasType):
      annotation = annotation.__value__
  ```
- Trade-off: Only annotations that are refused today change. A generic alias used with arguments (`type L[M] = Listing[M]`, then `L[Page]`) is still refused. An alias of a name that cannot be resolved raises `NameError` from `__value__` instead of `DefinitionError`. Full `tests` folder, ruff and mypy pass.
- Test:      The script above returns a mounted `Items`.

## mounts.mount-03: No test checks what a child mount inherits from a fixed parent
- Verdict:   confirmed -- mutations 19, 25, 29 pass `tests` and each fails the proposed assertions
- Final severity: low
- Where:     `Mount.__get__` (lines 177, 195, 206)
- Type:      test
- Severity:  low
- Problem:   Nothing checks that a value fixed by a parent's mount stays fixed in the children. Without it `bind` on a child silently replaces it. Nothing checks either that a fixed value equal on the wire to a bound one (`"5"` and `5`) is accepted.
- Evidence:  Mutations 19, 25 and 29 survived the full `tests` and `examples` folders (2036 passed, 1 skipped each).
- Fix:       Test only.
  ```python
  # a namespace mounted with group=1, holding a resource
  with pytest.raises(DefinitionError, match="fixed to 1"):
      api.ones.item.bind(group=2)
  # a mount fixing region="5" under a parent bound with region=5 mounts
  ```
- Trade-off: None: tests only.
- Test:      The assertions above fail under mutations 19, 29 and 25.

## Elsewhere
None.

## Mutations
Tests run for each: test_core, test_declarations, test_binding, test_generics, test_inventory (267). A mutation that passed them was also run against all of `tests` and `examples`.

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 78 | `check_name` removed | related | caught | |
| 2 | 76 | `check_mount` in `__set_name__` removed | related | caught | |
| 3 | 78 | namespace checked against `COMPONENT_NAMES` | related | caught | |
| 4 | 78 | resource checked against `CLIENT_NAMES` | related | caught | |
| 5 | 93 | child not reused (cache check removed) | related + full | caught | |
| 6 | 100 | "cannot be resolved" branch removed | related | caught | |
| 7 | 106 | missing-annotation branch removed | related | caught | |
| 8 | 113 | any class accepted as a component | related | caught | |
| 9 | 121 | open type parameter accepted | related | caught | |
| 10 | 126 | generic alias mounts the bare class | related | caught | |
| 11 | 129 | `self.child` never stored | related + full | caught | |
| 12 | 135 | declared path ignored | related | caught | |
| 13 | 142 | `placeholders` drops the child's | related | caught | |
| 14 | 142 | `placeholders` drops the mount's | related | caught | |
| 15 | 164 | `check_mount` in `__get__` removed | related | caught | |
| 16 | 170 | client bound values dropped | related | caught | |
| 17 | 176 | component bound values dropped | related | caught | |
| 18 | 175 | parent prefix dropped | related | caught | |
| 19 | 177 | parent's `fixed` dropped | related + full | survived | mounts.mount-03 |
| 20 | 178 | lineage dropped | related | caught | |
| 21 | 185 | `check_mode` removed | related | caught | |
| 22 | 189 | static named only beneath is refused | related | caught | |
| 23 | 189 | unknown static accepted | related | caught | |
| 24 | 195 | bound conflict not checked | related | caught | |
| 25 | 195 | `same_segment` -> `!=` | related + full | survived | mounts.mount-03 |
| 26 | 205 | bound overrides statics | related + full | survived | No matter: where both exist they are equal on the wire |
| 27 | 205 | statics not bound | related | caught | |
| 28 | 206 | statics not fixed | related | caught | |
| 29 | 206 | `fixed` holds only this mount's statics | related + full | survived | mounts.mount-03 |
| 30 | 67 | `statics` not copied | related + full | survived | No matter: the decorators pass a fresh dict |
| 31 | 180 | non-client, non-component returns `None` | related + full | caught | |
| 32 | 215 | mode words swapped in the message | related | caught | |
| 33 | 213 | parent mode read from `AsyncClient` only | related + full | caught | |
| 34 | 161 | class access returns `None` | related | caught | |

## Considered and kept
- A mount cannot name its owner's type parameter (`-> Listing[T]` inside `Records[T]`). The docstring says so and the message says what to do.
- `__get__` makes a new component on each read. The components guide says so.
- A static that names a placeholder only declared beneath makes every read walk the tree (`child.declared_params()`): 8.7 -> 30 µs with 30 operations (timeit, Python 3.14). It is small beside a request and no example does it.
- `template()` parses the path on each read. It costs a few µs.
- `placeholders` passes `seen`, but `bind` and the unknown-static check call `declared_params()` without it. Self-mounting still ends (`test_a_component_mounting_itself_still_binds`).

## Unproven
None.
