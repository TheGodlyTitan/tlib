# Naming Conventions

Three conventions, decided separately for the same name:

| Convention | Question it answers | Standard | Codes |
|---|---|---|---|
| **Visibility** | Is it public, where does it live, does it take a leading underscore? | `references/naming/visibility.md` | `VIS001`–`VIS015` |
| **Class attribute case** | Is it `lowercase` or `UPPERCASE`, and does it need `ClassVar`/`Final`? | `references/naming/attributes.md` | `CAS001`–`CAS006` |
| **Member kind** | Is it a property or a method, and is its name a noun, a predicate or a verb? | **Member kind** below | none — judgment |

`_BURST_WINDOW` got its underscore from the first and its case from the second. What a name *means*
— which domain word to pick — is still out of scope; member kind decides only its grammatical
form, and where a name's characters sit on the line belongs to `references/layout.md`.

The first two are checked by one linter; member kind is judgment and has no code:

```bash
python scripts/check_naming.py path/to/package            # --strict to fail on warnings
```

## Visibility

**The public API is defined by import path, not by underscores.** Only names in the top-level
package's `__all__` (e.g. `mypkg/__init__.py`) are public. Everything else is backend: usable by
maintainers, unsupported for end users (EUs), and named with no underscore. A leading underscore
(LU) is kept for one narrow case: the internals of a single class.

| Thing | LU? | Visibility decided by |
|---|---|---|
| Package / module | Never | Named by domain. No `internal/`, `backend/` or `core/` folders |
| Class | Never | Top-level `__all__` |
| Module-level function | Never | Top-level `__all__` |
| Module constant | Never | Top-level `__all__`. Decide on purpose whether to export it |
| EU-facing method / attribute / class constant | Never | It's public |
| Class-private method | `_name` | Called only by its own class |
| Backing attribute | `_name` | State behind a property or managed by the class |
| Subclass hook (method) | `_name` | Overridden by subclasses, never called by EUs. Docstring says "Override to ..." |
| Class constant read only by its own class | `_NAME` | Its class |
| Class constant overridden by subclasses | Never | Subclasses override it |
| Name mangling `__name` | Never | Not used. Dunders (`__init__`) are unaffected |

Anything an EU **receives, catches, or passes in** (models, exceptions, enums, type aliases in
public signatures) must be in the top-level `__all__`, even if they never construct it themselves.

## Class attribute case

> Could two objects of this class ever hold different values for it?
>
> - **Yes** → `lowercase`. It belongs to each object.
> - **No** → `UPPERCASE`. It belongs to the class.

If you know the value while writing the class, it's `UPPERCASE`.

| Attribute | Case | Annotation |
|---|---|---|
| Model field / instance attribute / anything set in `__init__` | `lowercase` | `name: str` |
| Shared value, subclasses may override | `UPPERCASE` | `NAME: ClassVar[T] = ...` |
| Shared value, subclasses must set | `UPPERCASE` | `NAME: ClassVar[T]` (bare: it binds nothing) |
| Shared value, never overridden | `UPPERCASE` | `NAME: Final = ...` |
| Enum member | `UPPERCASE` | none — annotating one stops it being a member |

On Pydantic models and dataclasses the annotation is **required**: an `UPPERCASE` name without
`ClassVar` is still a validated, serialized field. And an `UPPERCASE` attribute must not reuse the
name of the type it holds — `TCG: ClassVar[TCG]` makes `TCG` mean the attribute inside the class
body, so name the role instead (`GAME: ClassVar[TCG]`).

## Member kind

**A no-parameter accessor that reads state the object already holds is a property.** It is named as
a noun (`label`, `total`) or as a predicate (`is_empty`, `has_children`).

```python
@property
def is_empty(self) -> bool:
    return not self.items
```

**Everything else is a method,** and a method is named as a verb (`describe`, `summarize`,
`verify_root`). A no-parameter callable is a method when any of these holds:

- It awaits.
- It touches the database, the filesystem, or the network.
- Raising is part of its contract, as in a `raise_for_*` guard.
- It mutates the object or anything the object owns.

A property that can raise or block is a trap: a reader sees an attribute and expects an attribute.

No code fires on this. "Reads state the object already holds" needs intent -- a one-line
`return self._x + 1` and a one-line `return compute()` are the same shape -- so `check_naming.py`
has no code for it and it stays a review item. `references/layout.md`'s `check_style.py` carries a
`property-io` **warning** for the half that is detectable: a `@property` that awaits, raises, or
calls a known IO name.

The name is this convention's; the docstring is not. A property is named as a noun and still
documented in the imperative (`references/docs.md`): `label` with `"""Return the display label."""`.
Those govern different things and do not need reconciling.

## Workflow: should this name have an underscore?

1. **Gather facts.** Don't guess where the name is used:
   ```bash
   python scripts/surface.py path/to/package --lookup NAME          # or Class.member
   python scripts/surface.py path/to/package --lookup NAME --tests tests/
   ```
   This prints whether the name is exported, where it's defined, every usage (grouped by enclosing class),
   any subclass overrides, and a suggested verdict. It matches with and without the LU, so
   `--lookup parse_price` also finds `_parse_price`.
2. **Walk the flow.** Stop at the first match:
   ```
   Is it in the top-level __all__?
   ├── Yes → PUBLIC. No LU.
   └── No
       ├── Package, module, class, module-level function or module constant?
       │   └── BACKEND. Put it in the module for its domain, list it in that module's __all__. No LU.
       └── Member of a class (method, attribute, class constant)?
           ├── Used, read or passed by EUs?   → No LU.
           ├── Needed by another class?       → EXTRACT to a backend function / module constant.
           │                                    Never drop the LU to "promote" it. (Rule 5)
           ├── Overridden by subclasses?
           │   ├── method                     → LU: a subclass hook. Document it ("Override to ...").
           │   └── class constant             → No LU.
           └── Used only inside its class?    → LU (single underscore).
   ```
   Subclasses and tests don't count as "another class". Tests may touch anything (Rule 7).
   "Used by EUs" can't be detected, so it's a design call. Ask the user if the intent is unclear.
3. **If it's a class attribute, also run the case flow below.** The two answers are independent.
4. **Apply the fix** using the matching pattern in `references/naming/examples.md`.

## Workflow: is this attribute lowercase or UPPERCASE?

For an attribute of a class. Module-level names aren't covered: constants are `UPPERCASE` as usual.

```
Could two objects of this class hold different values for it?
├── Yes → lowercase. No ClassVar. (Assigned in __init__ → always this branch.)
└── No  → UPPERCASE, and annotate it:
    ├── Enum member?                    → UPPERCASE, no annotation at all.
    ├── Subclasses must supply it?      → NAME: ClassVar[T]   (bare, no value)
    ├── Subclasses may override it?     → NAME: ClassVar[T] = default
    └── Nothing overrides it?           → NAME: Final = value
        └── Does the uppercased name match the type it holds?
            → Rename to the role (`GAME: ClassVar[TCG]`, not `TCG: ClassVar[TCG]`).
```

Renaming an existing attribute's case reaches further than renaming a function: every subclass
override, every `self.`/`cls.` read, and any `getattr(obj, "name")` built from a string. Grep the
bare string as well as the attribute.

## Workflow: writing or reviewing code

- Apply all three quick references while writing. Don't add an LU to make something "feel
  internal", don't uppercase a name to make it "feel constant" — the test is whether two objects
  could differ — and don't make something a property to make it "feel like data".
- Before calling a change done, run the checker on the package and fix every **error**:
  ```bash
  python scripts/check_naming.py path/to/package
  python scripts/check_naming.py path/to/package --format json --select VIS011,CAS002
  ```
  Exit 0 means clean or warnings only, 1 means errors (or warnings with `--strict`), 2 means a file didn't parse.
- **Warnings need judgment**, not blind fixes. Each one names the rule and the usual fix. For
  false positives and blind spots, read `references/naming/checks.md` before suppressing with
  `# naming: ignore[VIS0xx]` or `# naming: ignore[CAS0xx]` on the line. Suppressions are rare, and
  each one should carry a reason.
- Never make something public just so a test can reach it.

## Scripts

All three are static (`ast` only; the package is never imported), stdlib only, and Python 3.9+. Both
entry points take the package directory, meaning the one holding the top-level `__init__.py`.

- `scripts/check_naming.py` is the linter, with 21 checks (VIS001–VIS015, CAS001–CAS006).
  `--list-checks` prints them.
- `scripts/surface.py` prints the public surface and backend names, or gives a per-name verdict with `--lookup`.
- `scripts/pkgindex.py` is the shared parser used by both. It is not run directly.
- `scripts/test_check_naming.py` is the self-check: `python scripts/test_check_naming.py` asserts each code fires
  on a sample package. Run it after editing a check.

## References. Load only when needed

- `references/naming/visibility.md`: the full visibility standard (Rules 1–8) with rationale and the
  tradeoff. Read it when you need to explain *why*, or when a case isn't covered above.
- `references/naming/attributes.md`: the full case standard (Rules 1–6), including the enum exemption.
- `references/naming/examples.md`: before/after fix patterns for every violation type, VIS and CAS.
- `references/naming/checks.md`: what each code catches, its known false positives and misses, and how
  to suppress one.
