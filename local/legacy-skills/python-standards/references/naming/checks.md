# Checker Reference

`check_naming.py` parses the package with `ast`. It never imports or runs it, so it only sees what
is written in the source. Errors are unambiguous rule breaks. Warnings are likely ones, so read the case
before fixing.

Two prefixes, two standards: `VIS` for visibility (`references/naming/visibility.md`), `CAS` for class
attribute case (`references/naming/attributes.md`).

## VIS — visibility

| Code | Sev | Catches | Known false positives / misses |
|---|---|---|---|
| VIS001 | error | `_pkg/` or `_module.py` | `__init__.py` and `__main__.py` are exempt |
| VIS002 | warning | Folder or module named `internal`, `internals`, `backend`, `core`, `private` or `impl` | Doesn't flag `utils`/`helpers`/`common`. Those are catch-alls too, so use judgment |
| VIS003 | error | `class _Name` at any nesting level | — |
| VIS004 | error | `def _name` at module level (including inside top-level `if`/`try`) | Nested functions inside functions aren't checked |
| VIS005 | error | `_NAME = ...` at module level | Also flags `_T = TypeVar("_T")`. Rename to `T`, or suppress if you must |
| VIS006 | error | `__name` methods, class attributes and any `x.__name` access | — |
| VIS007 | warning | Module with public definitions or `from` re-exports but no `__all__`. Always reported for the top `__init__.py` (no `__all__` there means nothing is public) | Skips `__main__.py` and modules that hold only `import x` lines or LU names |
| VIS008 | error | `__all__` lists an LU name | — |
| VIS009 | error | `__all__` lists a name that isn't bound in the module (and isn't a submodule) | Names created dynamically (`globals()[...]`) look missing |
| VIS010 | warning | Top `__init__.py` imports a package name but doesn't list it in `__all__` | Intentional helper imports. Drop them or suppress |
| VIS011 | warning | An exported class's public method/field annotation, or an exported function's signature, names a package class that isn't exported | Matched by class *name*; follows annotations only, not return values built in the body. Inherited public methods from unexported bases aren't checked |
| VIS012 | warning | An exported class's public method, or an exported function, has a `raise X` where `X` is a package class that isn't exported | Only direct `raise` in that function. Exceptions from helpers it calls are missed |
| VIS013 | warning | `obj._member` where `obj` isn't `self`/`cls`/`super()`/`type(self)`, outside a class that owns `_member` | Allowed: `other._x` inside a class (or subclass) that defines `_x`, `Base._X` from a subclass, namedtuple's `_replace`/`_asdict`/`_fields`/`_make`, `sys._getframe`, `os._exit`. Add more with `--allow-attr NAME`. Two unrelated classes sharing a member name can hide a real case |
| VIS014 | warning | Subclass defines `_m` that a package ancestor also defines, and the ancestor's docstring doesn't mention override/hook | Fix by documenting the hook, or by not overriding |
| VIS015 | warning | Subclass reassigns an LU class attribute defined on an ancestor | — |

## CAS — class attribute case

Every CAS check skips enum classes: members are `UPPERCASE` by language convention and must not be
annotated. A class counts as an enum if it, or a package ancestor, derives from `Enum`, `StrEnum`,
`IntEnum`, `IntFlag`, `Flag`, `ReprEnum`, or any base whose name ends in `Enum`.

| Code | Sev | Catches | Known false positives / misses |
|---|---|---|---|
| CAS001 | error | `self.NAME = ...` — an UPPERCASE attribute assigned per object (Case rule 1) | Only `self`; `cls.NAME = ...` is a genuine class-level write and is left alone |
| CAS002 | error | A `ClassVar`/`Final` attribute spelled lowercase (Case rule 2). Names the collision when the uppercased name would shadow its own type | Framework-mandated lowercase names (`model_config: ClassVar[ConfigDict]`) are real hits — suppress those |
| CAS003 | warning | An UPPERCASE class attribute with no `ClassVar`/`Final` annotation (Case rule 2) | Only class-body assignments. A `TypeVar`-style `T = TypeVar("T")` inside a class body would be flagged |
| CAS004 | warning | A subclass assigns an attribute an ancestor marked `Final` (Case rule 4) | Matched by class name across the package, like VIS014 |
| CAS005 | warning | A leaf subclass never sets an attribute an ancestor declares bare (`NAME: ClassVar[T]` with no value) (Case rule 5) | Only leaf classes (a class with no descendants), so an abstract intermediate isn't flagged. Values injected by a metaclass, `__init_subclass__`, or `setattr` look missing |
| CAS006 | error | An UPPERCASE attribute whose name is also a name in its own annotation (Case rule 6) | Lowercase fields (`date: date`) are exempt on purpose |

## Not checked: needs judgment

- **Whether a member is EU-facing.** No tool knows intent. Use the decision flow in SKILL.md.
- **Whether a value is really shared.** CAS002/CAS003 read the annotation, not the intent behind it.
  A lowercase attribute with no annotation at all is invisible to both — the core principle ("could
  two objects differ?") is still a judgment call.
- **A subclass that re-spells an override lowercase** (Case rule 3). A differently-cased name is a
  different attribute, indistinguishable from an unrelated field.
- **Whether a backend constant should be exported.** That is a deliberate Rule 8 decision.
- **Hooks with no subclasses yet.** These can't be told apart from class-private methods except by their docstring.
- **Import depth used by EUs.** This is a documentation contract (see the tradeoff in `visibility.md`).

## Scope

- Pass the package directory (the one with the top-level `__init__.py`), e.g. `src/mypkg`.
- Test files inside the package (`tests/`, `test_*.py`, `*_test.py`, `conftest.py`) are skipped. Pass
  `--include-tests` to name-check them; VIS013 still ignores them (Rule 7).
- Class hierarchy is matched by class name across the package. Duplicate class names in different
  modules are treated as one family.

## Suppressing

Add a comment on the reported line:

```python
value = other._cache  # naming: ignore[VIS013] — same-type merge, see #123
model_config: ClassVar[ConfigDict] = ...  # naming: ignore[CAS002] — Pydantic owns this name
```

A bare `# naming: ignore` silences every code on that line. Prefer naming the code and adding a reason.
To turn a check off for a whole run, use `--ignore VIS010`. Use `--select` to run only certain codes.

## CI

```bash
python scripts/check_naming.py src/mypkg --strict          # warnings fail the build
python scripts/check_naming.py src/mypkg --format json     # machine-readable
```