---
name: python-standards
description: >
  This project's Python coding standards: line layout and column alignment,
  naming and visibility, import organization, docstrings and comments, and
  type annotations. Use when writing, editing, reviewing or refactoring any
  Python in this repository -- a new module, a changed signature, an import
  block, a docstring, a type alias -- and when asked to align, reformat,
  clean up layout, sort or fix imports, add, fix or audit docstrings, write
  a section banner, or answer "should this have an underscore?", "should
  this be uppercase?", "does this need ClassVar?" or "should this be a
  property or a method?". Load it before writing Python, not after: every
  rule here is cheaper to apply while typing than to retrofit.
metadata:
  version: "1.0.0"
---

# Python Standards

Five standards govern Python in this repository. They are decided
separately and they do not overlap: one line of code can answer to all
five at once, and each answers a different question about it.

| Reference | Owns | Question |
|---|---|---|
| `references/layout.md` | Where characters sit on a code line: the column limit, alignment columns, trailing commas, quote choice, whitespace, binding a chain to a local | How should this line look? |
| `references/naming.md` | Visibility and the leading underscore, class attribute case and its `ClassVar`/`Final` annotation, whether an accessor is a property or a method | What is it called, and is it public? |
| `references/imports.md` | The module header: grouping, ordering, relative versus absolute, `TYPE_CHECKING`, deferred imports, re-exports, the form of `__all__` | Where does this come from? |
| `references/docs.md` | Whether an object gets a docstring, what goes inside it, what a comment may say, section banners, and where a fact goes when it belongs in none of them | How is it explained? |
| `references/typing.md` | What an annotation says, alias form and placement, PEP 695 generics, where `Any` is allowed, which carrier a new class takes | What type is it? |

## Routing

Load only the references the task needs. `references/docs.md` is the
longest by some way; it has no business in context for a task that only
sorts an import block.

| Doing | Load |
|---|---|
| Writing or editing any Python | `layout.md`, `naming.md` |
| Adding or changing a signature | also `typing.md`, `docs.md` |
| Touching only the import block | `imports.md` |
| Writing or auditing a docstring, a comment, or a banner | `docs.md` |
| "Should this be private / uppercase / a property?" | `naming.md` |
| Declaring a `type` alias or a generic | `typing.md` |
| Aligning, reformatting or tidying a module's columns | `layout.md` |
| A package-wide import sweep | `imports.md`, `references/imports/packages.md` |
| A docstring audit over more than one module | `docs.md`, `references/docs/audit.md` |
| Reviewing someone else's Python | the references for what the diff touches |

Three references carry sub-references of their own, listed here so you
know what exists without opening anything:

- **naming** — `references/naming/visibility.md` (the full visibility
  standard), `references/naming/attributes.md` (the full case standard),
  `references/naming/examples.md` (before/after fix patterns),
  `references/naming/checks.md` (what each code catches and misses).
- **imports** — `references/imports/edge-cases.md` (runtime annotation
  resolution, side effects, cycles), `references/imports/packages.md`
  (`__init__.py`, re-exports, wildcards),
  `references/imports/tooling.md` (ruff, isort, a sorter that
  disagrees).
- **docs** — `references/docs/examples.md` (the bad/good pairs),
  `references/docs/special-cases.md` (overloads, protocols, enums,
  other styles), `references/docs/audit.md` (multi-module passes).

Each parent says when to read each one. **Do not load a sub-reference
until its parent sends you there** -- the parent is what makes it
legible, and most tasks need none of them.

## Boundaries that catch people

The same construct often splits across two references. These are the
splits worth knowing before you go looking for a contradiction:

- **`__all__`** — `imports.md` owns its form, its tuple-ness, its
  ordering and its trailing comma. `naming.md` owns *which names* belong
  in the top-level one, which is what makes them public.
- **A trailing comment** — `docs.md` owns its text. `layout.md` owns the
  width of the line it sits on, because that is a code line and answers
  to `line-length`, not to the doc limit.
- **A property** — `naming.md` decides whether it is a property at all
  and whether its name is a noun or a predicate. `docs.md` keeps its
  docstring imperative. Those govern different things and do not need
  reconciling: `label` with `"""Return the display label."""` is correct
  under both.
- **A `type` alias** — `typing.md` owns its form and where it lives.
  `layout.md` owns the column a group of them aligns on. `docs.md` owns
  the one-line docstring beneath it.
- **A class attribute** — `naming.md` owns its case and whether it is
  annotated `ClassVar` or `Final`. `typing.md` owns what the type inside
  the brackets is.
- **Two column limits** — `line-length` for code lines, `max-doc-length`
  for docstrings and standalone comments. Both live in `pyproject.toml`,
  both are read by `scripts/ruff_limits.py`, and no reference states a
  number of its own.

**Nothing here owns** vertical structure (file order, class order, where
a blank line separates two statements), what a string says, error
handling, logging, or test structure. Those are genuinely out of scope,
not gaps to fill with invention. Do not write a rule for one because you
noticed it was missing.

## Precedence

1. **Correct at runtime.** A trailing comma that creates a tuple, a
   broken string, an annotation a framework resolves at import time: a
   standard never wins against behaviour.
2. **What CI enforces.** `ruff check src tests examples`, and the limits
   in `pyproject.toml`. Nothing below beats it.
3. **These references.** Where two of them appear to collide, read
   **Boundaries** above before deciding either is wrong.
4. **The surrounding module** — only where a reference explicitly says
   to match it.

**These references are the standard, not a description of the tree.** A
module that already disagrees is a module to correct, not a precedent to
follow. `layout.md` names the only two cases where the file wins:
existing alignment columns, and the positional-argument carve-out.

**No formatter.** `ruff format` and Black both normalise the spacing
around `=` with no per-rule opt-out, which would strip every alignment
column `layout.md` mandates. Neither is configured in this repo, and
neither is to be adopted. No config setting can express that, so it
lives here as prose.

**Convert what you are already editing. Never sweep a file you had no
other reason to open.** These rules postdate most of the tree, so
leftovers are everywhere; fixing one you did not come for is how a
one-line diff becomes a review nobody can read.

One exception, already authorised: a migration bringing the existing
tree up to these standards is a planned, separate task, pre-approved and
scoped to that purpose alone. A later agent may not cite the no-sweep
rule to refuse that migration, and may not cite the migration to justify
reformatting a file it opened for an unrelated reason. After it
completes, no-sweep applies without exception.

## Workflow

1. **Route.** Pick the references the task needs from the table above,
   and load those only.
2. **Read the file first.** Copy its existing alignment columns and its
   header shape rather than inventing new ones.
3. **Apply while writing.** Every rule here costs less applied at typing
   time than retrofitted, and `layout.md`'s columns cost the most to
   retrofit.
4. **Run the checkers** for the domains you touched. Fix every error;
   judge every warning rather than silencing it.
5. **Walk the Validation checklist** at the end of each reference you
   loaded. The checklists hold what no script can see.

## Scripts

Stdlib only, `ast` only -- no script imports the package it checks. Run
them **from the repository root** with the project's interpreter. Both
the script paths and the target paths below are relative to that root;
the table names each script relative to this skill's directory.

| Script | Checks | Self-check |
|---|---|---|
| `scripts/check_style.py` | Layout: column limits, alignment, trailing commas, quotes, whitespace, chain arguments, `property-io` | `scripts/test_check_style.py` |
| `scripts/check_naming.py` | Naming: `VIS001`–`VIS015`, `CAS001`–`CAS006` | `scripts/test_check_naming.py` |
| `scripts/check_imports.py` | Package geometry: `IMP001`–`IMP006` | none |
| `scripts/lint_docs.py` | Docstrings and comments: width, banner form, dashes, markers, broken file links, banned wording | `scripts/test_lint_docs.py` |
| `scripts/check_schemas.py` | That a docstring edit left model schemas untouched | `scripts/test_check_schemas.py` |

Four more are tools rather than checkers: `scripts/surface.py` (the
package's public surface, or a per-name verdict with `--lookup`),
`scripts/astcheck.py` (proving code is unchanged after docstring edits),
`scripts/ranges.py` and `scripts/rep.py` (listing and patching docstring
line ranges in bulk). `scripts/ruff_limits.py` and `scripts/pkgindex.py`
are shared machinery and are never run directly.

```bash
python .agents/skills/python-standards/scripts/check_style.py src tests
python .agents/skills/python-standards/scripts/check_naming.py src/scrydex
python .agents/skills/python-standards/scripts/check_imports.py src \
    --root scrydex --isolated pokemon lorcana mtg gundam one_piece riftbound
python -I .agents/skills/python-standards/scripts/lint_docs.py src
```

`--root` means two different things and neither defaults usefully from
anywhere but the repository root. On `check_imports.py` it is the **root
package name** (`scrydex`) and is required. On `lint_docs.py` it is the
**directory that file references inside docstrings resolve against**; it
defaults to `.`, which is correct only when the command is run from the
repository root.

Exit 0 means clean, 1 means a finding worth failing on, and 2 means a
path, a parse, or a `pyproject.toml` limit is missing. The two checkers
that grade findings by severity -- `check_style.py` and
`check_naming.py` -- exit 0 on warnings alone and take `--strict` to
fail on those too. `check_imports.py` and `lint_docs.py` have no
severity split and no `--strict`.

Record a deliberate exception on the line itself, with its reason:

```python
matrix = build(a, b)  # style: ignore[bracket-space] -- generated table
```

Suppressions are rare. `naming: ignore[VIS0xx]` and
`naming: ignore[CAS0xx]` work the same way; read
`references/naming/checks.md` before reaching for one.

After editing any check, run its self-check. Each asserts the rule fires
on a fixture that breaks it and stays quiet on one that does not.
